"""Original closed-cockpit Endurance bodywork and four authored detail profiles."""
import json
import math
from pathlib import Path

from geometry import Part
from gt import closed_section, sections, wheels

RADIUS = .297
HALF_WIDTHS = {"F": .125, "R": .150}
HARDPOINTS = {
    f"{side}_{axle}": (sign * track, y, RADIUS, HALF_WIDTHS[axle])
    for side, sign in (("L", -1), ("R", 1))
    for axle, track, y in (("F", .825, 1.30), ("R", .800, -1.30))
}
PROFILES = ((40, 5, 4), (28, 3, 3), (20, 2, 2), (12, 1, 1))
PALETTE = {"Roof": ((.045, .13, .39), .42, .25),
           "Lamp": ((.65, .82, 1.), .18, .24),
           "Gold": ((.78, .53, .18), .68, .27)}

# Y, quarter-panel half-width, central deck, shoulder, undercut.
DECK = (
    (-2.49,.81,.49,.47,.20),(-2.34,.91,.54,.56,.15),(-1.93,.96,.58,.65,.15),
    (-1.64,.985,.62,.73,.13),(-1.30,1.,.64,.79,.13),(-.96,.96,.61,.69,.13),
    (-.64,.88,.54,.52,.13),(-.22,.84,.51,.50,.14),(.25,.855,.51,.50,.14),
    (.65,.89,.52,.53,.14),(.96,.95,.53,.65,.14),(1.30,1.,.54,.778,.13),
    (1.62,.985,.49,.71,.13),(1.92,.945,.41,.57,.132),
    (2.24,.88,.35,.44,.14),(2.48,.79,.29,.35,.16),
)
# Low central canopy, tapering into the engine cover.
CANOPY = (
    (-1.52,.33,.15,.64,.55),(-1.22,.44,.24,.80,.58),(-.88,.48,.30,.97,.56),
    (-.54,.49,.32,1.073,.55),(-.27,.47,.33,1.08,.53),(.03,.44,.31,1.058,.51),
    (.33,.40,.26,.95,.50),(.59,.36,.20,.785,.50),(.84,.31,.14,.58,.505),
)


def bodywork(detail, level):
    shell = Part("BodyShell")
    stations = sections(DECK, detail)
    rings = []
    for index, (y, width, deck, shoulder, sill) in enumerate(stations):
        distance = min(abs(y - 1.30), abs(y + 1.30))
        clearance_radius = .405 if level < 2 else .435
        arch = RADIUS + math.sqrt(max(0., clearance_radius**2 - distance**2))
        fade = min(1., max(0., (clearance_radius + .045 - distance) / .045))
        lip = sill + max(0., arch - sill) * fade
        shoulder = max(shoulder, lip + .045)
        right = [(width*.60,sill),(width*.64,lip),(width*.86,lip+.008),
                 (width*.977,lip+.017),(width,shoulder-.022),
                 (width*.961,shoulder),(width*.85,shoulder+.005),
                 (width*.69,max(deck*.57+shoulder*.43,lip+.050)),
                 (width*.60,max(deck+.009,lip+.039)),(width*.48,deck),(0,deck)]
        if index in (0, len(stations) - 1):
            # A convex end ring gives Blender a stable fan and UV chart.
            crown = max(deck, shoulder)
            center = (crown + sill) * .5
            rise = (crown - sill) * .5
            angles = [math.pi * (i / len(right) - .5) for i in range(1, len(right) + 1)]
            right = [(width * math.cos(angle) if i < len(angles) - 1 else 0.,
                      center + rise * math.sin(angle)) for i, angle in enumerate(angles)]
            rings.append(closed_section(y, right, sill))
        else:
            rings.append(closed_section(y, right, sill + .005))
    span = DECK[-1][0] - DECK[0][0]
    shell.loft(rings, "Paint", uv_rows=[(y-DECK[0][0])/span for y, *_ in stations], cap_density=1.5)
    return shell


def cockpit(detail):
    canopy = Part("Canopy")
    rings = []
    for y, width, top, height, base in sections(CANOPY, detail):
        rise = height - base
        right = [(width*.87,base),(width,base+.08*rise),(width*.97,base+.43*rise),
                 (top*1.13,base+.83*rise),(top,base+.98*rise),(0,height)]
        rings.append(closed_section(y, right, base-.01))

    def finish(row, panel):
        y = (rings[row][0][1] + rings[row+1][0][1]) * .5
        if panel in (0,1,10,11):
            return "Trim"
        if y < -.99 or (y < .04 and panel in (4,5,6,7)):
            return "Roof"
        return "Glass"

    canopy.loft(rings, finish)
    return canopy


def aero(level):
    modules = []
    for name, center, size, material, bevel in (
        ("FrontSplitter",(0,2.325,.108),(1.66,.35,.060),"Carbon",.018),
        ("FrontGrille",(0,2.490,.2754),(1.21,.019,.145),"Trim",.008),
        ("RearDiffuser",(0,-2.30,.108),(1.60,.40,.085),"Carbon",.016),
    ):
        part = Part(name, center)
        part.box(center, size, material, bevel)
        if name == "RearDiffuser" and level < 2:
            for x in (-.65,-.43,-.21,.21,.43,.65):
                part.box((x,-2.28,.105),(.022,.36,.107),"Carbon",.006)
        modules.append(part)
    fin = Part("DorsalFin")
    fin.loft([[(x,y,z) for x,z in ((-width,base),(width,base),(width*.55,top),(-width*.55,top))]
              for y,width,base,top in ((-2.05,.019,.55,.935),(-1.72,.026,.57,.957),
                                       (-1.28,.032,.63,.932),(-.90,.023,.76,.895))], "Roof")
    modules.append(fin)
    wing = Part("RearWing")
    airfoil = ((-.21,-.012),(-.15,-.037),(-.05,-.041),(.12,-.011),
               (.16,.008),(.08,.030),(-.07,.033),(-.17,.020))
    wing.loft([[(x,-2.16+y*scale,.920+z*scale) for y,z in airfoil]
               for x,scale in ((-.89,.82),(-.64,1),(.64,1),(.89,.82))], "Carbon")
    for sign in (-1,1):
        wing.box((sign*.89,-2.18,.921),(.034,.42,.175),"Roof",.014)
    modules.append(wing)
    for side, sign in (("L",-1),("R",1)):
        for name, center, size, material, bevel in (
            ("WingSupport",(.48,-2.15,.6912),(.051,.175,.43),"Carbon",.012),
            ("FrontIntake",(.58,2.475,.270),(.31,.034,.094),"Trim",.016),
            ("Taillight",(.54,-2.48,.4644),(.48,.035,.041),"Tail",.013),
            ("SideSkirt",(.85,0,.1566),(.17,1.33,.071),"Carbon",.017),
        ):
            location = (sign*center[0],center[1],center[2])
            part = Part(f"{name}_{side}", location)
            part.box(location, size, material, bevel)
            modules.append(part)
        head = Part(f"Headlight_{side}")
        # Taper the housing into the nose slope rather than mounting a block above it.
        for material, radial_scale, raise_z in (("LampHousing",1.,0.),("Lamp",.72,.013)):
            head.loft([[(sign*(x + width*radial_scale*math.cos(i*math.tau/8)), y,
                         z + raise_z + height*radial_scale*math.sin(i*math.tau/8))
                        for i in range(8)]
                       for y,x,z,width,height in ((2.22,.71,.386,.080,.017),
                                                  (2.31,.675,.364,.108,.022),
                                                  (2.41,.632,.340,.078,.018),
                                                  (2.46,.604,.328,.040,.009))], material)
        modules.append(head)
        if level < 3:
            mirror = Part(f"Mirror_{side}",(sign*.62,.475,.7344))
            mirror.box((sign*.62,.475,.7344),(.171,.104,.047),"Roof",.015)
            mirror.box((sign*.511,.450,.692),(.25,.028,.031),"Carbon",.009,-.25)
            modules.append(mirror)
        if level < 2:
            louver = Part(f"FenderLouvers_{side}")
            for i in range(6 if level == 0 else 3):
                louver.box((sign*.810,1.20+i*.062,.786-i*.004),(.179,.023,.022),"Trim",.005)
            modules.append(louver)
    return modules


def design(level):
    sides, shell_detail, cabin_detail = PROFILES[level]
    parts = [bodywork(shell_detail,level),cockpit(cabin_detail),
             *aero(level),*wheels(sides,level,wheel_layout=HARDPOINTS,radius=RADIUS)]
    contract = json.loads(Path(__file__).with_name("godot").joinpath("legacy-endurance-contract.json").read_text())
    for part in parts:
        if part.name in contract["nodes"]:
            x,y,z = contract["nodes"][part.name]["position"]
            part.origin.x, part.origin.y, part.origin.z = x,-z,y
    return parts
