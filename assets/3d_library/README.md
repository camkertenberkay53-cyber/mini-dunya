# assets/3d_library — Sahne Yönetmeni yerel 3D varlık deposu (Faz-76A/76B/76E)

Bu depo **harici, gerçekçi** varlıklar içindir. İnsan ve at Python ile geometrik olarak çizilmez
(`motor/sahne3d/varlik_deposu.py` reddeder). **Faz-76B (kullanıcı kararı): lisans türü denetimi yok** — klasöre konan
her geçerli `.glb` / `.gltf` / `.fbx` (/ `.blend`) rig'li model ve albedo+normal+roughness PBR doku seti doğrudan
kabul edilir (`lisans` alanı yalnız bilgi amaçlı tutulabilir).

## Faz-76E — fotogerçekçi dünya (güncel düzen)

```bash
python3 scripts/otomatik_varlik_indir.py        # gerçekçi modeller + 2K PBR (displacement); zaten var olanı indirmez
python3 scripts/yerel_varlik_tara.py            # ~/Downloads, ~/İndirilenler, assets/ içindeki .glb'leri kategorilere kopyala
python3 -m motor.sahne3d.varlik_ekle benim_kadirgam.glb deniz_gemi   # tek dosya ekle
python3 -m motor.sahne3d.render_blender deniz_savasi --kare 6        # önizleme
```

**Elle eklemek için kayıt gerekmez:** bir `.glb`/`.gltf`/`.fbx` dosyasını aşağıdaki klasörlerden birine bırakman
yeter; motor dosya adından rolünü bulur (ör. `deniz_gemi/kadirga.glb` → gemi, `silah_kusatma/bronz_cannon.glb` → top,
`mimari/topkapi_palace.glb` → saray) ve 1 birim = 1 m, taban Z=0, standart yön, Shade Smooth + PBR denetimiyle sahneye alır.

| Klasör | Roller (dosya adından) | Not |
| --- | --- | --- |
| `karakterler/` | insan (komutan, şövalye, piyade, denizci) | rig + yürü/koş/dur animasyonu zorunlu |
| `hayvanlar/` | at (horse/at/beygir…), hayvan | rig'siz gerçekçi at kabul: kayıtta `"oto_rig": "dortayakli"` → otomatik iskelet + dörtnala |
| `mimari/` | saray, sur, kule, kapı, otağ, yapı | çok dosyalı `.gltf` kendi alt klasöründe |
| `deniz_gemi/` | gemi | uzun eksen otomatik +Y |
| `silah_kusatma/` | top, mancınık, kılıç, kalkan, mızrak, sancak, miğfer, silah | — |
| `doga/` | ağaç, çalı, çimen, kaya, bitki | arazide parçacıkla dağıtılır (eğim/koridor yoğunluğu) |
| `dokular_pbr/` | 9 rol: bozkır toprağı, ıslak çamur, kar, çöl kumu, kale taşı, koyu ahşap, çimen örtüsü, kaya yüzeyi, mermer | albedo + normal + roughness (+ displacement) |
| `hdri/`, `animasyon/`, `yerel/` | — | `yerel/`: depoya girmeyen kişisel dosyalar |

**Önizleme / final ayrımı:** kayıtta `"stilize": true` olan (Quaternius/Kenney low-poly) modeller yalnız önizlemede
yedek olarak kullanılır. **Final modunda** stilize model ve kodla çizilmiş ilkel yer tutucu (kutu/silindir) yasaktır;
eksik rol (ör. gerçekçi `insan`, `gemi`, `mizrak`) render başlamadan açık hata verir.

Eski klasörler (`insan/`, `at/`, `yapi/`, `silah_ekipman/`, `dogal/` …) ilk çalıştırmada otomatik taşınır.

## Kayıt (`kayit.json`)

Kayıt isteğe bağlıdır (klasördeki dosya kendiliğinden tanınır); ek bilgi vermek için:

```json
{"id": "karakterler-asker_01", "kategori": "karakterler", "dosya": "karakterler/asker_01.glb",
 "kaynak_url": "https://…", "lisans": "CC0-1.0", "kaynak_turu": "tarama", "iskelet": "mixamo",
 "donem": "evrensel", "poligon": 48000, "sha256": "…"}
```

- `lisans`: isteğe bağlı bilgi (Faz-76B'den beri denetlenmez). Yeniden dağıtımı istenmeyen dosyalar `yerel/`
  altına konur (`.gitignore`'da; yalnız kaydı depoda kalabilir).
- `kaynak_turu`: `tarama` | `fotogrametri` | `modelleme` | `prosedurel` | `test_proxy` | `bilinmiyor`.
  İnsan ve at için `prosedurel` yasak; `test_proxy` yalnız testlerde (`test_modu`), final render'da her zaman red.
- İnsan/at: iskelet (rig) **ya da** en az bir animasyon klibi (ör. three.js Horse.glb şekil-anahtarı animasyonlu).
- İsteğe bağlı `on_yonu: "+Y" | "-Y" | "+X" | "-X"` — modelin baktığı yön (yoksa ayak kemiğinden/glTF sözleşmesinden).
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
