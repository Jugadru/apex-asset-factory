"""Original modern open-wheel design. The legacy mesh supplies transforms only."""
import math

from mathutils import Vector

from geometry import Part
from gt import closed_section, sections
from monoposto_2012 import foil, oval_ring, pylon, wheels

PALETTE = {
    "Roof": ((.092,.021,.010),.44,.26),
    "Gold": ((.73,.24,.072),.78,.30),
    "Alloy": ((.12,.125,.14),.83,.24),
}
PROFILES = ((36, 5, 5), (28, 3, 3), (20, 2, 2), (12, 1, 1))
# Y, half-width, sill, shoulder, cockpit rim, centre.
TUB = (
    (-1.99,.111,.172,.310,.337,.320), (-1.80,.167,.149,.442,.506,.479),
    (-1.55,.235,.143,.499,.570,.556), (-1.19,.276,.131,.590,.682,.655),
    (-.85,.306,.117,.667,.727,.700), (-.55,.338,.119,.712,.726,.701),
    (-.40,.356,.120,.724,.694,.573), (-.24,.365,.123,.716,.518,.381),
    (.02,.364,.121,.721,.502,.336), (.25,.356,.119,.697,.476,.301),
    (.49,.335,.124,.662,.503,.327), (.69,.304,.132,.611,.535,.393),
    (.91,.279,.145,.579,.591,.568), (1.16,.240,.158,.519,.540,.516),
    (1.48,.199,.169,.447,.481,.453), (1.79,.154,.161,.355,.397,.375),
    (2.08,.128,.151,.278,.311,.291), (2.29,.098,.149,.225,.258,.241),
)


def tub(detail):
    chassis = Part("Chassis", art_band=(0.,.435))
    stations = sections(TUB, detail)
    rings = []
    for y,w,z,shoulder,rim,floor in stations:
        h = shoulder-z
        right = [(w*.70,z+.04*h),(w*.94,z+.16*h),(w,z+.43*h),
                 (w*.95,z+.75*h),(w*.83,shoulder),(w*.68,shoulder+.12*h),
                 (w*.52,rim),(w*.39,floor+.09*h),(0,floor)]
        rings.append(closed_section(y,right,z))

    def surface(row, col):
        y = (stations[row][0]+stations[row+1][0])/2
        return "Trim" if -.40 < y < .80 and 6 <= col <= 11 else "Paint"

    rows = [(station[0]-TUB[0][0])/(TUB[-1][0]-TUB[0][0]) for station in stations]
    chassis.loft(rings, surface, uv_rows=rows, cap_density=2.6)
    return chassis


def sweep(part, path, sides, material):
    positions = [Vector(point[:3]) for point in path]
    rings = []
    for i, (position, point) in enumerate(zip(positions,path)):
        tangent = (positions[min(i+1,len(path)-1)]-positions[max(i-1,0)]).normalized()
        ref = Vector((1,0,0)) if abs(tangent.z) > .92 else Vector((0,0,1))
        across = tangent.cross(ref).normalized()
        vertical = tangent.cross(across)
        radius, flatten = point[3:]
        rings.append([tuple(position + radius * (across*math.cos(a*math.tau/sides)
                      + flatten*vertical*math.sin(a*math.tau/sides))) for a in range(sides)])
    part.loft(rings, material)
    return part


def halo(level):
    half = [
        (-.253,-.48,.695,.043,.84),(-.286,-.31,.802,.032,.86),
        (-.301,-.03,.855,.026,.81),(-.283,.27,.855,.026,.82),
        (-.247,.51,.845,.025,.85),(-.178,.683,.832,.025,.85),
        (-.093,.773,.814,.027,.84),(0.,.800,.810,.028,.83),
    ]
    if level == 3:
        half = [half[i] for i in (0,1,2,4,5,7)]
    path = half + [(-x,y,z,r,f) for x,y,z,r,f in reversed(half[:-1])]
    ring = sweep(Part("Halo_Ring"), path, 12 if level < 2 else 8, "Carbon")
    post = sweep(Part("Halo_Front_Post"), [(0,.874,.521,.031,.94),(0,.858,.656,.029,.93),
                 (0,.825,.745,.025,.91),(0,.795,.813,.024,.93)], 10 if level < 2 else 8,"Carbon")
    return ring,post


def sidepods(level, detail):
    parts = []
    controls = (
        (-1.49,.277,.035,.287,.073),(-1.19,.335,.089,.284,.090),
        (-.90,.402,.153,.318,.133),(-.66,.451,.171,.347,.149),
        (-.40,.482,.168,.405,.161),(-.08,.492,.157,.438,.171),
        (.24,.485,.146,.468,.150),(.48,.470,.130,.470,.112),
        (.58,.454,.100,.453,.078),
    )
    stations = sections(controls,detail)
    for side,sign,band in (("L",-1,(.445,.132)),("R",1,(.585,.132))):
        pod = Part("Sidepod_"+side, art_band=band)
        rings = [oval_ring((sign*x,y,z),w,h,16 if level < 2 else 12) for y,x,w,z,h in stations]
        pod.loft(rings,"Paint", uv_rows=[(s[0]-controls[0][0])/(controls[-1][0]-controls[0][0]) for s in stations])
        lip = Part("Sidepod_inlet_"+side,(sign*.477,.168,.44))
        lip.loft([oval_ring((sign*.455,y,.455),w,h,12) for y,w,h in (
            (.585,.123,.085),(.619,.112,.072),(.612,.087,.053),(.584,.092,.058))],
            "Trim",loop=True,cap=False)
        parts.extend((pod,lip))
        if level < 3:
            floor_edge = Part("Floor_Fence_"+side)
            floor_edge.loft([oval_ring((sign*x,y,z),w,h,8) for y,x,z,w,h in (
                (-.94,.539,.132,.016,.029),(-.59,.614,.119,.024,.026),
                (-.15,.635,.120,.020,.026),(.24,.613,.144,.021,.047),
                (.66,.494,.162,.019,.064))],"Carbon")
            parts.append(floor_edge)
    return parts


def body_aux(level):
    floor = Part("Floor",(0,-.384,.132))
    floor.loft([oval_ring((0,y,z),w,h,12) for y,w,z,h in (
        (-1.96,.32,.175,.051),(-1.64,.385,.141,.043),(-1.35,.472,.125,.032),
        (-.91,.558,.092,.025),(-.55,.648,.085,.021),(.18,.646,.087,.021),
        (.52,.552,.097,.022),(.94,.286,.123,.026))], "Carbon")
    air = Part("Airbox")
    air.loft([oval_ring((0,y,z),w,h,16 if level < 2 else 12) for y,w,z,h in (
        (-1.61,.080,.545,.106),(-1.24,.143,.634,.141),(-.92,.151,.756,.181),
        (-.65,.158,.921,.179),(-.50,.150,.935,.145),(-.43,.127,.942,.119))],"Roof")
    intake = Part("Airbox_Lip")
    intake.loft([oval_ring((0,y,.955),w,h,12) for y,w,h in (
        (-.43,.127,.101),(-.387,.101,.090),(-.391,.080,.064),(-.43,.095,.074))],
        "Trim",loop=True,cap=False)
    spine = Part("Engine_Spine")
    spine.loft([oval_ring((0,y,z),w,h,8) for y,z,w,h in (
        (-1.88,.569,.011,.039),(-1.59,.635,.012,.085),
        (-1.22,.711,.013,.147),(-.92,.795,.016,.139),
        (-.64,.912,.022,.069))],"Roof")
    parts = [floor,air,intake,spine]
    if level < 3:
        for name, origin, position, size, pitch in (
            ("Cockpit_Seat",(0,.0672,.321935892),(0,.18,.337),(.30,.42,.073),.05),
            ("Cockpit_Backrest",(0,-.0864,.419668704),(0,-.11,.479),(.32,.163,.208),.65),
            ("Steering_Display",(0,.4176,.420732945),(0,.51,.526),(.15,.046,.087),.10),
        ):
            part = Part(name,origin)
            part.box(position,size,"Trim",.014,pitch)
            parts.append(part)
    if level < 2:
        rim = Part("Steering_Rim")
        rim.loft([oval_ring((0,y,.526),w,h,12) for y,w,h in (
            (.483,.127,.076),(.523,.122,.076),(.524,.095,.052),(.485,.096,.051))],
            "Carbon",loop=True,cap=False)
        mirrors = Part("Mirrors")
        for sign in (-1,1):
            pylon(mirrors,sign,((.28,.527,.608,.024,.039),(.398,.449,.745,.011,.018)))
            mirrors.box((sign*.426,.452,.751),(.136,.106,.046),"Roof",.014)
        parts.extend((rim,mirrors))
    return parts


def aero(level):
    front = foil(Part("FrontWing"),[
        (-.90,2.135,.176,.163,.094,-.022),(-.63,2.165,.171,.215,.095,-.025),
        (-.31,2.183,.159,.217,.080,-.025),(0,2.18,.14,.220,.084,-.008),
        (.31,2.183,.159,.217,.080,-.025),(.63,2.165,.171,.215,.095,-.025),
        (.90,2.135,.176,.163,.094,-.022)],"Carbon")
    rear = foil(Part("RearWing"),[
        (-.65,-2.177,.870,.159,.153,.030),(-.43,-2.158,.891,.194,.166,.024),
        (0,-2.124,.899,.206,.162,.027),(.43,-2.158,.891,.194,.166,.024),
        (.65,-2.177,.870,.159,.153,.030)],"Carbon")
    flap = foil(Part("DRS_Flap",(0,-2.235,1.01)),[
        (-.632,-2.235,1.008,.105,.071,.025),(-.33,-2.226,1.018,.129,.073,.027),
        (.33,-2.226,1.018,.129,.073,.027),(.632,-2.235,1.008,.105,.071,.025)],"Roof")
    support = Part("RearWing_support",(0,-2.016,.627))
    nose_pylons = Part("Nose_Pylons")
    parts = [front,rear,flap,support,nose_pylons]
    for side,sign in (("L",-1),("R",1)):
        pylon(support,sign,((.105,-1.885,.285,.030,.089),(.134,-1.98,.510,.024,.063),
                            (.152,-2.07,.704,.020,.063),(.153,-2.127,.916,.024,.052)))
        pylon(nose_pylons,sign,((.072,2.216,.145,.013,.074),(.080,2.225,.190,.012,.064),
                                (.076,2.172,.248,.013,.056)))
        front_end = Part("Front_endplate_"+side,(sign*.8568,2.184,.275))
        front_end.loft([oval_ring((sign*x,y,z),w,h,8) for y,x,z,w,h in (
            (1.911,.864,.295,.022,.071),(2.08,.878,.262,.019,.094),
            (2.24,.880,.230,.020,.078),(2.37,.883,.196,.016,.043))],"Roof")
        rear_end = Part("Rear_endplate_"+side,(sign*.648,-2.184,.924))
        rear_end.box((sign*.659,-2.184,.897),(.052,.432,.328),"Roof",.018,.09)
        parts.extend((front_end,rear_end))
        if level < 3:
            winglet = foil(Part("Front_flap_"+side),[
                (sign*.23,2.156,.211,.073,.063,.022),(sign*.47,2.13,.263,.108,.073,.045),
                (sign*.67,2.102,.282,.113,.074,.045),(sign*.865,2.113,.258,.112,.062,.045)],"Roof")
            parts.append(winglet)
        if level < 2:
            cascade = foil(Part("Cascade_"+side),[(sign*.38,2.052,.287,.051,.056,.03),
                            (sign*.57,2.015,.327,.066,.064,.044),
                            (sign*.855,1.96,.313,.062,.055,.039)],"Carbon")
            parts.append(cascade)
    if level < 2:
        diffuser = Part("Diffuser_Vanes")
        for x in (-.26,-.13,0,.13,.26):
            diffuser.box((x,-1.717,.139),(.022,.426,.123),"Carbon",.007,-.14)
        parts.append(diffuser)
    return parts


def design(level):
    sides, detail, body_detail = PROFILES[level]
    return [tub(detail),*halo(level),*sidepods(level,body_detail),
            *body_aux(level),*aero(level),*wheels(level,sides,modern=True)]
