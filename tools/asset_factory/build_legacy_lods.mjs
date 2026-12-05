// Produce index-only LODs on the exact imported rows. The Godot build step
// hashes the external meshoptimizer module before invoking this process.
import fs from "node:fs";
import { nativeRepair } from "./repair_native_lod_edges.mjs";
import { pathToFileURL } from "node:url";
const [modulePath, inputPath, policyPath, family, outputPath] = process.argv.slice(2);
const { MeshoptSimplifier } = await import(pathToFileURL(modulePath));
await MeshoptSimplifier.ready;
const input = JSON.parse(fs.readFileSync(inputPath));
const targets = JSON.parse(fs.readFileSync(policyPath))[family].surfaces;
const output = {};
function valid(indices, positions, attrs) {
    if (indices.length < 3 || indices.length % 3) return false;
    for (let i = 0; i < indices.length; i += 3) {
        const [a,b,c] = indices.subarray(i,i+3);
        const du = (j,k) => Math.fround(attrs[6*j+3+k]-attrs[6*a+3+k]);
        const area = Math.fround(Math.fround(du(b,0)*du(c,1))-Math.fround(du(b,1)*du(c,0)));
        if (Math.abs(area) <= 1e-12) return false;
        const u = [0,1,2].map(k => positions[3*b+k]-positions[3*a+k]);
        const v = [0,1,2].map(k => positions[3*c+k]-positions[3*a+k]);
        if (Math.hypot(u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0]) <= 1e-12) return false;
    }
    return true;
}
function choose(candidates, goals, baseSize, tolerance) {
    const search = (level, previous) => {
        if (level === goals.length) return [];
        const goal = goals[level][1]*3;
        const sizes = [...candidates.keys()].filter(n => n <= previous*0.92 &&
            n <= goal*tolerance && n >= goal/tolerance).sort((a,b) => Math.abs(a-goal)-Math.abs(b-goal) || a-b);
        for (const size of sizes) {
            const tail = search(level+1,size);
            if (tail) return [size,...tail];
        }
        return null;
    };
    return search(0,baseSize);
}
for (const [name,goals] of Object.entries(targets)) {
    const surface = input[name];
    if (!surface) throw Error('Missing surface '+name);
    const base = Uint32Array.from(surface.indices);
    const pos = Float32Array.from(surface.positions), attrs = Float32Array.from(surface.attributes);
    const candidates = new Map();
    for (const l of surface.levels) {
        const idx = Uint32Array.from(l.indices);
        if (valid(idx,pos,attrs)) candidates.set(idx.length,idx);
    }
    let selected = choose(candidates,goals,base.length,1);
    for (let trial=0; !selected && trial<24; trial++) {
        const offset=3*(Math.floor(base.length/3*0.61803399*trial)%(base.length/3));
        const order=new Uint32Array(base.length);
        order.set(base.subarray(offset));order.set(base.subarray(0,offset),base.length-offset);
        for (const weight of [1,8,0.1,32,0]) {
            for (const [,target] of goals) for (const scale of [1,0.85,1.15]) {
                const [idx] = MeshoptSimplifier.simplifyWithAttributes(order,pos,3,attrs,6,
                    [1,1,1,weight,weight,1],null,3*Math.max(1,Math.round(target*scale)),1.0,['Permissive']);
                if (!candidates.has(idx.length) && valid(idx,pos,attrs)) candidates.set(idx.length,idx);
            }
        }
        selected=choose(candidates,goals,base.length,trial<2?1:1.3);
    }
    // Seam constraints can stop a collapse early. Use the closest remaining
    // real reduction, retaining the source switch distances and reporting its cost.
    selected ??= choose(candidates,goals,base.length,3);
    if (!selected) throw Error('No UV-valid progressive ladder on '+name);
    const fallback=selected.map((size,i)=>({distance:goals[i][0],target_triangles:goals[i][1],
        indices:Array.from(candidates.get(size))}));
    output[name] = fallback;
    // Keep the native switch for an incomplete ladder when its valid levels
    // can be extended by progressively coarser generated levels. Replacing
    // the first level changes which mesh is drawn even before that switch.
    if (surface.levels.length > 0 && surface.levels.length < goals.length) {
        let previousCount = base.length;
        let previousDistance = 0;
        const extended = [];
        for (const [i, target] of fallback.entries()) {
            const native = surface.levels[i];
            const indices = native ? native.indices : target.indices;
            const distance = native ? native.distance : Math.max(target.distance, previousDistance * 1.5);
            if (indices.length > previousCount * 0.92 || distance <= previousDistance ||
                (native && !valid(Uint32Array.from(indices), pos, attrs))) break;
            extended.push({...target, indices, distance});
            previousCount = indices.length;
            previousDistance = distance;
        }
        if (extended.length === goals.length) output[name] = extended;
    }
    if (surface.levels.length === goals.length) {
        const repair = nativeRepair(surface, t => valid(Uint32Array.from(t), pos, attrs));
        const levels = surface.levels.map((native, i) => {
            const indices = repair(native.indices);
            return indices ? {...fallback[i], distance: native.distance, indices} : fallback[i];
        });
        const progressive = levels.every((level, i) => {
            const previous = i ? levels[i-1].indices.length : base.length;
            return level.indices.length <= previous * 0.92 &&
                (i === 0 || level.distance > levels[i-1].distance) &&
                valid(Uint32Array.from(level.indices), pos, attrs);
        });
        if (progressive) output[name] = levels;
    }
}
fs.writeFileSync(outputPath,JSON.stringify(output),{flag:'wx'});
