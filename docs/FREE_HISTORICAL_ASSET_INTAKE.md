# Free Historical 3D Asset Intake — Candidate Register

This register is a sourcing queue, not an approval list. A model becomes `verified` only after the actual downloadable file is imported into Blender, inspected, checked for rig/material integrity, tested in the production scene, and reviewed for period accuracy. A listing's commercial-use permission does not establish historical accuracy.

## Current candidates

| Need | Candidate | Format / animation | Licence / cost | Decision |
|---|---|---|---|---|
| Cavalry horse | [Vinish.Dev rigged horses](https://vinish.dev/free-3d-models/horses) | GLB; 6 clips (idle, walk, trot, gallop, graze, rear); 75,905–129,536 triangles | CC BY 4.0; free; credit required | Import one armoured warhorse and one plain riding horse for technical evaluation. Period tack and Ottoman/Akkoyunlu suitability are **not verified**. |
| Cavalry horse | [Sleipner Medieval Village horse](https://3d.sleipner.ai/library/horse) | GLB/Blend and other formats; 6 clips; named rider/saddle/wagon sockets; 38,898 triangles standard / 5,700 low | Free Library Licence; free download with account; commercial use; no credit required | Strong technical candidate for rig/socket testing. Medieval appearance is not proof of Ottoman/Akkoyunlu tack; inspect and adapt only after historical review. |\n| Cavalry horse | [Warhorse Lite](https://literock-studios.itch.io/warhorse-lite) | GLB/FBX; rigged; idle, walk, canter, rear; rider socket; 9,938 triangles; 2K PBR | Free commercial use; credit appreciated | Secondary candidate. Inspect visual fidelity and tack; low polygon count alone is not acceptance. |
| Bronze cannon | [Vinish.Dev bronze field cannon](https://vinish.dev/free-3d-models/cannons) | GLB/glTF; static; 9,892 triangles for the bronze field cannon | CC BY 4.0; free; credit required | Technical candidate only. Verify barrel, carriage, dimensions and period fit before assigning it to 1473. |
| Medieval cannon | [Old canon — OpenGameArt listing](https://getassetpack.com/asset/oga-old-canon) | Blender/FBX/OBJ; 3,680 triangles | CC0; free | Low-detail backup/reference candidate, not approved for final close shots. |

| Medieval environment props | [Sleipner Medieval Village pack](https://3d.sleipner.ai/library/packs/medieval-village) | GLB/Blend; horse, wagon, carts, armour and village props; standard/low detail | Free Library Licence; commercial use; no credit required | Useful for generic medieval set dressing only; not proof of Anatolian 15th-century architecture. |\n\n## Rejected for this production target

- Generic modern soldier packs: their camouflage and fictional contemporary uniforms do not represent 15th-century Ottoman or Akkoyunlu forces.
- Paid medieval pikeman pack: excluded because this project is constrained to free assets.
- Colonial/ship cannons: excluded from Otlukbeli unless historical review confirms a suitable match; a generic cannon is not automatically a 1473 Ottoman bronze cannon.

## Import and approval gate

For every candidate, record:
1. Original download URL, creator, exact licence and required credit line.
2. File hash, file size, format, Blender import result and embedded texture status.
3. Mesh triangle count, scale, orientation, material count and texture resolution.
4. Armature and animation names; test each required clip in Blender.
5. Rider attachment, saddle/stirrup alignment and contact test for horses.
6. Period-specific review of silhouette, tack, armour, weapons and construction.
7. A production-scene test render and QA report.

Until all gates pass, manifest status remains `candidate` or `missing`; never mark these files `verified` based only on a product page. Do not silently substitute generic assets for named historical units.


## Automated evidence audit

Run the read-only audit from the repository root:

```bash
python -m motor.sahne3d.asset_audit --library assets/3d_library --json /tmp/asset-audit.json
```

The report cross-checks registered paths against the actual library, computes SHA-256 for files, checks source URL/licence/attribution evidence, reports unregistered model files, and flags character/horse rig-animation evidence gaps and stylized models. A successful hash only proves file identity, not permission, historical suitability or visual quality. The audit never marks a model `verified`; every candidate still needs human licence, Blender import, animation, materials and period-accuracy review.
