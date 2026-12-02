# Topic-driven cinematic history production engine


> CI notu: Bölüm doğrulama ve savaş hareketi regresyonları, ilgili dosya yolları değiştiğinde `main` pull request'lerinde, `main` push'larında ve `feat/cinematic-history-prototype` push'larında çalışacak şekilde yapılandırılmıştır. Süvari kırılma sonrası hız eğrisi `suvari_hucum_mesafesi` ile test edilir. GitHub Actions çalışmasının gerçekten tamamlandığı ayrıca kontrol edilmelidir.
## Architectural decision

Use the existing **Faz-76B Blender scene director** as the visual engine. Do not build a parallel Godot cinematic renderer. Godot Compatibility is deliberately disabled for this production path because the GPU-less OpenGL renderer cannot provide the volumetric lighting, contact shadows and post-processing expected from the target look.

The existing director already owns:
- AgX / Medium High Contrast colour management;
- 85–200 mm camera language, depth of field and subject focus;
- motion blur for final renders;
- reverse/rim lighting and volumetric atmosphere;
- wind, cloth, dust, smoke and impact effects;
- crowd variation and animation time offsets;
- pre-render asset gates and post-render image/video QA;
- resumable frame checkpoints for long renders.

## New topic adapter

`motor/sahne3d/episode_director.py` is the bpy-free adapter between a topic package and the existing scene director. `motor/sahne3d/episode_render.py` is the separate visual clip/master assembly stage; it intentionally leaves publication approval false until narration/subtitles and review are complete.

Input: `motor/studyo/bolumler/<topic>/episode.json`.

Output: a deterministic render manifest containing:
- ordered timeline jobs and durations;
- scene-set/action mapping based on episode semantics, not only generic shot labels;
- stable per-shot seeds;
- the director's generated camera-cut count;
- preflight findings and missing historical assets;
- an explicit `ready_to_render` gate.

Example:

```bash
python3 -m motor.sahne3d.episode_director \
  motor/studyo/bolumler/otlukbeli-1473/episode.json \
  --profile final --output /tmp/otlukbeli-plan.json
```

The adapter never substitutes an unavailable historical asset with an invented model. A declared missing cannon, ship, uniform or vehicle blocks the shot that requires it. A map shot is not mislabeled as 3D; it remains blocked until a real map compositor is implemented. Title cards are editorial jobs, not fake 3D scenes. Verified Godot `res://` references are explicitly rejected as proof of a Blender-library asset.

## Topic routing currently implemented

| Topic cues | Scene set | Director action |
| --- | --- | --- |
| Sea, fleet, ship, landing | `deniz_savasi` | `gemi_seferi` |
| Siege, castle, wall, artillery | `kale_surlari` | `mancinik_atisi` |
| Palace, throne, ruler | `saray_salonu` | `yuruyus` |
| Cavalry, charge, mounted attack | `acik_arazi` | `kosan_suvari` |
| General army movement | `acik_arazi` | `yuruyen_ordu` |

This is an initial deterministic router, not a historical reasoning system. New set/action adapters must be added only when the corresponding scene builder, asset roles and tests exist.

## Rendering and publication gates

The adapter creates a render manifest and runs director preflight. `motor/sahne3d/episode_render.py` can render the approved 3D jobs, generate title cards, concatenate clips and mix declared ambience/SFX into a technical master. It does not claim publication readiness. The full production still needs to:
1. render each 3D job with the final Blender profile on a supported GPU runner;
2. build title/map/editorial layers and join all clips in exact timeline order;
3. run `python -m motor.sahne3d.episode_narration <episode.json>` to synthesize each `kind: narration` cue through the existing Piper/Edge TTS stack, copy measured WAVs beside the episode package and update verified audio references; timed narration cues (`text`, `at_seconds`, `duration_seconds`) are mixed at narration gain and exported as a sidecar `narration.srt`;
4. validate the final MP4 (1080x1920 or 1920x1080, target FPS, duration, H.264/AAC);
5. run final image/video QA and a human visual review.

CPU `cpu_onizleme` is for composition checks only and is never publishable. The final profile must not silently fall back to CPU, low-poly proxies, placeholder geometry or missing assets.

## Quality acceptance

A topic is publishable only when all of these are true:
- every required period-specific asset is present and passes the asset registry;
- every 3D job passes director preflight and final post-render QA;
- no map/editorial job is left unrendered;
- all clips have consistent frame size, frame rate, colour pipeline and timeline duration;
- narration/music/SFX/subtitles are mixed and checked;
- final video is watched from beginning to end and visually reviewed.

## Otlukbeli package status

The checked-in `otlukbeli-1473/episode.json` is a 10-second technical prototype, not a publishable episode. Its Ottoman/Akkoyunlu infantry references point to the Godot team catalogue and are not Blender-library assets; they must remain unverified for this render path. The package also requests `acik_arazi/top_atisi`, which is not an implemented director capability. The package is intentionally blocked until real Blender-ready, period-reviewed assets are imported and the land-artillery action is implemented and tested. Do not relabel this demo as a successful final render.

## Current known blockers

- The repository's 15th-century Ottoman/Akkoyunlu Godot team catalog is not the same as the photorealistic Blender asset library. It must not be treated as a final-ready historical character pack.
- The asset library includes stylized Quaternius horses and a separate realistic horse model; the latter is marked auto-rigged, but the complete historical cavalry + rider + tack combination still needs validation in Blender.
- Normandy 1944 package is a requirements draft. Allied/German infantry, landing craft and coastal defence assets are explicitly missing.
- No successful CI render or full-video visual review has yet been observed for the current branch.

## Cost strategy

Keep the toolchain self-hosted and open-source: Blender/bpy, FFmpeg, Python, existing repository assets and a GPU runner that the user already controls. Do not add paid generative-video APIs. Use low-cost CPU previews to catch layout problems, then reserve GPU final rendering for the approved edit.


## Kalabalık animasyon klibi seçimi

Blender sahne kurucusu artık istenen animasyon klibini önce tam/önek eşleşmesiyle arar. İstenen klip yoksa rastgele ilk klibi (örneğin yanlışlıkla ölüm veya saldırı animasyonunu) seçmek yerine sırasıyla Idle/Stand, Walk ve Run arar; son çare olarak ölüm/saldırı/darbe klipleri dışındaki ilk klibi seçer. Hiç klip yoksa sahne açık hata ile durur. Render raporundaki her kalabalık elemanı `istenen_anim`, `anim` ve `anim_yedegi_kullanildi` alanlarıyla hangi klibin gerçekten oynatıldığını gösterir. Böylece yanlış animasyon sessizce gizlenmez; önizleme raporundan tespit edilebilir.


## Süvari animasyon eşleşmesi

Açık arazi hücumunda at ve binici klipleri ayrı ayrı seçilir ve raporlanır. At tarafında Gallop/Run/Horse önceliklidir; binici tarafında Idle/Stand güvenli oturuş animasyonu aranır. At modeli yoksa veya atın hareket klibi bulunamazsa sahne sessizce boş/bozuk süvari üretmez, açık hata verir. Binici oturuş animasyonu da rapora eklenir. Her süvari kaydı gerçek at klibini, istenen klipleri, yedek kullanımı durumunu ve binici klibini taşır. Bu, model paketleri değiştikçe at-binici senkronunun denetlenmesini kolaylaştırır.


## Savaş çarpışması ve piyade geri tepmesi

Açık arazi hücumunda karşı cephedeki piyade artık yalnızca çarpışma karesinde durmuyor: taşıyıcı kök hareketine kare hassasiyetinde kısa bir geri tepme uygulanıyor. Tepki çarpışma karesinden sonra 14 karelik pencerede 0 → 0,7 m → 0 şeklinde yumuşak eğriyle gerçekleşiyor. Böylece tüm hat aynı karede teleport etmeden darbe almış gibi geriye esniyor ve başlangıç/bitiriş konumları sürekliliğini koruyor. Kalabalık raporuna tepki karesi ve geri adım mesafesi ekleniyor. Bu, kök hareketi seviyesinde bir bloklama/animasyon desteğidir; henüz kılıç teması, düşme veya bireysel isabet animasyonu üretildiği anlamına gelmez.

Savaş geri tepme eğrisi için saf Python regresyon testleri `motor/testler/test_battle_motion.py` dosyasındadır.


## Eylem uyumlu animasyon seçimi ve binici pozu

Animasyon yedeği artık istenen eylemin türünü dikkate alır: Walk/Run/Gallop/Charge taleplerinde önce hareket klipleri aranır; Idle/Stand, hareket klibi bulunamadığında yedek olur. Attack/Hit/Defend taleplerinde saldırı-savunma klipleri öncelik alır. Böylece hareket eden taşıyıcının üzerinde Idle bacak döngüsü seçilmesi veya saldırı yerine alakasız ölüm/tekme klibi oynatılması engellenir. Katı seçim modu, tam eşleşme yoksa yedek üretmeden `None` döndürür.

Süvari kurulumunda artık boş `BINICI` eşlemesine bağlı kalınmaz. Rig'li ve sivil olmayan karakterler aday olur; mevcut `binici_aksiyonu()` kemik geometrisinden iki bacak zincirini doğrular ve kalça/uyluk/baldır için oturuş pozu üretir. Bu poz Idle taban animasyonunun üzerine NLA katmanı olarak uygulanır. Üretilemeyen poz, sessizce yanlış duruşa dönmek yerine açık hata verir. Rapor, kullanılan oturuş aksiyonunun adını kaydeder.

Saf Python testleri eylem türüne göre fallback önceliklerini ve katı seçim davranışını kapsar. Blender içindeki rig/NLA sonucu gerçek sahne render'ında ayrıca doğrulanmalıdır.


## Çarpışma sonrası bireysel darbe klibi

Açık arazi piyade hattında artık yalnızca taşıyıcı kök geri tepmesi yok. Karakterin içe aktarılmış animasyon havuzunda tam olarak Hit / Damage / Stagger / React ailesinden bir klip varsa, NLA sırası Walk → kısa darbe tepkisi → Idle şeklinde kurulur. Tepki klibi bulunmuyorsa sistem yanlış bir saldırı/ölüm animasyonu uydurmaz; kök geri tepmesi korunur ve ardından güvenli bekleme klibine geçer. Tepki süresi kare cinsinden sınırlandırılır ve raporda kullanılan klip adı bulunur. Bu davranış varlık kütüphanesinde uygun klip bulunmasına bağlıdır; klip yoksa bireysel darbe animasyonu gösterilemez.

### Çarpışma karesinde tepki senkronu

Piyade yürüyüş şeridi artık çarpışma karesinden bir kare önce (kir - 1) biter; Hit/Damage/Stagger/React şeridi doğrudan çarpışma karesinde (kir) başlar. Taşıyıcı kökün geri tepme eğrisi de aynı kir karesinde başladığından görsel tepki ile konum tepkisi arasında önceki üç karelik gecikme kaldırılmıştır. Bu zamanlama kaynak kodu AST regresyon testiyle korunur; Blender NLA değerlendirmesi ve render çıktısı ayrıca doğrulanmalıdır.


Süvari hareketi: kırılma karesinden sonra taşıyıcı 0,3 saniyelik yumuşak frenleme ile hücum hızından çıkış hızına iner; konum eğrisinin hızı iki sınırda da süreklidir. Saf Python regresyon testleri bu sürekliliği ve Blender sahnesinin yardımcıyı kullandığını doğrular.


## Validation versus render readiness

`python3 motor/studyo/bolumler/validate_episodes.py` validates package structure and explicitly reports whether each package passes the Blender final-profile preflight. A structurally valid episode can still be `NOT_RENDER_READY`; that is not a successful render. Use `python3 motor/studyo/bolumler/validate_episodes.py --require-ready` as the release gate when all final assets and scene actions are available. Passing preflight still does not establish publication readiness: the rendered video, audio/subtitles, technical QC and human visual review remain mandatory.


## Otlukbeli asset-library audit (2026-12-02)

The repository currently records 40 3D library entries. The checked-in character/horse set is not sufficient to approve Otlukbeli's opposing 15th-century armies: the Quaternius entries are explicitly stylized; the non-stylized armored knight is a generic European-style knight asset, not a reviewed Ottoman or Akkoyunlu unit; and the realistic horse candidate is unrigged and depends on the automatic quadruped rig path. A generic bronze cannon candidate exists, but its exact 1473 Ottoman type, carriage and firing setup have not been historically reviewed. These are candidate building blocks only, not approved historical assets.

Do not relabel these candidates as verified faction assets. The next asset milestone is to source or build two distinct 15th-century Anatolian unit appearances (Ottoman and Akkoyunlu), validate their rig/animation and clothing/armor silhouettes, pair a horse and rider with measured saddle seating, and inspect the cannon/carriage against period references. Until then, the Otlukbeli package must remain blocked for final rendering.


## Independent long-form and Shorts format contracts

The same topic-driven production engine now enforces two distinct delivery profiles at package-validation and planning time:

- **Long-form documentary:** landscape 16:9, 900–1200 seconds (15–20 minutes).
- **Independent Shorts:** vertical 9:16, maximum 60 seconds; each Short remains its own episode package with its own script, shot list, narration cues and render output. It is not derived by trimming a long-form master.

The JSON schema rejects out-of-profile durations, and the bpy-free episode planner repeats the checks so callers cannot bypass the duration gate by skipping schema validation. The existing 10-second Otlukbeli package remains a technical prototype and is not silently promoted to either release profile.
