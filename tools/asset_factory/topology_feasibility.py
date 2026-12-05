"""Read-only topology feasibility for the current index-only policy."""
from collections import Counter, defaultdict
from math import isfinite

def metrics(positions, faces):
    faces=[tuple(t) for t in faces]
    if not faces or any(len(p)!=3 or not all(map(isfinite,p)) for p in positions):
        raise ValueError("missing/invalid geometry")
    edges=Counter()
    oriented=Counter()
    neighbors=defaultdict(set)
    keys=set()
    duplicate_faces=0
    for tri in faces:
        if len(tri)!=3 or len(set(tri))!=3 or any(type(i)!=int or not 0<=i<len(positions) for i in tri):
            raise ValueError("invalid triangle indices")
        key=tuple(sorted(tri))
        duplicate_faces+=key in keys
        keys.add(key)
        for a,b in zip(tri,tri[1:]+tri[:1]):
            edges[tuple(sorted((a,b)))]+=1
            oriented[a,b]+=1
            neighbors[a].add(b);neighbors[b].add(a)
    used=set(neighbors)
    boundary={edge for edge,n in edges.items() if n==1}
    boundary_rows={i for edge in boundary for i in edge}
    groups=defaultdict(list)
    # Match UV Guard's duplicate-position policy, including unused rows.
    for i,pos in enumerate(positions):
        groups[tuple(pos)].append(i)
    duplicates={i for group in groups.values() if len(group)>1 for i in group}&used
    protected=boundary_rows|duplicates
    components=0
    remaining=set(used)
    while remaining:
        components+=1
        todo=[remaining.pop()]
        while todo:
            for v in neighbors[todo.pop()]:
                if v in remaining:
                    remaining.remove(v);todo.append(v)
    chi=len(used)-len(edges)+len(faces)
    nonmanifold=sum(n>2 for n in edges.values())
    winding=sum(n>1 for n in oriented.values())
    valid=not(nonmanifold or winding or duplicate_faces)
    # 3F=2E-B and chi=V-E+F give F=2V-B-2chi.
    # A necessary lower bound under invariant boundary, Euler, protected rows.
    floor=max(1,2*len(protected)-len(boundary)-2*chi) if valid else None
    return {"triangles":len(faces),"referenced_rows":len(used),"position_groups":len({tuple(positions[i]) for i in used}),
            "boundary_edges":len(boundary),"boundary_rows":len(boundary_rows),
            "duplicate_position_rows":len(duplicates),"protected_rows":len(protected),
            "free_rows":len(used-protected),"components":components,"euler":chi,
            "nonmanifold_edges":nonmanifold,"winding_conflicts":winding,"duplicate_faces":duplicate_faces,
            "interior_only_triangle_floor":floor}

def assess_target(row, target):
    if type(target)!=int or not 0<target<row["triangles"]:
        raise ValueError("invalid target")
    if row["interior_only_triangle_floor"] is None:
        return "INVALID_TOPOLOGY"
    if target<row["interior_only_triangle_floor"]:
        return "BELOW_PROTECTED_FLOOR"
    if (row["triangles"]-target)%2:
        return "INTERIOR_PARITY"
    return "NOT_RULED_OUT"
