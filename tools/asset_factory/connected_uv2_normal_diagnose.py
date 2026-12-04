"""Bounded localization of inverted normal texels. No modification to baked pixels."""
import math

def barycentric(p,a,b,c):
    x,y=p
    u,v=b[0]-a[0],b[1]-a[1]
    s,t=c[0]-a[0],c[1]-a[1]
    det=u*t-v*s
    if det==0:return None
    j=((x-a[0])*t-(y-a[1])*s)/det
    k=(u*(y-a[1])-v*(x-a[0]))/det
    return (1-j-k,j,k)

def interior_weights(p,points,margin=.25):
    a,b,c=points
    w=barycentric(p,a,b,c)
    if w is None or min(w)<=0:return None
    twice=abs((b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0]))
    for i in range(3):
        j,k=(i+1)%3,(i+2)%3
        edge=math.dist(points[j],points[k])
        if edge<=0 or w[i]*twice/edge<=margin:return None
    return w

def locate(mesh,uv0,uv2,pixels,res):
    # pixels are (x,y) with Blender's lower-left origin.
    # Bound output; distinguish a missing or ambiguous owner from a proven one.
    from mathutils import Vector
    mesh.calc_loop_triangles()
    layers=mesh.uv_layers
    coords0=layers[uv0].data
    coords2=layers[uv2].data
    frames={}
    for uv in (uv0,uv2):
        mesh.calc_tangents(uvmap=uv)
        try:
            frames[uv]=[(tuple(loop.tangent),float(loop.bitangent_sign)) for loop in mesh.loops]
        finally:mesh.free_tangents()
    normals=[tuple(n.vector) for n in mesh.corner_normals]
    matches={p:[] for p in pixels}
    for tri in mesh.loop_triangles:
        loops=list(tri.loops)
        points=[tuple(float(v)*res for v in coords2[i].uv) for i in loops]
        lo=[min(q[d] for q in points) for d in range(2)]
        hi=[max(q[d] for q in points) for d in range(2)]
        for x,y in pixels:
            p=x+.5,y+.5
            if not all(lo[d]<p[d]<hi[d] for d in range(2)):continue
            w=interior_weights(p,points)
            if w is None:continue
            positions=[tuple(mesh.vertices[i].co) for i in tri.vertices]
            face=(Vector(positions[1])-Vector(positions[0])).cross(Vector(positions[2])-Vector(positions[0]))
            face_len=face.length
            n=sum((Vector(normals[i])*weight for i,weight in zip(loops,w)),Vector((0,0,0)))
            n_len=n.length
            dot=float(face.normalized().dot(n.normalized())) if face_len and n_len else None
            def frame(uv):
                t=sum((Vector(frames[uv][i][0])*weight for i,weight in zip(loops,w)),Vector((0,0,0)))
                signs=[frames[uv][i][1] for i in loops]
                return {"corner_tangents":[frames[uv][i][0] for i in loops],
                        "corner_signs":signs,"interpolated_length":float(t.length),
                        "normal_dot":float(n.normalized().dot(t.normalized())) if n_len and t.length else None}
            material=mesh.materials[tri.material_index]
            node=next(n for n in material.node_tree.nodes if n.type=="BSDF_PRINCIPLED")
            normal=node.inputs["Normal"].links[0].from_node
            tex=normal.inputs["Color"].links[0].from_node.image
            matches[(x,y)].append({"triangle":tri.index,"polygon":tri.polygon_index,
                "material":material.name,"normal_image":tex.name,"normal_strength":float(normal.inputs["Strength"].default_value),
                "barycentric":w,"positions":positions,"geometric_double_area":float(face_len),
                "corner_normals":[normals[i] for i in loops],"interpolated_normal_length":float(n_len),
                "face_normal_dot":dot,"uv0":[tuple(coords0[i].uv) for i in loops],
                "uv2_px":points,"uv0_frame":frame(uv0),"uv2_frame":frame(uv2)})
    return matches

def diagnose(mesh,uv0,uv2,rgba,interior,res):
    import numpy as np
    bad=np.argwhere(interior & (rgba[:,:,2]<.5))
    count=len(bad)
    chosen=[(int(x),int(y)) for y,x in bad[:64]]
    matches=locate(mesh,uv0,uv2,chosen,res) if chosen else {}
    records=[{"xy":p,"rgba":rgba[p[1],p[0]].tolist(),"owners":matches[p]} for p in chosen]
    return {"status":"PASS" if count==0 else "FAIL","negative_z_pixels":count,
            "localized":sum(len(r["owners"])==1 for r in records),
            "ambiguous":sum(len(r["owners"])>1 for r in records),
            "unlocated":sum(not r["owners"] for r in records),
            "examples_truncated":count>len(records),"records":records,
            "origin":"Blender bottom-left","scope":"joined diagnostic mesh; not original object IDs"}
