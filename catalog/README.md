# Apex Assets production catalog

Consumers read [index.json](index.json) on the production-catalog branch, download the versioned GitHub Release asset and verify its SHA-256 before use. Each authorization describes the distributor's permission for the specified bytes. Downstream licensing terms require a separate grant.

## Operator publication flow

1. Record the owner's distribution decision with the precise file digest, distributor and scope. Review the native engine receipt for that digest. Add a unique ID/version entry in a candidate commit based on the catalog branch.
2. Verify the local artifact with `python3 tools/asset_factory/check_publication.py ID VERSION /path/to/file.glb`. The command reads trusted catalog metadata and reruns the Factory profile. GitHub repository permissions control who can publish.
3. Push a new version tag pointing to the verified commit. Create a draft GitHub Release with that tag and upload the exact GLB. Download the draft asset to a fresh directory and run the same verification. Publish the release only after this check passes.
4. Download the public URL and repeat verification. Fast-forward production-catalog to the tagged commit only after the public bytes match. When retrying, inspect the existing tag/release and digest first. Use a new version for changed bytes. To withdraw an entry, remove it from the active index and withdraw the release asset.
