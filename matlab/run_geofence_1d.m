outputFolder = fullfile(fileparts(mfilename('fullpath')), 'results');
if ~isfolder(outputFolder)
    mkdir(outputFolder);
end

positionUpdateInterval = 0.5;
brakingDeceleration = 3;
positionStd = 0;

distanceGrid = 0:0.1:14.9;
speedLimit = closureSpeedLimit(distanceGrid, positionUpdateInterval, ...
    brakingDeceleration, positionStd);

figure1 = figure('Name', 'Figure 1 - Maximum Allowable Closure Speed', 'NumberTitle', 'off', ...
    'Color', 'w', 'Visible', 'off', 'Position', [100 100 720 500]);
ax1 = axes(figure1);
plot(ax1, distanceGrid, speedLimit, 'b-', 'LineWidth', 1.6);
title(ax1, 'Figure 1. Maximum Allowable Closure Speed vs. Distance to Boundary');
xlabel(ax1, 'Distance to boundary (m)');
ylabel(ax1, 'Maximum allowable closure speed (m/s)');
xlim(ax1, [0 15]);
ylim(ax1, [0 9]);
xticks(ax1, 0:2:14);
yticks(ax1, 0:9);
set(ax1, 'FontName', 'Arial', 'FontSize', 11, 'Box', 'on');
exportgraphics(ax1, fullfile(outputFolder, 'Figure1_Maximum_Allowable_Closure_Speed.png'), ...
    'Resolution', 180);
modelStep = 0.1;
A = [1 modelStep; 0 0.94];
B = [0; 0.1];
boundary = 12;
initialState = [0; 0];
predictionSteps = 30;
releaseTime = 6;
simulationEndTime = 20;
time = 0:modelStep:simulationEndTime;
commandTime = time(1:end-1);

pilotCommand = 2 + 0.18*sin(1.6*commandTime) + 0.07*sin(5*commandTime);
pilotCommand(commandTime >= releaseTime) = 0;

stateRaw = zeros(2, numel(time));
stateFiltered = zeros(2, numel(time));
stateRaw(:, 1) = initialState;
stateFiltered(:, 1) = initialState;
beta = ones(size(pilotCommand));

for k = 1:numel(pilotCommand)
    originalCommand = pilotCommand(k);
    stateRaw(:, k+1) = A*stateRaw(:, k) + B*originalCommand;

    state = stateFiltered(:, k);
    feasible = @(candidateBeta) meetsFenceConstraint(state, ...
        candidateBeta*originalCommand, A, B, boundary, predictionSteps, ...
        positionUpdateInterval, brakingDeceleration, positionStd);
    if ~feasible(1)
        if ~feasible(0)
            error('At t = %.1f s, even zero input violates the predicted geofence constraint.', time(k));
        end
        lower = 0;
        upper = 1;
        for iteration = 1:30
            midpoint = (lower + upper)/2;
            if feasible(midpoint)
                lower = midpoint;
            else
                upper = midpoint;
            end
        end
        beta(k) = lower;
    end
    stateFiltered(:, k+1) = A*state + B*(beta(k)*originalCommand);
end

distanceRaw = boundary - stateRaw(1, :);
distanceFiltered = boundary - stateFiltered(1, :);
limitRaw = closureSpeedLimit(distanceRaw, positionUpdateInterval, ...
    brakingDeceleration, positionStd);
limitFiltered = closureSpeedLimit(distanceFiltered, positionUpdateInterval, ...
    brakingDeceleration, positionStd);

rawColor = [0.76 0.28 0.13];
filteredColor = [0.08 0.34 0.68];
compareFigure = figure('Name', 'One-Dimensional Geofence Simulation', 'NumberTitle', 'off', ...
    'Color', 'w', 'Visible', 'off', 'Position', [100 100 900 790]);
tiles = tiledlayout(compareFigure, 3, 1, 'TileSpacing', 'compact', 'Padding', 'compact');

distanceAx = nexttile(tiles);
plot(distanceAx, time, distanceRaw, 'Color', rawColor, 'LineWidth', 1.7);
hold(distanceAx, 'on');
plot(distanceAx, time, distanceFiltered, 'Color', filteredColor, 'LineWidth', 1.7);
yline(distanceAx, 0, ':k', 'Boundary', 'LabelHorizontalAlignment', 'left');
title(distanceAx, 'Distance to the Geofence Boundary (Figs. 2 and 4)');
ylabel(distanceAx, 'Signed distance (m)');
legend(distanceAx, 'Filter off', 'Filter on', 'Location', 'northeast');

calloutOffset = 0.04*(time(end) - time(1));
distanceSpan = diff(ylim(distanceAx));
firstRawBreach = find(distanceRaw < 0, 1);
if ~isempty(firstRawBreach) && firstRawBreach > 1
    % Estimate the crossing time by linear interpolation between the last
    % nonnegative sample and the first negative one. crossingFraction gives
    % the fraction of the 0.1 s interval elapsed when the distance reaches zero.
    previousSample = firstRawBreach - 1;
    crossingFraction = distanceRaw(previousSample) / ...
        (distanceRaw(previousSample) - distanceRaw(firstRawBreach));
    rawBreachTime = time(previousSample) + crossingFraction*modelStep;
    breachLabelX = rawBreachTime - calloutOffset;
    breachLabelY = -0.12*distanceSpan;
    line(distanceAx, [breachLabelX rawBreachTime], [breachLabelY 0], ...
        'Color', rawColor, 'HandleVisibility', 'off');
    plot(distanceAx, rawBreachTime, 0, 'o', 'Color', rawColor, ...
        'MarkerFaceColor', 'w', 'LineWidth', 1.5, 'HandleVisibility', 'off');
    breachLabel = sprintf('Crossing at %.2f s', rawBreachTime);
    text(distanceAx, breachLabelX, breachLabelY, breachLabel, ...
        'Color', rawColor, 'HorizontalAlignment', 'right', ...
        'VerticalAlignment', 'middle', 'FontName', 'Arial', ...
        'BackgroundColor', 'w', 'Margin', 4);
end

[minFilteredDistance, minFilteredIndex] = min(distanceFiltered);
minFilteredTime = time(minFilteredIndex);
minLabelX = minFilteredTime - 5*calloutOffset;
minLabelY = minFilteredDistance + 0.24*distanceSpan;
line(distanceAx, [minLabelX minFilteredTime], [minLabelY minFilteredDistance], ...
    'Color', filteredColor, 'HandleVisibility', 'off');
plot(distanceAx, minFilteredTime, minFilteredDistance, 'o', ...
    'Color', filteredColor, 'MarkerFaceColor', 'w', 'LineWidth', 1.5, ...
    'Clipping', 'off', 'HandleVisibility', 'off');
minLabel = sprintf('Minimum clearance: %.2f m\nFinal closure speed: %.5f m/s', ...
    minFilteredDistance, stateFiltered(2, end));
text(distanceAx, minLabelX, minLabelY, minLabel, ...
    'Color', filteredColor, 'HorizontalAlignment', 'right', ...
    'VerticalAlignment', 'middle', 'FontName', 'Arial', ...
    'BackgroundColor', 'w', 'Margin', 4);

speedAx = nexttile(tiles);
plot(speedAx, time, stateRaw(2, :), 'Color', rawColor, 'LineWidth', 1.7);
hold(speedAx, 'on');
plot(speedAx, time, stateFiltered(2, :), 'Color', filteredColor, 'LineWidth', 1.7);
plot(speedAx, time, limitRaw, '--', 'Color', rawColor, 'LineWidth', 1.2);
plot(speedAx, time, limitFiltered, '--', 'Color', filteredColor, 'LineWidth', 1.2);
title(speedAx, 'Closure Speed and Position-Dependent Speed Limits');
ylabel(speedAx, 'Closure speed (m/s)');
legend(speedAx, 'Speed (filter off)', 'Speed (filter on)', 'Speed limit (filter off)', ...
    'Speed limit (filter on)', 'Location', 'northeast');

betaAx = nexttile(tiles);
stairs(betaAx, time, ones(size(time)), ':', 'Color', rawColor, 'LineWidth', 1.5);
hold(betaAx, 'on');
% beta has one value per control interval, so it is one sample shorter than time.
% Repeat beta(end) to match the time vector and extend the last step to the end.
stairs(betaAx, time, [beta beta(end)], 'Color', filteredColor, 'LineWidth', 1.7);
title(betaAx, 'Command Scaling (Figs. 3 and 5)');
ylabel(betaAx, '\beta');
xlabel(betaAx, 'Simulation time (s)');
ylim(betaAx, [-0.05 1.15]);
legend(betaAx, 'Filter off', 'Filter on', 'Location', 'southwest');

allAxes = [distanceAx speedAx betaAx];
linkaxes(allAxes, 'x');
xlim(betaAx, [time(1) time(end)]);
set(allAxes, 'FontName', 'Arial', 'FontSize', 11, 'Box', 'on');
grid(distanceAx, 'on');
grid(speedAx, 'on');
grid(betaAx, 'on');
comparisonFilename = sprintf('Figures2to5_1D_Filter_Comparison_%gs.png', simulationEndTime);
exportgraphics(tiles, fullfile(outputFolder, comparisonFilename), ...
    'Resolution', 180);
if batchStartupOptionUsed
    close([figure1 compareFigure]);
else
    set([figure1 compareFigure], 'Visible', 'on');
end

fprintf('Figure 1, speed limit at 6 m: %.4f m/s\n', ...
    closureSpeedLimit(6, positionUpdateInterval, brakingDeceleration, positionStd));
fprintf('Minimum signed distance (raw / filtered): %.4f / %.4f m\n', ...
    min(distanceRaw), min(distanceFiltered));
fprintf('Breach detected (raw / filtered): %d / %d\n', ...
    any(distanceRaw < 0), any(distanceFiltered < 0));
fprintf('Final speed (%.1f s, raw / filtered): %.5f / %.5f m/s\n', ...
    time(end), stateRaw(2, end), stateFiltered(2, end));
fprintf('Minimum beta: %.4f\n', min(beta));

function limit = closureSpeedLimit(distance, updateInterval, deceleration, positionStd)
    availableDistance = distance - 2*positionStd;
    limit = nan(size(distance));
    defined = availableDistance >= 0;
    speedOffset = deceleration*updateInterval;
    limit(defined) = sqrt(speedOffset^2 + 2*deceleration*availableDistance(defined)) ...
        - speedOffset;
end

function feasible = meetsFenceConstraint(state, input, A, B, boundary, steps, ...
    updateInterval, deceleration, positionStd)
    feasible = true;
    for step = 1:steps
        state = A*state + B*input;
        distance = boundary - state(1);
        approachSpeed = max(state(2), 0);
        requiredDistance = approachSpeed*updateInterval + 2*positionStd ...
            + approachSpeed^2/(2*deceleration);
        if distance < requiredDistance
            feasible = false;
            return;
        end
    end
end
