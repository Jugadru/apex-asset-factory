"""GT staging geometry contract, in Blender coordinates (X right, Y forward, Z up)."""
LENGTH, WIDTH, HEIGHT = 4.65, 2.0, 1.27
RADIUS = .33015
WHEELS = {
    f"{side}_{axle}": (sign * track, y, RADIUS, half_width)
    for side, sign in (("L", -1), ("R", 1))
    for axle, track, y, half_width in (
        ("F", .825, 1.209, .125), ("R", .800, -1.209, .150)
    )
}

# Ring segments, shell sections per station interval, cabin refinement.
PROFILES = ((48, 5, 4), (32, 3, 3), (20, 2, 2), (12, 1, 1))
