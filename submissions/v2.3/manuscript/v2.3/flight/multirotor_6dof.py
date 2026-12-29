"""Closed-loop 12-state 6-DoF nonlinear multirotor simulator on SO(3) with 3D wind.

States:
  p      : inertial position [x, y, z] in corridor frame (m); x points into corridor (boundary x_e = 0)
  v      : inertial ground velocity [vx, vy, vz] (m/s)
  R      : body-to-inertial rotation matrix in SO(3) (evolved via exact Rodrigues exponential map)
  omega  : body angular rate [wx, wy, wz] (rad/s)

Actuation & physical fidelity:
  - Collective thrust saturation: T in [0, gamma_T * m * g]
  - Level-altitude braking tilt cap: theta_brk <= min(theta_ctrl_max, arccos(1 / gamma_T))
  - Pitch/roll angular-rate cap: |omega_i| <= omega_max
  - Rate servo with componentwise angular acceleration saturation
  - Exact FIFO command/ESC pipeline latency tau_cmd (e.g., 50 ms)
  - 3D linear + quadratic aerodynamic drag in ambient 3D wind w(t):
      F_d(v - w) = -D1 * (v - w) - D2 * ||v - w|| * (v - w)
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
import math
from typing import Callable, Tuple

import numpy as np

G_ACC = 9.81


@dataclass(frozen=True)
class MultirotorParams:
    mass: float = 2.0                  # kg
    gamma_T: float = 1.8               # thrust-to-weight ratio (T_max = 1.8 * m * g)
    theta_fwd_max_deg: float = 20.0    # max forward cruise tilt bound (deg; trim at 11 m/s is 17.4 deg)
    theta_brk_max_deg: float = 35.0    # max level-braking tilt bound (deg)
    omega_max_deg_s: float = 120.0     # max pitch/roll slew rate (deg/s; typical payload-UAV cap)
    alpha_max_deg_s2: float = 18000.0  # high-bandwidth torque authority (10 ms rate rise)
    tau_cmd: float = 0.050             # ESC + command pipeline latency (s)
    D1: float = 0.12                   # linear drag coeff (N s / m)
    D2: float = 0.04                   # quadratic drag coeff (N s^2 / m^2)
    dt_phys: float = 0.002             # physics integration step (500 Hz RK4)
    # Outer position/velocity tracking gains
    kp_xy: float = 2.4
    kd_xy: float = 3.2
    kp_z: float = 6.0
    kd_z: float = 4.5
    # Inner geometric attitude gain
    k_R: float = 18.0
    # Rigid-body inertia diagonal (kg m^2)
    inertia: Tuple[float, float, float] = (0.02, 0.02, 0.04)

    @property
    def T_max(self) -> float:
        return self.gamma_T * self.mass * G_ACC

    @property
    def theta_fwd_rad(self) -> float:
        return math.radians(self.theta_fwd_max_deg)

    @property
    def theta_brk_rad(self) -> float:
        return min(math.radians(self.theta_brk_max_deg), math.acos(1.0 / self.gamma_T))

    @property
    def omega_max_rad(self) -> float:
        return math.radians(self.omega_max_deg_s)

    @property
    def alpha_max_rad(self) -> float:
        return math.radians(self.alpha_max_deg_s2)

    @property
    def a_fwd_max(self) -> float:
        return G_ACC * math.tan(self.theta_fwd_rad)

    @property
    def a_brk_max(self) -> float:
        return G_ACC * math.tan(self.theta_brk_rad)


def hat(w: np.ndarray) -> np.ndarray:
    wx, wy, wz = float(w[0]), float(w[1]), float(w[2])
    return np.array([[0.0, -wz, wy], [wz, 0.0, -wx], [-wy, wx, 0.0]], dtype=float)


def vee(M: np.ndarray) -> np.ndarray:
    return np.array([M[2, 1], M[0, 2], M[1, 0]], dtype=float)


def exp_so3(phi: np.ndarray) -> np.ndarray:
    """Exact Rodrigues exponential map so3 -> SO(3)."""
    theta = float(np.linalg.norm(phi))
    if theta < 1e-12:
        return np.eye(3) + hat(phi)
    K = hat(phi / theta)
    return np.eye(3) + math.sin(theta) * K + (1.0 - math.cos(theta)) * (K @ K)


def rot_y(pitch_rad: float) -> np.ndarray:
    """Rotation about body +y axis: positive pitch tilts +z thrust forward along +x."""
    c, s = math.cos(pitch_rad), math.sin(pitch_rad)
    return np.array([[c, 0.0, s], [0.0, 1.0, 0.0], [-s, 0.0, c]], dtype=float)


def thrust_dir_to_R(b3_des: np.ndarray) -> np.ndarray:
    """Construct zero-yaw desired rotation matrix R_des with 3rd column = unit(b3_des)."""
    b3 = b3_des / max(float(np.linalg.norm(b3_des)), 1e-12)
    # Desired heading along +x (yaw = 0): b2 = normalize(b3 x e1)
    e1 = np.array([1.0, 0.0, 0.0])
    b2 = np.cross(b3, e1)
    n2 = float(np.linalg.norm(b2))
    if n2 < 1e-9:
        b2 = np.array([0.0, 1.0, 0.0])
    else:
        b2 = b2 / n2
    b1 = np.cross(b2, b3)
    return np.column_stack((b1, b2, b3))


def extract_pitch_roll(R: np.ndarray) -> Tuple[float, float]:
    """Return signed longitudinal tilt theta (rad, +forward/-braking) and lateral tilt phi (rad)."""
    b3 = R[:, 2]
    theta = math.atan2(float(b3[0]), max(float(b3[2]), 1e-9))
    phi = math.atan2(float(-b3[1]), max(float(b3[2]), 1e-9))
    return theta, phi


def aero_drag(v: np.ndarray, wind: np.ndarray, params: MultirotorParams) -> np.ndarray:
    va = v - wind
    speed_a = float(np.linalg.norm(va))
    return -(params.D1 + params.D2 * speed_a) * va


def trim_cruise_state(
    x0: float,
    v0: float,
    wind0: np.ndarray,
    params: MultirotorParams,
    force_worst_fwd_tilt: bool = False,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Compute realistic steady level-cruise initial state (p0, v0, R0, omega0).

    If force_worst_fwd_tilt=True, initialize at the declared worst-case forward pitch
    +theta_fwd_max (representing a forward-accelerating gust/tracking transient right at trip).
    """
    p0 = np.array([x0, 0.0, 0.0], dtype=float)
    v_vec = np.array([v0, 0.0, 0.0], dtype=float)
    if force_worst_fwd_tilt:
        R0 = rot_y(params.theta_fwd_rad)
    else:
        # Cancel drag at steady cruise: T*b3 = m*g*e3 - F_d(v0 - wind0)
        f_drag = aero_drag(v_vec, wind0, params)
        f_req = np.array([0.0, 0.0, params.mass * G_ACC]) - f_drag
        # Cap forward tilt to theta_fwd_rad
        horiz = np.hypot(f_req[0], f_req[1])
        max_h = f_req[2] * math.tan(params.theta_fwd_rad)
        if horiz > max_h and horiz > 1e-9:
            scale = max_h / horiz
            f_req[0] *= scale
            f_req[1] *= scale
        R0 = thrust_dir_to_R(f_req)
    omega0 = np.zeros(3, dtype=float)
    return p0, v_vec, R0, omega0


class Multirotor6DoFSim:
    """12-state 6-DoF rigid-body multirotor plant with command latency buffer."""

    def __init__(
        self,
        params: MultirotorParams,
        p0: np.ndarray,
        v0: np.ndarray,
        R0: np.ndarray,
        omega0: np.ndarray,
        wind_fn: Callable[[float], np.ndarray],
        init_cmd: Tuple[float, np.ndarray] | None = None,
    ) -> None:
        self.params = params
        self.t = 0.0
        self.p = p0.astype(float).copy()
        self.v = v0.astype(float).copy()
        self.R = R0.astype(float).copy()
        self.omega = omega0.astype(float).copy()
        self.wind_fn = wind_fn
        self.J = np.diag(params.inertia)
        self.J_inv = np.diag(1.0 / np.array(params.inertia))

        delay_steps = max(0, int(round(params.tau_cmd / params.dt_phys)))
        if init_cmd is None:
            # Hover/trim thrust along initial body z
            cos_tilt = max(float(self.R[2, 2]), 0.2)
            T0 = min(params.T_max, params.mass * G_ACC / cos_tilt)
            init_cmd = (T0, self.R.copy())
        self.cmd_queue: deque[Tuple[float, np.ndarray]] = deque(
            [(init_cmd[0], init_cmd[1].copy()) for _ in range(delay_steps)]
        )
        # Position history for exact sensor age lookup
        self.hist_t: list[float] = [0.0]
        self.hist_p: list[np.ndarray] = [self.p.copy()]
        self.hist_v: list[np.ndarray] = [self.v.copy()]
        self.vx_err_int: float = 0.0

    def sample_delayed_state(self, age_s: float) -> Tuple[np.ndarray, np.ndarray]:
        """Return exact historical (p(t - age), v(t - age))."""
        if age_s <= 0.0 or len(self.hist_t) <= 1:
            return self.p.copy(), self.v.copy()
        t_query = max(0.0, self.t - age_s)
        idx = int(round(t_query / self.params.dt_phys))
        idx = max(0, min(idx, len(self.hist_p) - 1))
        return self.hist_p[idx].copy(), self.hist_v[idx].copy()

    def _compute_accel_to_cmd(
        self,
        a_des: np.ndarray,
        max_tilt_fwd: float,
        max_tilt_brk: float,
        max_tilt_lat: float,
    ) -> Tuple[float, np.ndarray]:
        """Convert desired inertial acceleration (with gravity compensation) to (T_cmd, R_des)."""
        p = self.params
        # Desired specific thrust vector f_sp = a_des + g*e3
        fx, fy = float(a_des[0]), float(a_des[1])
        fz = max(2.0, float(a_des[2]) + G_ACC)
        # Directional tilt limits (forward +x capped at max_tilt_fwd, braking -x at max_tilt_brk)
        fx_max = fz * math.tan(max_tilt_fwd)
        fx_min = -fz * math.tan(max_tilt_brk)
        fx = max(fx_min, min(fx_max, fx))
        fy_lim = fz * math.tan(max_tilt_lat)
        fy = max(-fy_lim, min(fy_lim, fy))
        # Combined tilt cone <= max(max_tilt_brk, max_tilt_fwd)
        total_h = math.hypot(fx, fy)
        max_cone = fz * math.tan(max(max_tilt_brk, max_tilt_fwd))
        if total_h > max_cone and total_h > 1e-9:
            s = max_cone / total_h
            fx *= s
            fy *= s
        f_vec = np.array([fx, fy, fz], dtype=float)
        R_des = thrust_dir_to_R(f_vec)
        # Set thrust magnitude from desired force
        # and also keep level-altitude capability when tilted
        T_norm = p.mass * float(np.linalg.norm(f_vec))
        T_cmd = max(0.0, min(p.T_max, T_norm))
        return T_cmd, R_des

    def step_with_cmd(self, T_cmd_in: float, R_des_in: np.ndarray) -> None:
        """Advance 6-DoF rigid-body physics by dt_phys (RK4 translation and midpoint attitude)."""
        p = self.params
        dt = p.dt_phys

        # Apply exact FIFO command latency
        if len(self.cmd_queue) > 0:
            self.cmd_queue.append((float(T_cmd_in), R_des_in.copy()))
            T_act, R_des = self.cmd_queue.popleft()
        else:
            T_act, R_des = float(T_cmd_in), R_des_in

        # Fast scalar SO(3) error R_err = R^T @ R_des
        R = self.R
        r00, r01, r02 = float(R[0, 0]), float(R[0, 1]), float(R[0, 2])
        r10, r11, r12 = float(R[1, 0]), float(R[1, 1]), float(R[1, 2])
        r20, r21, r22 = float(R[2, 0]), float(R[2, 1]), float(R[2, 2])

        d00, d01, d02 = float(R_des[0, 0]), float(R_des[0, 1]), float(R_des[0, 2])
        d10, d11, d12 = float(R_des[1, 0]), float(R_des[1, 1]), float(R_des[1, 2])
        d20, d21, d22 = float(R_des[2, 0]), float(R_des[2, 1]), float(R_des[2, 2])

        # Diagonal of R_err = R^T R_des
        e00 = r00 * d00 + r10 * d10 + r20 * d20
        e11 = r01 * d01 + r11 * d11 + r21 * d21
        e22 = r02 * d02 + r12 * d12 + r22 * d22
        cos_ang = max(-1.0, min(1.0, 0.5 * (e00 + e11 + e22 - 1.0)))
        ang = math.acos(cos_ang)
        if ang < 1e-9:
            rv0 = rv1 = rv2 = 0.0
        else:
            e21 = r02 * d01 + r12 * d11 + r22 * d21
            e12 = r01 * d02 + r11 * d12 + r21 * d22
            e02 = r00 * d02 + r10 * d12 + r20 * d22
            e20 = r02 * d00 + r12 * d10 + r22 * d20
            e10 = r01 * d00 + r11 * d10 + r21 * d20
            e01 = r00 * d01 + r10 * d11 + r20 * d21
            fac = ang / (2.0 * math.sin(ang))
            rv0 = fac * (e21 - e12)
            rv1 = fac * (e02 - e20)
            rv2 = fac * (e10 - e01)

        kR = p.k_R
        wd0, wd1, wd2 = kR * rv0, kR * rv1, kR * rv2
        wn = math.sqrt(wd0 * wd0 + wd1 * wd1 + wd2 * wd2)
        if wn > p.omega_max_rad:
            sc = p.omega_max_rad / wn
            wd0 *= sc
            wd1 *= sc
            wd2 *= sc

        ow0, ow1, ow2 = float(self.omega[0]), float(self.omega[1]), float(self.omega[2])
        inv_tau = 1.0 / max(dt, 0.008)
        amax = p.alpha_max_rad
        dw0 = max(-amax, min(amax, (wd0 - ow0) * inv_tau))
        dw1 = max(-amax, min(amax, (wd1 - ow1) * inv_tau))
        dw2 = max(-amax, min(amax, (wd2 - ow2) * inv_tau))

        hdt = 0.5 * dt
        om0, om1, om2 = ow0 + hdt * dw0, ow1 + hdt * dw1, ow2 + hdt * dw2
        R_mid = R @ exp_so3(np.array([hdt * om0, hdt * om1, hdt * om2]))
        R_end = R @ exp_so3(np.array([dt * om0, dt * om1, dt * om2]))

        # Wind samples
        wt = self.wind_fn(self.t)
        wm = self.wind_fn(self.t + hdt)
        we = self.wind_fn(self.t + dt)
        wt0, wt1, wt2 = float(wt[0]), float(wt[1]), float(wt[2])
        wm0, wm1, wm2 = float(wm[0]), float(wm[1]), float(wm[2])
        we0, we1, we2 = float(we[0]), float(we[1]), float(we[2])

        inv_m = 1.0 / p.mass
        T_over_m = min(p.T_max, max(0.0, T_act)) * inv_m
        D1_m = p.D1 * inv_m
        D2_m = p.D2 * inv_m

        b0_0, b0_1, b0_2 = r02, r12, r22
        bm_0, bm_1, bm_2 = float(R_mid[0, 2]), float(R_mid[1, 2]), float(R_mid[2, 2])
        be_0, be_1, be_2 = float(R_end[0, 2]), float(R_end[1, 2]), float(R_end[2, 2])

        vx, vy, vz = float(self.v[0]), float(self.v[1]), float(self.v[2])

        # RK4 k1
        ax0, ay0, az0 = vx - wt0, vy - wt1, vz - wt2
        sp = math.sqrt(ax0 * ax0 + ay0 * ay0 + az0 * az0)
        df = D1_m + D2_m * sp
        k1vx = T_over_m * b0_0 - df * ax0
        k1vy = T_over_m * b0_1 - df * ay0
        k1vz = T_over_m * b0_2 - G_ACC - df * az0

        # RK4 k2
        v2x, v2y, v2z = vx + hdt * k1vx, vy + hdt * k1vy, vz + hdt * k1vz
        ax0, ay0, az0 = v2x - wm0, v2y - wm1, v2z - wm2
        sp = math.sqrt(ax0 * ax0 + ay0 * ay0 + az0 * az0)
        df = D1_m + D2_m * sp
        k2vx = T_over_m * bm_0 - df * ax0
        k2vy = T_over_m * bm_1 - df * ay0
        k2vz = T_over_m * bm_2 - G_ACC - df * az0

        # RK4 k3
        v3x, v3y, v3z = vx + hdt * k2vx, vy + hdt * k2vy, vz + hdt * k2vz
        ax0, ay0, az0 = v3x - wm0, v3y - wm1, v3z - wm2
        sp = math.sqrt(ax0 * ax0 + ay0 * ay0 + az0 * az0)
        df = D1_m + D2_m * sp
        k3vx = T_over_m * bm_0 - df * ax0
        k3vy = T_over_m * bm_1 - df * ay0
        k3vz = T_over_m * bm_2 - G_ACC - df * az0

        # RK4 k4
        v4x, v4y, v4z = vx + dt * k3vx, vy + dt * k3vy, vz + dt * k3vz
        ax0, ay0, az0 = v4x - we0, v4y - we1, v4z - we2
        sp = math.sqrt(ax0 * ax0 + ay0 * ay0 + az0 * az0)
        df = D1_m + D2_m * sp
        k4vx = T_over_m * be_0 - df * ax0
        k4vy = T_over_m * be_1 - df * ay0
        k4vz = T_over_m * be_2 - G_ACC - df * az0

        dt6 = dt / 6.0
        self.p[0] += dt6 * (vx + 2.0 * v2x + 2.0 * v3x + v4x)
        self.p[1] += dt6 * (vy + 2.0 * v2y + 2.0 * v3y + v4y)
        self.p[2] += dt6 * (vz + 2.0 * v2z + 2.0 * v3z + v4z)
        self.v[0] = vx + dt6 * (k1vx + 2.0 * k2vx + 2.0 * k3vx + k4vx)
        self.v[1] = vy + dt6 * (k1vy + 2.0 * k2vy + 2.0 * k3vy + k4vy)
        self.v[2] = vz + dt6 * (k1vz + 2.0 * k2vz + 2.0 * k3vz + k4vz)
        self.R = R_end
        wmax = p.omega_max_rad
        self.omega[0] = max(-wmax, min(wmax, ow0 + dt * dw0))
        self.omega[1] = max(-wmax, min(wmax, ow1 + dt * dw1))
        self.omega[2] = max(-wmax, min(wmax, ow2 + dt * dw2))
        self.t = round(self.t + dt, 6)

        self.hist_t.append(self.t)
        self.hist_p.append(self.p.copy())
        self.hist_v.append(self.v.copy())

    def cruise_command(self, v_ref_x: float, y_ref: float = 0.0, z_ref: float = 0.0) -> Tuple[float, np.ndarray]:
        """Closed-loop 3D PI cruise tracker holding exact longitudinal speed v_ref_x and (y, z) = (0, 0)."""
        p = self.params
        err_vx = v_ref_x - float(self.v[0])
        self.vx_err_int = max(-2.5, min(2.5, self.vx_err_int + err_vx * p.dt_phys))
        ax = 3.5 * err_vx + 2.0 * self.vx_err_int
        ay = p.kp_xy * (y_ref - self.p[1]) - p.kd_xy * self.v[1]
        az = p.kp_z * (z_ref - self.p[2]) - p.kd_z * self.v[2]
        return self._compute_accel_to_cmd(
            np.array([ax, ay, az]),
            max_tilt_fwd=p.theta_fwd_rad,
            max_tilt_brk=p.theta_brk_rad,
            max_tilt_lat=math.radians(20.0),
        )

    def emergency_brake_command(self, y_ref: float = 0.0, z_ref: float = 0.0) -> Tuple[float, np.ndarray]:
        """Maximum level-altitude braking command pitching back to -theta_brk until v_x <= 0."""
        p = self.params
        az = p.kp_z * (z_ref - self.p[2]) - p.kd_z * self.v[2]
        fz = max(2.0, G_ACC + az)
        if self.v[0] > 0.05:
            # Full braking tilt -theta_brk along -x
            fx = -fz * math.tan(p.theta_brk_rad)
            # Keep lateral stabilization gentle so longitudinal braking isn't diluted
            ay = np.clip(p.kp_xy * (y_ref - self.p[1]) - p.kd_xy * self.v[1], -1.5, 1.5)
            fy = ay
            f_vec = np.array([fx, fy, fz], dtype=float)
            R_des = thrust_dir_to_R(f_vec)
            T_cmd = min(p.T_max, p.mass * float(np.linalg.norm(f_vec)))
            return T_cmd, R_des
        else:
            # Hold hover cleanly at zero ground velocity (countering ambient wind!)
            ax = -4.0 * self.v[0]
            ay = p.kp_xy * (y_ref - self.p[1]) - p.kd_xy * self.v[1]
            return self._compute_accel_to_cmd(
                np.array([ax, ay, az]),
                max_tilt_fwd=p.theta_fwd_rad,
                max_tilt_brk=p.theta_brk_rad,
                max_tilt_lat=math.radians(20.0),
            )

    def accel_command(self, ax_des: float, y_ref: float = 0.0, z_ref: float = 0.0) -> Tuple[float, np.ndarray]:
        """Track a longitudinal horizontal acceleration command ax_des (for 6-DoF command governor)."""
        p = self.params
        ay = p.kp_xy * (y_ref - self.p[1]) - p.kd_xy * self.v[1]
        az = p.kp_z * (z_ref - self.p[2]) - p.kd_z * self.v[2]
        return self._compute_accel_to_cmd(
            np.array([ax_des, ay, az]),
            max_tilt_fwd=p.theta_fwd_rad,
            max_tilt_brk=p.theta_brk_rad,
            max_tilt_lat=math.radians(20.0),
        )
