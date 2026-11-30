"""Connected closed meshes with explicit, rectilinear UV charts."""
from dataclasses import dataclass, field
import math

import bpy
from mathutils import Vector


@dataclass
class Chart:
    width: float
    height: float
    corners: dict = field(default_factory=dict)
    artwork: dict = field(default_factory=dict)


class Part:
    def __init__(self, name, origin=(0, 0, 0), axle=False, art_band=None):
        self.name = name
        self.origin = Vector(origin)
        self.axle = axle
        self.art_band = (0., .72) if name == "BodyShell" and art_band is None else art_band
        self.vertices = []
        self.faces = []
        self.materials = []
        self.flat = []
        self.charts = []

    def face(self, indices, uv, chart, material, flat=False):
        chart.corners[len(self.faces)] = uv
        self.faces.append(tuple(indices))
        self.materials.append(material)
        self.flat.append(flat)

    def loft(self, rings, material, *, loop=False, cap=True, uv_rows=None, cap_density=1.):
        """Rings have matching topology. Adjacent bands share actual mesh edges."""
        stride = len(rings[0])
        start = len(self.vertices)
        self.vertices.extend(point for ring in rings for point in ring)
        row_count = len(rings) if loop else len(rings) - 1
        distances = [0.]
        for row in range(row_count):
            following = rings[(row + 1) % len(rings)]
            distance = sum(math.dist(p, q) for p, q in zip(rings[row], following)) / stride
            distances.append(distances[-1] + distance)
        circumference = max(
            sum(math.dist(ring[i - 1], ring[i]) for i in range(stride)) for ring in rings
        )
        chart = Chart(distances[-1], circumference)
        self.charts.append(chart)
        bands = [0.]
        for i in range(stride):
            size = sum(math.dist(ring[i], ring[(i+1) % stride]) for ring in rings)
            bands.append(bands[-1] + size)
        # Preserve texel altitude on narrow bevels while shifting density toward arc length.
        v_positions = [.55*i/stride + .45*length/bands[-1] for i,length in enumerate(bands)]
        for row in range(row_count):
            next_row = (row + 1) % len(rings)
            a, b = start + row * stride, start + next_row * stride
            u0, u1 = (distances[i] / distances[-1] for i in (row, row + 1))
            for col in range(stride):
                nxt = (col + 1) % stride
                v0, v1 = v_positions[col:col+2]
                slot = material(row, col) if callable(material) else material
                self.face((a + col, a + nxt, b + nxt, b + col),
                          ((u0, v0), (u0, v1), (u1, v1), (u1, v0)), chart, slot)
                if uv_rows is not None:
                    a0, a1 = uv_rows[row:row+2]
                    b0, b1 = col/stride, (col+1)/stride
                    chart.artwork[len(self.faces)-1] = ((a0,b0),(a0,b1),(a1,b1),(a1,b0))
        if not cap:
            return
        for row in (0, len(rings) - 1):
            ring = rings[row]
            center = sum(map(Vector, ring), Vector()) / stride
            center_idx = len(self.vertices)
            self.vertices.append(tuple(center))
            axis = max((Vector(v) - center for v in ring), key=lambda v: v.length).normalized()
            normal = sum(((Vector(ring[i - 1]) - center).cross(Vector(ring[i]) - center)
                          for i in range(stride)), Vector()).normalized()
            across = normal.cross(axis)
            projected = [((Vector(v) - center).dot(axis), (Vector(v) - center).dot(across)) for v in ring]
            lo_x, hi_x = min(p[0] for p in projected), max(p[0] for p in projected)
            lo_y, hi_y = min(p[1] for p in projected), max(p[1] for p in projected)
            width, height = hi_x - lo_x, hi_y - lo_y
            chart = Chart(width * cap_density, height * cap_density)
            self.charts.append(chart)

            def uv(p):
                return ((p[0] - lo_x) / width, (p[1] - lo_y) / height)

            for col in range(stride):
                nxt = (col + 1) % stride
                entries = [(center_idx, uv((0., 0.))), (start + row * stride + col, uv(projected[col])),
                           (start + row * stride + nxt, uv(projected[nxt]))]
                if row == 0:
                    entries.reverse()
                indices, uvs = zip(*entries)
                slot = material(0 if row == 0 else row - 1, col) if callable(material) else material
                self.face(indices, uvs, chart, slot, True)

    def box(self, center, size, material, bevel=.015, tilt=0.):
        x, y, z = center
        w, l, h = (d / 2 for d in size)
        r = min(bevel, w * .45, h * .45)
        cross = [(-w+r,-h),(w-r,-h),(w,-h+r),(w,h-r),
                 (w-r,h),(-w+r,h),(-w,h-r),(-w,-h+r)]
        first = len(self.faces)
        self.loft([[(x+a, y+b, z+c+b*tilt) for a,c in cross] for b in (-l,l)], material)
        self.flat[first:] = [True] * (len(self.faces) - first)

    def cylinder(self, center, profile, sides, material, *, loop=False):
        x, y, z = center
        angles = [i * math.tau / sides for i in range(sides)]
        self.loft([[(x+axial, y+r*math.cos(t), z+r*math.sin(t)) for t in angles]
                   for axial, r in profile], material, loop=loop, cap=not loop)

    def build(self, materials, atlas):
        verts = [Vector(v) - self.origin for v in self.vertices]
        if self.axle:
            # Blender local Z becomes the historical glTF local Y axle.
            verts = [Vector((-v.z, v.y, v.x)) for v in verts]
        mesh = bpy.data.meshes.new(self.name)
        mesh.from_pydata(verts, [], self.faces)
        mesh.update()
        obj = bpy.data.objects.new(self.name, mesh)
        bpy.context.collection.objects.link(obj)
        obj.location = self.origin
        if self.axle:
            obj.rotation_euler.y = math.pi / 2
        uv0 = mesh.uv_layers.new(name="UV0")
        uv2 = mesh.uv_layers.new(name="UV2")
        slots = list(dict.fromkeys(self.materials))
        for name in slots:
            mesh.materials.append(materials[name])
        for poly, name, flat in zip(mesh.polygons, self.materials, self.flat):
            poly.material_index = slots.index(name)
            poly.use_smooth = not flat
        for index, chart in enumerate(self.charts):
            x, y, width, height = atlas[id(chart)]
            for face, coordinates in chart.corners.items():
                art = chart.artwork.get(face, coordinates)
                for corner, (u, v), (art_u, art_v) in zip(mesh.polygons[face].loop_indices, coordinates, art):
                    uv2.data[corner].uv = ((x + width*u)/2048, (y + height*v)/2048)
                    if self.art_band is not None:
                        base, span = self.art_band
                        if index == 0:
                            uv0.data[corner].uv = (base + span*(.004 + .992*art_u), .10 + .90*art_v)
                        else:
                            uv0.data[corner].uv = (base + span*((index - 1)*.5 + .47*u), .004 + .085*v)
                    else:
                        uv0.data[corner].uv = (.74 + .255*uv2.data[corner].uv.x, uv2.data[corner].uv.y)
        mesh.uv_layers.active = uv0
        uv0.active_render = True
        # Recalculate the watertight modules independently, including mirrored parts.
        import bmesh
        bm = bmesh.new()
        bm.from_mesh(mesh)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(mesh)
        bm.free()
        mesh.update()
        return obj


def pack(parts, padding=6):
    """Deterministic shelf packing with common physical texel scale and padded charts."""
    charts = [chart for part in parts for chart in part.charts]
    charts.sort(key=lambda c: (c.height, c.width), reverse=True)

    def try_pack(scale):
        x = y = shelf = 0
        placements = {}
        for chart in charts:
            width = max(12, math.ceil(chart.width * scale))
            height = max(12, math.ceil(chart.height * scale))
            if width + 2*padding > 2048:
                return None
            if x + width + 2*padding > 2048:
                x, y, shelf = 0, y + shelf, 0
            if y + height + 2*padding > 2048:
                return None
            placements[id(chart)] = (x+padding, y+padding, width, height)
            x += width + 2*padding
            shelf = max(shelf, height + 2*padding)
        return placements

    low, high = 0, 2048
    best = try_pack(low)
    if best is None:
        raise ValueError("Atlas cannot fit even the minimum chart sizes")
    while high - low > 1:
        mid = (high + low) // 2
        candidate = try_pack(mid)
        if candidate is None:
            high = mid
        else:
            best, low = candidate, mid
    return best
