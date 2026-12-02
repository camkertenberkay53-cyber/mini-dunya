# Topic-Agnostic Cinematic History Engine

## Product objective

Build one reusable, low-cost production engine for cinematic history videos. A video topic is data, not a code branch. The same renderer must support ancient, medieval, early-modern, modern and contemporary history without rewriting the scene logic for each episode.

Examples: Otlukbeli (1473), World War II, Roman campaigns, Mongol invasions, Crusades, the Turkish War of Independence, naval battles, biographies and historical events.

## Non-negotiable principles

1. **Topic-agnostic core:** camera, lighting, staging, animation, particles, sound mixing, titles, rendering and validation are shared.
2. **Data-driven episodes:** date, factions, uniforms, weapons, vehicles, locations, palette, narration, shot plan and sound cues live in an episode package.
3. **Asset truthfulness:** use only assets that exist and have been inspected. Never silently substitute a Roman soldier for a WWII infantryman, or a horse for a tank.
4. **Graceful degradation:** if a required asset is missing, choose a declared fallback (silhouette, distant formation, map/diagram, archival-style still) or mark the shot unsupported. Never invent a rig or asset path.
5. **Zero recurring API cost:** Godot, FFmpeg, project assets and free/open assets are the baseline. Paid generative video APIs are not dependencies.
6. **Production safety:** prototype and render in an isolated workflow; do not destabilize the existing 2D/production pipeline.

## Proposed architecture

- `episode.json`: episode metadata and creative brief.
- `cast.json`: factions, unit types, uniforms, equipment, vehicles and asset references.
- `environment.json`: terrain, architecture, weather, time of day and atmosphere.
- `sequence.json`: ordered shots, camera language, blocking, transitions, title cards and durations.
- `sound.json`: ambience, music cues, impacts, weapons, vehicles and mix levels.
- Shared Godot scene system: episode loader, asset resolver, environment builder, formation/staging controller, shot sequencer, camera rig, effects controller, title renderer and export controller.
- FFmpeg post pipeline: audio mix, encode, loudness/stream checks, thumbnails and contact sheet.
- CI validation: schema validation, asset existence checks, Godot import/render, video metadata checks, audio stream checks and artifact packaging.

The initial implementation may keep these files together in one episode folder, but the boundaries should remain explicit.

## Episode package contract

Every episode should declare:

- `id`, `title`, `period`, `date_or_range`, `region`, `language`, `aspect_ratio`, `target_duration`.
- `visual_style`: cinematic realism target, color grade, contrast, grain and camera language.
- `factions[]`: historically grounded names, visual identifiers, formation, unit references and side-specific palette.
- `assets[]`: exact project-relative paths, asset type, scale, rig/animation capabilities, provenance/licence and validation status.
- `environment`: biome/terrain, structures, weather, lighting and atmosphere.
- `shots[]`: duration, shot type, camera position/target, subject blocking, action, transition and required assets.
- `audio_cues[]`: cue type, exact file path, start, duration and mix level.
- `titles[]`: exact text, timing and safe-area placement.
- `fallbacks[]`: explicitly approved substitutions for unavailable assets.

## Shot grammar

Use a reusable visual grammar, not a fixed Otlukbeli storyboard:

1. **Establishing:** geography, scale, era and opposing forces.
2. **Context:** identify sides, stakes, equipment and tactical situation.
3. **Build-up:** movement, preparation, weather, machinery or formation.
4. **Action:** the episode-specific event (infantry clash, tank advance, naval broadside, siege, aerial engagement, political turning point, etc.).
5. **Consequence:** aftermath, decisive change or human-scale moment.
6. **Resolution:** title/date/source note and next-story hook.

Not every episode needs all six beats, and a 10-second teaser may compress them. The sequence is a template, not a mandatory identical edit.

## Era-specific visual adapters

The core renderer should consume abstract actor/prop capabilities. Era adapters map them to real assets and movement:

- Ancient/medieval: infantry, cavalry, archers, siege engines, banners, fortifications.
- Early modern: pike/musket formations, artillery, ships, period architecture.
- World War I/II: period infantry, rifles, machine guns, artillery, trucks, tanks, aircraft, trenches and era-appropriate uniforms.
- Modern: contemporary equipment and vehicles only where licensed/available.
- Non-battle history: people, locations, maps, documents, objects and environmental storytelling.

A capability can be marked `available`, `limited`, or `missing`. The shot planner must respect that status.

## Quality gates

A video is not considered complete merely because an MP4 exists.

- Correct era, factions, uniforms, weapons and vehicles.
- Required subjects visible and correctly framed in every relevant shot.
- No placeholder assets or unsupported substitutions presented as historical fact.
- Camera movement is intentional; no clipped subjects, empty accidental framing or unreadable titles.
- Motion and effects read clearly at mobile size.
- Audio is present, synchronized and not clipping.
- Correct resolution, frame rate, duration and codec.
- Human visual review of contact sheet and full playback before merge/release.

## Implementation sequence

1. Keep the current battle scene as a test episode only; remove hard-coded Otlukbeli assumptions from the reusable core.
2. Define and validate the episode package schema.
3. Build an asset inventory/resolver that checks exact paths and capabilities.
4. Convert the shot sequencer to consume episode data.
5. Add era adapters and test at least two visually distinct episodes: one medieval battle and one World War II scene.
6. Add non-battle historical scenes after the battle grammar is stable.
7. Only promote the engine after renders pass technical and visual review.

## Acceptance test

The same engine revision must render two separate episode packages—one medieval and one World War II—without editing the shared renderer. Only episode data and validated asset selections may differ. If this cannot be done, the engine is not yet topic-agnostic.
