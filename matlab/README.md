# Command governor / 指令调节器

Run [run_geofence_1d.m](run_geofence_1d.m) in MATLAB to compare the original and filtered commands over 20 seconds. Figures are saved in `matlab/results/`. The root launcher preserves the original command.<br>
在 MATLAB 中运行 [run_geofence_1d.m](run_geofence_1d.m)，比较 20 秒内原始指令与滤波指令的效果。图片保存至 `matlab/results/`。根目录启动脚本保留原调用方式。

The model uses a 12 m boundary, a 0.1 s step and zero position noise. S12 studies this example separately from the admission grid.<br>
模型采用 12 米边界、0.1 秒步长和零位置噪声。S12 单独讨论此示例，与走廊准入网格分开统计。
