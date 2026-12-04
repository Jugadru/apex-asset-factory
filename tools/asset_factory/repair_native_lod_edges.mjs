// Repair a native index table in place on its original vertex and chart rows.
// A split must use the same position on every incident face, including seams.
function subtract(a, b) { return a.map((x, i) => x - b[i]); }
function mix(a, b, t) { return a.map((x, i) => x + t * (b[i] - x)); }
function dot(a, b) { return a.reduce((sum, x, i) => sum + x * b[i], 0); }
function distance(a, b) { return Math.hypot(...subtract(a, b)); }
function normal(a, b, c) {
    const u = subtract(b, a), v = subtract(c, a);
    return [u[1]*v[2]-u[2]*v[1], u[2]*v[0]-u[0]*v[2], u[0]*v[1]-u[1]*v[0]];
}

export function nativeRepair(surface, valid) {
    const pos = [], attr = [], aliases = new Map(), positionId = [];
    for (let i = 0; i < surface.positions.length / 3; i++) {
        const p = surface.positions.slice(3*i, 3*i+3);
        pos.push(p);
        attr.push(surface.attributes.slice(6*i, 6*i+6));
        const key = p.join(',');
        if (!aliases.has(key)) aliases.set(key, []);
        aliases.get(key).push(i);
        positionId.push(aliases.get(key)[0]);
    }
    const rows = Array.from(aliases.values());
    const atPosition = (i) => aliases.get(pos[i].join(','));
    const unitNormal = (t) => {
        const n = normal(...t.map(i => pos[i]));
        const length = Math.hypot(...n);
        return length ? n.map(x => x/length) : [0, 0, 0];
    };

    function seam(tri, face, offer) {
        for (const a of atPosition(tri[0])) {
            for (const b of atPosition(tri[1])) {
                for (const c of atPosition(tri[2])) {
                    const t = [a, b, c];
                    if (valid(t)) {
                        const cost = t.reduce((sum, v, j) => sum + distance(attr[v], attr[tri[j]]) ** 2, 0);
                        offer(cost, [[face, t]]);
                    }
                }
            }
        }
    }

    function splitSide(side, vertices, fraction) {
        const {a, b, c, face} = side;
        const expected = mix(attr[a], attr[b], fraction);
        const originalNormal = unitNormal([a, b, c]);
        let best;
        for (const v of vertices) {
            const left = [a, v, c], right = [v, b, c];
            if (!valid(left) || !valid(right)) continue;
            const cosine = Math.min(dot(originalNormal, unitNormal(left)), dot(originalNormal, unitNormal(right)));
            if (cosine < 0.7) continue;
            const cost = distance(attr[v], expected) + 1 - cosine;
            if (!best || cost < best.cost) best = {cost, edits: [[face, left], [null, right]]};
        }
        return best;
    }

    function split(a, b, faces, offer) {
        const edge = subtract(pos[b], pos[a]), length2 = dot(edge, edge);
        if (!length2) return;
        const sides = [];
        for (const [face, tri] of faces.entries()) {
            for (let j = 0; j < 3; j++) {
                const from = tri[j], to = tri[(j+1)%3];
                const forward = positionId[from] === positionId[a] && positionId[to] === positionId[b];
                const reverse = positionId[from] === positionId[b] && positionId[to] === positionId[a];
                if (forward || reverse) sides.push({a: from, b: to, c: tri[(j+2)%3], face, forward});
            }
        }
        if (sides.length > 2) return;
        for (const vertices of rows) {
            const v = vertices[0];
            const fraction = dot(subtract(pos[v], pos[a]), edge) / length2;
            if (fraction <= 0.08 || fraction >= 0.92) continue;
            const deviation = distance(pos[v], mix(pos[a], pos[b], fraction)) / Math.sqrt(length2);
            if (deviation > 0.2 || sides.some(side => positionId[side.c] === v)) continue;
            const patches = sides.map(side => splitSide(side, vertices, side.forward ? fraction : 1-fraction));
            if (patches.every(Boolean)) {
                offer(deviation + patches.reduce((sum, p) => sum + p.cost, 0), patches.flatMap(p => p.edits));
            }
        }
    }

    return function repair(indices) {
        const faces = [];
        for (let j = 0; j < indices.length; j += 3) faces.push(indices.slice(j, j+3));
        for (const [face, tri] of faces.entries()) {
            if (valid(tri)) continue;
            let best;
            const offer = (cost, edits) => {
                if (!best || cost < best.cost) best = {cost, edits};
            };
            seam(tri, face, offer);
            for (let j = 0; j < 3; j++) split(tri[j], tri[(j+1)%3], faces, offer);
            if (!best) return null;
            for (const [index, patch] of best.edits) {
                if (index === null) faces.push(patch);
                else faces[index] = patch;
            }
        }
        return faces.flat();
    };
}
