"""Original 2012 open-wheel car, built from station profiles and removable modules."""
import math

from mathutils import Vector

from geometry import Part
from gt import closed_section, sections


RADIUS = .3135
PROFILES = ((40, 5, 5), (32, 3, 3), (20, 2, 2), (12, 1, 1))
WHEELS = {
    f"{side}_{axle}": (sign * track, y, RADIUS, half_width)
    for side, sign in (("L", -1), ("R", 1))
    for axle, track, y, half_width in (
        ("F", .7695, 1.272, .0945), ("R", .7497, -1.296, .1143)
    )
}
PALETTE = {"Roof": ((.011,.052,.136),.35,.26), "Gold": ((.91,.58,.19),.66,.28)}
# Y, outer half width, sill, Shoulder, top centre, cockpit inner floor.
TUB = (
    (-1.96,.13,.235,.410,.428,.423), (-1.69,.20,.150,.540,.580,.571),
    (-1.34,.26,.138,.645,.710,.704), (-.96,.30,.134,.715,.755,.749),
    (-.63,.33,.138,.757,.789,.784), (-.43,.34,.137,.751,.752,.729),
    (-.30,.35,.134,.739,.676,.540), (-.18,.356,.132,.728,.579,.410),
    (.06,.356,.130,.716,.541,.357), (.31,.347,.135,.697,.524,.332),
    (.52,.333,.143,.684,.559,.383), (.70,.319,.168,.669,.655,.540),
    (.82,.301,.197,.647,.659,.646), (.99,.257,.228,.613,.643,.636),
    (1.06,.235,.249,.548,.575,.568), (1.20,.206,.281,.480,.510,.505),
    (1.49,.161,.288,.445,.470,.465), (1.81,.127,.284,.402,.426,.421),
    (2.10,.097,.278,.345,.366,.360), (2.32,.067,.269,.307,.325,.320),
)


def tub(detail):
    chassis = Part("Chassis", art_band=(0., .435))
    controls = sections(TUB, detail)
    rings = []
    for y, half, bottom, shoulder, crown, inner in controls:
        height = shoulder - bottom
        right = [(half*.77,bottom+.045*height), (half*.93,bottom+.18*height),
                 (half,bottom+.42*height), (half*.97,bottom+.76*height),
                 (half*.86,shoulder), (half*.67,shoulder+.16*height),
                 (half*.55,crown), (half*.42,inner+.032*height), (0,inner)]
        rings.append(closed_section(y,right,bottom))
    u = [(row[0]-TUB[0][0])/(TUB[-1][0]-TUB[0][0]) for row in controls]

    def material(row, band):
        y = (rings[row][0][1]+rings[row+1][0][1])/2
        if -.35 < y < .72 and 6 <= band <= 11:
            return "Trim"
        return "Paint"

    chassis.loft(rings, material, uv_rows=u, cap_density=3.)
    return chassis


def oval_ring(center, width, height, sides):
    x, y, z = center
    return [(x+width*math.cos(i*math.tau/sides),y,z+height*math.sin(i*math.tau/sides))
            for i in range(sides)]


def bodywork(level, detail):
    parts = []
    for side, sign, band in (("L",-1,(.445,.132)), ("R",1,(.585,.132))):
        sidepod = Part(f"Sidepod_{side}", art_band=band)
        controls = (
            (-1.49,.27,.033,.36,.095), (-1.15,.37,.112,.405,.132),
            (-.85,.421,.151,.427,.168), (-.50,.457,.17,.439,.191),
            (-.10,.471,.167,.464,.205), (.22,.471,.151,.485,.195),
            (.39,.468,.131,.481,.144), (.51,.455,.108,.442,.085),
        )
        stations = sections(controls, detail)
        sidepod.loft([oval_ring((sign*x,y,z),w,h,12 if level < 2 else 8)
                      for y,x,w,z,h in stations], "Paint",
                     uv_rows=[(s[0]-controls[0][0])/(controls[-1][0]-controls[0][0]) for s in stations])
        parts.append(sidepod)
        inlet = Part(f"Sidepod_inlet_{side}",(sign*.477,.168,.44))
        inlet.loft([oval_ring((sign*.46,.52,.457),w,h,12)
                    for w,h in ((.106,.067),(.102,.060))] +
                   [oval_ring((sign*.46,.545,.457),w,h,12)
                    for w,h in ((.095,.055),(.111,.073))], "Trim", loop=True, cap=False)
        parts.append(inlet)
    floor = Part("Floor",(0,-.384,.132))
    floor.loft([oval_ring((0,y,z),w,h,12) for y,w,z,h in (
        (-1.91,.36,.144,.04),(-1.44,.45,.124,.028),(-.73,.637,.103,.018),
        (.19,.632,.104,.018),(.57,.515,.103,.018),(.84,.285,.115,.024))],"Carbon")
    parts.append(floor)
    airbox = Part("Airbox")
    airbox.loft([oval_ring((0,y,z),w,h,16 if level < 2 else 12) for y,w,z,h in (
        (-1.81,.10,.54,.068),(-1.40,.142,.64,.103),(-1.04,.163,.772,.167),
        (-.73,.166,.875,.210),(-.52,.153,.906,.194),(-.40,.117,.912,.139))], "Roof")
    parts.append(airbox)

    intake = Part("Airbox_Inlet")
    intake.loft([oval_ring((0,y,.941),w,h,12) for y,w,h in (
        (-.42,.089,.056),(-.40,.119,.073),(-.366,.112,.067),(-.378,.083,.044))],
               "Trim",loop=True,cap=False)
    parts.append(intake)
    if level <= 2:
        for name, origin, center, size, material, tilt in (
            ("Cockpit_Seat",(0,.0672,.325143486),(0,.19,.365),(.35,.42,.075),"Trim",.08),
            ("Cockpit_Backrest",(0,-.0864,.420975506),(0,-.11,.495),(.36,.15,.22),"Trim",.85),
            ("Steering_Display",(0,.4176,.428276747),(0,.53,.575),(.14,.038,.086),"Carbon",.1),
        ):
            part = Part(name,origin)
            part.box(center,size,material,.017,tilt)
            parts.append(part)
    if level < 2:
        steering = Part("Steering_Rim")
        steering.loft([oval_ring((0,y,.572),w,h,12) for y,w,h in (
            (.464,.124,.080),(.494,.124,.080),(.494,.099,.056),(.464,.099,.056))],
                      "Metal",loop=True,cap=False)
        parts.append(steering)
        mirrors = Part("Mirrors")
        for sign in (-1,1):
            mirrors.box((sign*.393,.62,.733),(.143,.097,.065),"Roof",.016)
            mirrors.box((sign*.321,.60,.674),(.029,.033,.135),"Carbon",.009)
        parts.append(mirrors)
    return parts


def foil(part, stations, material):
    section = [(-1,.0),(-.83,-.19),(-.35,-.24),(.33,-.13),(.78,-.01),(1,.14),
               (.76,.25),(.36,.32),(-.31,.25),(-.83,.11)]
    part.loft([[(x,y+a*half,z+b*thick+a*tilt) for a,b in section]
                for x,y,z,half,thick,tilt in stations],material)
    return part


def pylon(part, sign, stations):
    angles = [i*math.tau/8 for i in range(8)]
    part.loft([[(sign*x+w*math.cos(t), y+c*math.sin(t), z) for t in angles]
               for x,y,z,w,c in stations], "Carbon")


def wings(level):
    base = foil(Part("FrontWing"),
                [(-.90,2.205,.188,.126,.091,-.022),(-.61,2.225,.221,.157,.091,-.04),
                 (-.31,2.24,.183,.16,.102,-.02),(0,2.24,.172,.16,.105,0),
                 (.31,2.24,.183,.16,.102,-.02),(.61,2.225,.221,.157,.091,-.04),
                 (.90,2.205,.188,.126,.091,-.022)],"Carbon")
    rear = foil(Part("RearWing"), [(-.644,-2.19,.89,.14,.124,.036),(-.39,-2.16,.895,.169,.13,.036),
                                  (.39,-2.16,.895,.169,.13,.036),(.644,-2.19,.89,.14,.124,.036)],"Carbon")
    flap = foil(Part("DRS_Flap",(0,-2.22,1.0)),
                [(-.64,-2.22,1.0,.106,.076,.03),(.64,-2.22,1.0,.106,.076,.03)],"Roof")
    supports = Part("RearWing_support",(0,-2.016,.627))
    front_mounts = Part("FrontWing_Mounts")
    for sign in (-1,1):
        pylon(supports, sign, ((.101,-1.845,.400,.030,.086),(.115,-1.895,.535,.023,.070),
                               (.139,-1.996,.713,.019,.060),(.150,-2.106,.918,.020,.052)))
        pylon(front_mounts, sign, ((.055,2.242,.174,.016,.046),(.055,2.229,.221,.012,.037),
                                   (.054,2.205,.296,.014,.045)))
    parts = [base,rear,flap,supports,front_mounts]
    for side,sign in (("L",-1),("R",1)):
        endplate = Part(f"Front_endplate_{side}",(sign*.8568,2.184,.275))
        endplate.box((sign*.882,2.203,.278),(.036,.356,.223),"Roof",.012,-.12)
        parts.append(endplate)
        endplate = Part(f"Rear_endplate_{side}",(sign*.648,-2.184,.924))
        endplate.box((sign*.655,-2.184,.898),(.035,.432,.345),"Roof",.013,.12)
        if level == 0:
            for y in (-2.11,-2.04):
                endplate.box((sign*.677,y,.934),(.008,.043,.098),"Trim",.003,.4)
        parts.append(endplate)
        if level < 3:
            front_flap = Part(f"Front_flap_{side}")
            foil(front_flap,[(sign*.278,2.119,.269,.07,.082,.028),
                             (sign*.512,2.108,.33,.095,.08,.030),
                             (sign*.863,2.079,.304,.106,.092,.052)],"Roof")
            parts.append(front_flap)
    if level < 2:
        vanes = Part("Diffuser_Vanes")
        for x in (-.254,-.127,0,.127,.254):
            vanes.box((x,-1.722,.121),(.018,.368,.144),"Carbon",.007,-.12)
        parts.append(vanes)
    return parts


def rod(part, a, b, radius, sides):
    a,b = Vector(a),Vector(b)
    axis = (b-a).normalized()
    u = axis.cross(Vector((0,0,1))).normalized()
    v = axis.cross(u)
    unit = [u*math.cos(i*math.tau/sides)+v*math.sin(i*math.tau/sides) for i in range(sides)]
    part.loft([[tuple(p + q*radius*s) for q in unit]
               for p,s in ((a,.84),(a.lerp(b,.35),1.),(b,.71))],"Carbon")


def wheels(level, sides, *, modern=False):
    parts = []
    for key,(x,y,z,hw) in WHEELS.items():
        sign = math.copysign(1,x)
        center = (x,y,z)
        tire = Part("Wheel_"+key,center,axle=True)
        profile = [(-hw,.211),(-hw,.267),(-hw*.97,.289),(-hw*.85,.306),(-hw*.63,RADIUS),
                   (hw*.63,RADIUS),(hw*.85,.306),(hw*.97,.289),(hw,.267),(hw,.211)]
        if level >= 2:
            profile = [profile[i] for i in (0,2,4,5,7,9)]
        elif modern:
            profile = [profile[i] for i in (0,1,3,4,5,6,8,9)]
        tire.cylinder(center,profile,sides,"Rubber",loop=True)
        rim = Part("Rim_"+key,center,axle=True)
        rim.cylinder(center,[(-hw*.8,.199),(hw*.95,.199),(hw*.95,.219),(-hw*.8,.219)],
                     sides,"Alloy",loop=True)
        if modern:
            # Beveled outer turbine ring integrated into the rotating rim module.
            rim.cylinder(center, [(sign*hw*.87,.175),(sign*hw*.94,.175),
                                  (sign*hw*.98,.207),(sign*hw*.83,.207)],
                         max(12,sides//2), "Carbon", loop=True)
        hub = Part("Hub_"+key,center,axle=True)
        hub.cylinder(center,[(-hw*.60,.077),(hw*.90,.077)],sides,"Metal")
        nut = Part("CenterNut_"+key,center,axle=True)
        nut.cylinder(center,[(sign*hw*.85,.044),(sign*(hw+.01),.043)],8,"Gold")
        spokes = Part("Spokes_"+key,center,axle=True)
        spoke_count = ((10,8,6,5) if modern else (12,9,7,5))[level]
        for i in range(spoke_count):
            angle = i*math.tau/spoke_count
            rings = []
            for r,width,phase,depth in ((.066,.030,angle,.023),(.133,.025,angle+.09,.015),
                                        (.209,.017,angle+.15,.020)):
                s,c = math.sin(phase),math.cos(phase)
                rings.append([(x+sign*hw*.72+dx,y+c*r-s*dy,z+s*r+c*dy)
                              for dx,dy in ((-depth,-width/2),(depth,-width/2),
                                            (depth,width/2),(-depth,width/2))])
            spokes.loft(rings,"Alloy")
        parts.extend((tire,rim,hub,nut,spokes))
        if level < 3:
            disc = Part("BrakeDisc_"+key,center,axle=True)
            disc.cylinder(center,[(sign*.012,.163),(sign*.034,.172),(sign*.045,.168)],
                          max(12,sides//2) if modern else sides,"Metal")
            caliper = Part("Caliper_"+key,center,axle=True)
            caliper.box((x+sign*.030,y+.127,z+.078),(.052,.073,.084),"Gold",.016)
            parts.extend((disc,caliper))
        upright = Part("Upright_"+key,center)
        upright.box((x-sign*(hw+.014),y,z-.003),(.102,.146,.191),"Metal",.014,.10)
        parts.append(upright)
        mount = x - sign*(hw+.035)
        inboard = sign*(.216 if key.endswith("_F") else .245)
        links = (
            ("Lower_Front",(inboard,y+.28,.253),(mount,y+.041,z-.067)),
            ("Lower_Rear",(inboard,y-.27,.221),(mount,y-.053,z-.077)),
            ("Upper_Front",(inboard,y+.21,.445),(mount,y+.031,z+.052)),
            ("Upper_Rear",(inboard,y-.21,.476),(mount,y-.044,z+.060)),
            ("Pushrod",(inboard,y-.04,.551),(mount,y-.031,z-.045)),
        )
        if modern:
            # Match pickups to the new swept tub at each longitudinal station.
            front = key.endswith("_F")
            pickups = ((.133,.233),(.185,.230),(.126,.389),(.181,.444),(.183,.473)) if front else (
                (.217,.254),(.17,.219),(.217,.476),(.18,.453),(.202,.541))
            links = [(label,(sign*px,a[1],pz),b) for (label,a,b),(px,pz) in zip(links,pickups)]
        count = 5 if level < 2 else 4 if level == 2 else 2
        for name,a,b in links[:count]:
            arm = Part(f"Suspension_{name}_{key}")
            rod(arm,a,b,.017 if name != "Pushrod" else .015,8 if level == 0 else 6)
            parts.append(arm)
    return parts


def design(level):
    sides, detail, body_detail = PROFILES[level]
    return [tub(detail), *bodywork(level,body_detail), *wings(level), *wheels(level,sides)]
