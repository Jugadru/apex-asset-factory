"""Original GT design, modeled independently from the legacy mesh."""
import math

from contract import PROFILES, RADIUS, WHEELS
from geometry import Part


# Y, half-width, hood/deck centre, fender shoulder, rocker height.
BODY = (
    (-2.29245,.71,.55,.51,.23), (-2.16,.87,.65,.61,.18),
    (-1.87,.95,.71,.68,.14), (-1.52,.987,.745,.755,.115),
    (-1.209,1.,.745,.808,.115), (-.88,.956,.755,.765,.115),
    (-.56,.893,.75,.69,.115), (-.16,.855,.745,.655,.115),
    (.25,.862,.742,.647,.115), (.71,.913,.709,.671,.115),
    (.97,.969,.664,.704,.115), (1.209,1.,.622,.737,.115),
    (1.46,.984,.577,.678,.115), (1.73,.934,.521,.569,.13),
    (2.04,.863,.467,.495,.14), (2.22,.792,.422,.435,.16),
    (2.31105,.717,.377,.373,.19),
)
# Y, half width at the sill, top width, crown, foot.
CABIN = (
    (-1.58,.45,.26,.733,.658), (-1.23,.54,.29,.841,.695),
    (-.88,.577,.33,1.011,.710), (-.60,.574,.386,1.189,.719),
    (-.32,.555,.417,1.255,.733), (-.08,.543,.414,1.270,.738),
    (.19,.527,.392,1.247,.732), (.40,.515,.366,1.160,.721),
    (.70,.502,.309,.921,.695), (.92,.474,.276,.730,.641),
)


def sections(controls, subdivisions):
    """Cubic Hermite interpolation, with flat tangents at extrema."""
    def slope(previous, current, following):
        left, right = current - previous, following - current
        return 2*left*right/(left+right) if left*right > 0 else 0.
    result = []
    for index, (start, end) in enumerate(zip(controls, controls[1:])):
        previous = controls[max(0, index - 1)]
        following = controls[min(len(controls)-1, index + 2)]
        for step in range(subdivisions):
            t = step / subdivisions
            values = [start[0] + (end[0]-start[0])*t]
            for p, a, b, q in zip(previous[1:], start[1:], end[1:], following[1:]):
                da, db = slope(p,a,b), slope(a,b,q)
                values.append((2*t**3-3*t*t+1)*a + (t**3-2*t*t+t)*da
                              + (-2*t**3+3*t*t)*b + (t**3-t*t)*db)
            result.append(values)
    return result + [controls[-1]]


def closed_section(y, right, floor):
    return ([(0, y, floor)] + [(x,y,z) for x,z in right]
            + [(-x,y,z) for x,z in reversed(right[:-1])])


def build_shell(detail, level):
    body = Part("BodyShell")
    controls = sections(BODY, detail)
    rings = []
    for y, w, centre, shoulder, sill in controls:
        # New sculpted arches leave radial clearance above every tire.
        offset = min(abs(y - 1.209), abs(y + 1.209))
        # Coarser chords need additional opening around the steered tire envelope.
        radius = .443 if level >= 2 else .413
        arch = RADIUS + math.sqrt(max(0, radius**2 - offset**2))
        fade = min(1., max(0., (radius+.037-offset)/.037))
        sill += max(0., arch-sill) * fade
        shoulder = max(shoulder, sill + .065)
        middle = (.46 if level < 2 else .54)
        right = [
            (w*.63,sill), (w*.935,sill+.010), (w*.969,sill+.022),
            (w*.992,sill+.034), (w,sill+.57*(shoulder-sill)),
            (w*.983,shoulder-.010), (w*.934,shoulder+.008),
            (w*.81, .55*centre+.45*shoulder), (w*middle,centre-.008), (0,centre),
        ]
        floor = min(sill + .003, centre - .12)
        rings.append(closed_section(y,right,floor))
    rows = [(station[0]-BODY[0][0])/(BODY[-1][0]-BODY[0][0]) for station in controls]
    body.loft(rings, "Paint", uv_rows=rows)
    return body


def build_cabin(detail):
    canopy = Part("Canopy")
    rings = []
    for y, w, roof, crown, base in sections(CABIN, detail):
        h = crown-base
        right = [(w*.82,base),(w,base+h*.10),(w*.94,base+h*.44),
                 (roof*1.09,base+h*.88),(roof,base+h*.98),(0,crown)]
        rings.append(closed_section(y, right, base-.014))

    def cabin_finish(row, column):
        y = (rings[row][0][1]+rings[row+1][0][1])/2
        if column in (0,1,10,11):
            return "Trim"
        roof_surface = column in (4,5,6,7)
        if -.60 <= y <= .405 and roof_surface:
            return "Roof"
        if -.67 <= y <= -.60 or .385 <= y <= .44 or -.285 <= y <= -.20:
            return "Trim"
        return "Glass"

    canopy.loft(rings, cabin_finish)
    return canopy


def mirrored(side, name, center, size, material, bevel=.015, tilt=0.):
    part = Part(f"{name}_{side}", center)
    part.box(center, size, material, bevel, tilt)
    return part


def aero(level):
    parts = []
    for name, center, size, slot, bevel, tilt in (
        ("FrontSplitter",(0,2.16225,.127),(1.71,.3255,.060),"Carbon",.020,.02),
        ("FrontGrille",(0,2.31570,.32385),(1.015,.0186,.188),"Trim",.030,0),
        ("RearDiffuser",(0,-2.139,.127),(1.58,.372,.074),"Carbon",.020,-.16),
    ):
        part = Part(name, center)
        part.box(center,size,slot,bevel,tilt)
        if level < 2 and name == "RearDiffuser":
            for x in (-.66,-.43,-.21,.21,.43,.66):
                part.box((x,-2.139,.104),(.023,.34,.115),"Carbon",.009,-.14)
        if level == 0 and name == "FrontGrille":
            for z in (.260,.289,.318,.347,.376):
                part.box((0,2.322,z),(.91,.006,.009),"Metal",.003)
        parts.append(part)

    wing = Part("RearWing")
    airfoil = [(-.23,-.013),(-.16,-.04),(-.05,-.043),(.10,-.017),
               (.15,.006),(.09,.023),(-.05,.032),(-.19,.024)]
    wing.loft([[(x,-2.04+y*s,1.095+z*s+abs(x)*.026) for y,z in airfoil]
               for x,s in ((-.88,.76),(-.66,1),(.66,1),(.88,.76))], "Carbon")
    for sign in (-1,1):
        wing.box((sign*.886,-2.075,1.116),(.034,.44,.209),"Carbon",.012,-.12)
    parts.append(wing)
    for side, sign in (("L",-1),("R",1)):
        for name, center, size, mat, bevel, tilt in (
            ("WingSupport",(.48,-1.9995,.8128),(.067,.19,.54),"Carbon",.018,-.18),
            ("SideSkirt",(.85,0,.18415),(.20,1.61,.092),"Carbon",.022,0),
            ("FrontIntake",(.58,2.30175,.3175),(.41,.024,.105),"Trim",.026,-.1),
            ("Taillight",(.54,-2.3064,.5461),(.52,.032,.078),"Tail",.018,0),
        ):
            position = (sign*center[0],center[1],center[2])
            parts.append(mirrored(side,name,position,size,mat,bevel,tilt))
        head = Part(f"Headlight_{side}")
        lens = [(1.91,.817,.515,.069,.074), (2.05,.749,.484,.115,.090),
                (2.19,.674,.441,.124,.074), (2.295,.597,.393,.097,.047),
                (2.314,.574,.365,.072,.025)]
        head.loft([[(sign*(x+w*math.cos(i*math.tau/8)),y,z+h*math.sin(i*math.tau/8))
                    for i in range(8)] for y,x,z,w,h in lens], "LampHousing")
        if level < 3:
            head.loft([[(sign*(x+w*.20+.043*math.cos(i*math.tau/8)), y+.006,
                          z+h*.83+.009*math.sin(i*math.tau/8)) for i in range(8)]
                       for y,x,z,w,h in lens], "Lamp")
        parts.append(head)
        if level < 3:
            mirror = mirrored(side,"Mirror",(sign*.62,.44175,.8636),(.202,.157,.077),"Roof",.018)
            mirror.box((sign*.565,.409,.821),(.125,.029,.068),"Carbon",.010,-.5)
            parts.append(mirror)
        if level < 2:
            gill = Part(f"FenderLouvers_{side}")
            for i in range(5 if level == 0 else 3):
                y = 1.03 + i*.088
                gill.box((sign*.786,y,.684-(y-1.20)*.08),(.235,.029,.021),"Trim",.007,-.1)
            parts.append(gill)
    return parts


def wheels(sides, level, *, wheel_layout=WHEELS, radius=RADIUS):
    parts = []
    for key, (x,y,z,hw) in wheel_layout.items():
        center = x,y,z
        sign = math.copysign(1,x)
        tire = Part("Wheel_"+key, center, axle=True)
        tire_scale = radius / RADIUS
        specs = [(-hw,.245),(-hw,.272),(-hw*.99,.297),(-hw*.86,.318),(-hw*.63,RADIUS),
                 (hw*.63,RADIUS),(hw*.86,.318),(hw*.99,.297),(hw,.272),(hw,.245)]
        if level >= 2:
            specs = [specs[i] for i in (0,2,4,5,7,9)]
        tire.cylinder(center,[(x, r*tire_scale) for x,r in specs],sides,"Rubber",loop=True)
        parts.append(tire)

        rim = Part("Rim_"+key,center,axle=True)
        rim.cylinder(center,[(-hw*.92,.234),(hw*.99,.234),(hw*.99,.253),(-hw*.92,.253)],
                     sides,"Alloy",loop=True)
        parts.append(rim)
        hub = Part("Hub_"+key,center,axle=True)
        hub.cylinder(center,[(-.075,.095),(.075,.095)],sides,"Metal")
        parts.append(hub)
        nut = Part("CenterNut_"+key,center,axle=True)
        nut.cylinder(center,[(sign*hw*.88,.050),(sign*(hw+.009),.048)],8,"Gold")
        parts.append(nut)

        spokes = Part("Spokes_"+key,center,axle=True)
        count = (10, 8, 6, 5)[level]
        for i in range(count):
            angle = i*math.tau/count
            skew = .17 if level < 2 else 0.
            rings = []
            for radius, width, phase, depth in ((.066,.035,angle,.044),(.14,.027,angle+skew,.027),
                                                  (.237,.019,angle+2*skew,.029)):
                s,c = math.sin(phase),math.cos(phase)
                rings.append([(x+sign*hw*.86+dx,y+c*radius-s*dy,z+s*radius+c*dy)
                              for dx,dy in ((-depth,-width/2),(depth,-width/2),(depth,width/2),(-depth,width/2))])
            spokes.loft(rings,"Alloy")
        parts.append(spokes)
        if level < 3:
            brake = Part("BrakeDisc_"+key,center,axle=True)
            brake.cylinder(center,[(sign*.034,.198),(sign*.055,.201),(sign*.071,.198)],sides,"Metal")
            parts.append(brake)
            caliper = Part("Caliper_"+key,center,axle=True)
            caliper.box((x+sign*.066,y+.146,z+.100),(.082,.117,.106),"Gold",.018)
            parts.append(caliper)
        # Mechanical anchor inherits the wheel pivot, leaving sporting physics to the host.
        if level < 2:
            arm = Part("Suspension_"+key,center)
            arm.box((x-sign*.175,y,z-.045),(.38,.054,.048),"Metal",.012)
            arm.box((x-sign*.188,y,z+.089),(.38,.047,.046),"Metal",.011)
            parts.append(arm)
    return parts


def design(level):
    sides, shell_detail, cabin_detail = PROFILES[level]
    return [build_shell(shell_detail,level),build_cabin(cabin_detail),*aero(level),*wheels(sides,level)]
