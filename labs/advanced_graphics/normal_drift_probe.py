import bpy, numpy as np, json
rng=np.random.default_rng(42)
def run(split):
    pos=[(0,0,0),(1,0,0),(0,1,0),(1,1,0)]
    faces=[(0,1,2),(1,3,2)]
    uv=[(0,0),(1,0),(0,1),(1,1)]
    n=rng.normal(size=(4,3));n[:,2]=abs(n[:,2])+0.01;n/=np.linalg.norm(n,axis=1)[:,None]
    corners=[i for f in faces for i in f]
    if split:
        pos=[pos[i] for i in corners];uv=[uv[i] for i in corners];n=n[corners];faces=[(0,1,2),(3,4,5)];corners=list(range(6))
    mesh=bpy.data.meshes.new('fixture')
    try:
        mesh.from_pydata(pos,[],faces);mesh.update()
        layer=mesh.uv_layers.new(name='UV2')
        for poly in mesh.polygons:poly.use_smooth=True
        mesh.normals_split_custom_set(n[corners].tolist())
        for i,v in enumerate(corners):layer.data[i].uv=uv[v]
        mesh.update();mesh.calc_tangents(uvmap=layer.name)
        actual=np.asarray([tuple(x.vector) for x in mesh.corner_normals])
        expected=n[corners]
        return float(np.max(np.abs(actual-expected))),float(np.max(np.degrees(np.arccos(np.clip(np.sum(actual*expected,axis=1),-1,1))))), bool(np.allclose(actual,expected,atol=2e-4))
    finally:bpy.data.meshes.remove(mesh)
for split in [False,True]:
    results=[run(split) for _ in range(100)]
    print('AGL_FIXTURE '+json.dumps({'split':split,'cases':len(results),'fail':sum(not x[2] for x in results),'max_component':max(x[0] for x in results),'max_angle_deg':max(x[1] for x in results)}))
