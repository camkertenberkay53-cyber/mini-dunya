# 15–20 Minute History Episodes + Shorts Production Specification

## Product target

Mini Dünya's primary editorial product is a **15–20 minute (900–1,200 second) historical documentary**. Shorts are a separate first-class editorial product. Each format can cover its own topic and has its own editorial package and production run.

This is a target specification, not a claim that the current Otlukbeli prototype can already render at this duration. The checked-in Otlukbeli package remains a 10-second technical prototype and stays blocked until its historical assets, scene actions, narration and final render are genuinely ready.

## Independent deliverable formats

| Deliverable | Editorial target | Picture format | Production rule |
| --- | --- | --- | --- |
| Main documentary | 15–20 min | 1920×1080, 16:9, 24 fps | Standalone documentary with its own research, script, chapters, narration, maps and sound design |
| Independent Short | 40–60 sec target | 1080×1920, 9:16, 24/30 fps | Standalone micro-story with its own topic, research, script, hook, shot list and narration |
| Shared assets | Both formats | Approved asset library | Models, environments, rigs, textures and tools may be reused; scripts, topics, shot plans, narration and render jobs remain independent |

Shorts are not cuts, crops, trailers or derivatives of long-form documentaries. A Short may cover a completely different historical event or question. It must make sense to a viewer who has never watched a long-form episode.

## Long-form editorial structure

A 15–20 minute episode should normally contain 6–8 chapters. The durations below are planning ranges, not rigid quotas:

1. **Cold open (0:00–0:40):** a dramatic question or consequence; avoid a long logo intro.
2. **Historical setting (1:00–2:00):** geography, date, political situation and the forces involved.
3. **Causes and stakes (2:00–3:00):** why the event happened and what each side wanted.
4. **Forces and preparation (2:00–3:00):** commanders, army composition, logistics, terrain and technology.
5. **Main events (4:00–6:00):** the central sequence, broken into clear tactical/chronological beats.
6. **Turning point and outcome (2:00–3:00):** explain what changed and why.
7. **Consequences and historical assessment (2:00–3:00):** immediate and longer-term effects; distinguish evidence from uncertainty.
8. **Close (0:30–1:00):** concise conclusion and a natural next-episode bridge.

The script must be written to a measured narration duration, not padded to hit a runtime. At a planning pace of roughly 125–145 Turkish words per minute, a 15–20 minute narration-only draft is approximately 1,875–2,900 words; pauses, dialogue, maps and action sequences affect the final count. The final timeline must be assembled from timed narration and shot cues, with no unexplained gaps or repeated filler.

## Shot and scene design

- Build a chapter timeline first, then break it into purposeful shots. Do not create one giant 20-minute Blender scene.
- Prefer modular shots around 5–20 seconds, with longer establishing or geography shots only when the composition earns the duration.
- Each shot must have a defined narrative purpose, camera plan, required assets, action, start/end time and fallback policy.
- Reuse a scene set only when geography, lighting, faction placement and continuity remain valid. A new camera angle is not automatically a new scene.
- Use maps, timelines, diagrams and editorial overlays for information that a 3D battle scene cannot communicate clearly. Do not label a still map or title card as a 3D render.
- Historical asset identity is a hard gate: generic medieval models cannot be relabelled as Ottoman, Akkoyunlu or another historical faction without visual/reference review.
- Final-profile renders must not silently substitute low-poly proxies, stylized assets, missing characters or unsupported actions.

## Independent Shorts editorial plan

Shorts are commissioned as separate editorial works, not extracted from long-form episodes. Maintain a separate topic queue so a Short can be produced, published and evaluated without a corresponding documentary.

Each Short needs:
- Its own historical question/event and source/research notes.
- A 1–2 second opening hook that accurately represents the story.
- One clear idea and a complete micro-narrative with a beginning, explanation and payoff.
- Its own timed script, shot list, narration/audio mix and vertical render.
- Vertical-safe subject framing and readable captions.
- A natural close; it may point to a related documentary when one exists, but must not depend on it for context.

The Shorts pipeline shares approved assets and production infrastructure with long-form, but does not require source master shot IDs, master in/out points or a parent documentary. The absence of a related long-form episode must never block a Short.

## Data model and render pipeline requirements

The episode package remains the single source of truth for historical facts, faction identities, asset provenance, scene descriptions and timed narration. The production system should add explicit deliverable/edit manifests rather than duplicating episode facts in separate hand-maintained files.

Recommended implementation sequence:

1. Add a long-form master profile with a 900–1,200 second duration target and 16:9 output.
2. Add chapter markers and validate that they are ordered, non-overlapping and within the master timeline.
3. Add a separate Shorts package/schema with its own topic, research notes, script, shot list, narration cues, hook, caption track and 9:16 render profile.
4. Validate each Short's duration, vertical dimensions, declared assets and self-contained editorial structure; do not require a parent documentary or source shot IDs.
5. Render long-form and Shorts independently while reusing shared approved scene assets and cached renders where appropriate.
6. Run technical QC on every output (duration, dimensions, frame rate, audio presence/clipping, subtitle timing, black/frozen frames) and human visual review before publication.

A Shorts manifest must never mark a clip publishable solely because the source master exists. Each derivative needs its own render, QC and review status.

## Quality and release gates

A long-form episode is release-ready only when:
- Its 15–20 minute target is met by meaningful content, not filler.
- Every historical claim has a research/source note and disputed details are labelled carefully.
- Every required period-specific asset is present, licensed/traceable and visually approved.
- All planned shots have rendered successfully with the final profile.
- Narration, music, ambience, effects and subtitles are mixed and checked.
- The final 16:9 MP4 passes technical QC and is watched end-to-end.

A Short is release-ready only when:
- It is a complete, accurate standalone story with its own topic and research notes; no long-form master is required.
- It has a purpose-built vertical composition and readable captions.
- Its audio and timing pass QC.
- It has been watched end-to-end independently of the master.

## Current implementation boundary

The repository currently has a topic-driven Blender scene planner, a final-profile preflight, narration timing/SRT support and a master assembly path. The current renderer is not yet a complete long-form-plus-Shorts publishing system: chapter orchestration, a separate Shorts package/schema, portrait camera variants, independent Shorts rendering and per-output QC still need implementation and tests.

Do not claim the target is operational until those features are implemented and a real 15–20 minute master plus at least one independently reviewed Short have been rendered from the same episode package.
