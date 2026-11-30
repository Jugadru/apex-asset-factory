extends Node3D
## Visual-only controller. Physics and gameplay remain in the parent vehicle.
## Caller supplies camera distance to a stable vehicle anchor.
var current_level: int = -1
var levels: Array[Node3D] = []
var thresholds: Array[float] = [25.0, 70.0, 140.0]
var hysteresis: float = 3.0

func configure() -> bool:
    if levels.size() != 0:
        return false
    var found: Array[Node3D] = []
    for i in range(4):
        var child := get_node_or_null("LOD%d" % i) as Node3D
        if child == null:
            return false
        found.append(child)
    if thresholds.size() != 3 or not is_finite(hysteresis) or hysteresis <= 0.0 or thresholds[0] <= hysteresis:
        return false
    for i in range(3):
        if not is_finite(thresholds[i]) or thresholds[i] >= 1e9:
            return false
        if i > 0 and thresholds[i] - thresholds[i - 1] <= 2.0 * hysteresis:
            return false
    levels = found
    _apply(0)
    return true

func _apply(level: int) -> void:
    for i in range(levels.size()):
        levels[i].visible = i == level
    current_level = level

func update_distance(distance: float) -> bool:
    if current_level < 0 or not is_finite(distance) or distance < 0.0 or distance >= 1e9:
        return false
    var next := current_level
    while next < 3 and distance >= thresholds[next] + hysteresis:
        next += 1
    while next > 0 and distance <= thresholds[next - 1] - hysteresis:
        next -= 1
    if next != current_level:
        _apply(next)
    return true
