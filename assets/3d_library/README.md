# assets/3d_library — Sahne Yönetmeni yerel 3D varlık deposu (Faz-76A)

Bu depo yalnız **harici, gerçekçi ve lisansı kayıtlı** varlıklar içindir. İnsan ve at Python ile geometrik olarak
çizilmez (`motor/sahne3d/varlik_deposu.py` reddeder).

## Klasörler

| Klasör | İçerik | Biçim | Zorunlu |
| --- | --- | --- | --- |
| `insan/` | rig'li insan modelleri (asker, komutan, saray halkı) | `.glb` / `.blend` | iskelet (mixamo/ubc/rigify/…) |
| `at/` | rig'li at modelleri | `.glb` / `.blend` | iskelet + yürüyüş/dörtnala animasyonu |
| `animasyon/` | iskelete bağlı hareketler (yürü, koş, dörtnala, mancınık kur) | `.glb` / `.fbx` | hangi iskelete ait olduğu |
| `silah_ekipman/` | kılıç, mızrak, kalkan, miğfer | `.glb` | PBR malzeme |
| `yapi/`, `yapi_ic/`, `mobilya/` | sur, kule, kapı; salon, sütun, taht | `.glb` / `.blend` | PBR malzeme |
| `kusatma_aleti/` | mancınık, koçbaşı | `.glb` / `.blend` | eklem/rig (atış animasyonu için) |
| `sancak_kumas/` | sancak, perde, çadır kumaşı | `.blend` (kumaş simülasyonu) | — |
| `dogal/` | kaya, ağaç, ot, çalı | `.glb` | PBR + LOD |
| `dokular_pbr/` | zemin, taş, ahşap, deri, metal | `.png` / `.jpg` (2K–4K) | **albedo + normal + roughness** (+ ao/displacement) |
| `hdri/` | gök ve aydınlatma ortamları | `.exr` / `.hdr` (2K–4K) | — |
| `yerel/` | **depoya girmeyen** dosyalar (ör. kullanıcının kendi Mixamo indirmesi) | — | yalnız kaydı depoda |

## Kayıt (`kayit.json`)

Her dosya bir kayıtla girer:

```json
{"id": "insan-asker-01", "kategori": "insan", "dosya": "insan/asker_01.glb",
 "kaynak_url": "https://…", "lisans": "CC0-1.0", "kaynak_turu": "tarama", "iskelet": "mixamo",
 "donem": "evrensel", "poligon": 48000, "sha256": "…"}
```

- `lisans`: `CC0-1.0`, `CC-BY-4.0` (`atif: {yazar, kaynak}` zorunlu) ya da `MIXAMO`.
  - **Mixamo** (Adobe) dosyaları yeniden dağıtılamaz: dosya `yerel/` altında, `depoya_girer: false`.
  - Her makinede kullanıcı kendi hesabıyla indirir.
- `kaynak_turu`: `tarama` | `fotogrametri` | `modelleme` | `prosedurel`. İnsan ve at için `prosedurel` yasak.
- `dokular_pbr` kaydında `haritalar: {albedo, normal, roughness, …}` zorunlu.
- Denetim: `python3 -c "from motor.sahne3d import varlik_deposu as v; print(v.depo_denetle(dosya_kontrol=True))"`

## Edinim notu

Bu çalışma ortamında yalnız GitHub ve paket depoları açık; PolyHaven, ambientCG, Mixamo ve Sketchfab'a doğrudan erişim
yok. Varlıklar kullanıcı tarafından indirilip buraya konur ya da GitHub'da barındırılan CC0 setlerden alınır.

Depoda zaten bulunan CC0 kaynaklar yeniden kullanılabilir:
- `motor/varlik/cc0/polyhaven`: 47 PBR doku/model
- `motor/varlik/cc0/ambientcg`: 6
- `motor/varlik/oga/ual2`: Universal Animation Library 2
- `motor/varlik/makehuman`: CC0 taban ağ

Büyük ikili dosyalar için Git LFS önerilir; Faz-76B'de kararlaştırılacak.
