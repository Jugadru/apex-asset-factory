# Experimental connected UV2 charts

This is a diagnostic prototype, not a replacement for the audited triangle atlas.
It compares independent cells with deterministic pairs of adjacent triangles sharing
an original manifold index edge. It unfolds the two triangles on opposite sides
of that edge and checks exact float32 shared endpoints, positive UV areas,
exclusive cell bounds and the existing two-pixel cell margin. Original index
seams are not welded, and no source GLB is modified.

Run on a validated, UV0-repaired source GLB:

```sh
PYTHONPATH=tools python3 -m asset_factory.paired_atlas_experiment /path/to/repaired.glb \
  --source-sha256 EXACT_SHA256 --budget ORIGINAL_TRIANGLE_BUDGET --resolution 2048
```

The report compares chart count, predicted vertex rows, occupied UV fraction,
minimum altitude and subpixel triangle count. A pair saves two split vertex rows,
but this alone cannot guarantee Godot LOD preservation or improve every model.
The pair packing may still waste space or contain subpixel triangles; those
metrics must be measured on all six original cases.

No production atlas generator, native importer, validator, workflow, or acceptance
threshold is replaced by this prototype. It does not serialize an alternative
GLB and cannot claim UV2 import, tangent, baking, visual or LOD equivalence.
Native and visual checks remain NOT_RUN and promotion remains BLOCKED.
