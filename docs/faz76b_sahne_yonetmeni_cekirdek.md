# Faz-76B — Çok Modlu 3D Sahne Yönetmeni: çekirdek

Faz-76A mimarisinin (`docs/faz76a_sahne_yonetmeni_mimarisi.md`) ve `motor/uretim/kurallar/sahne_yonetmeni.yaml`
kurallarının kodu. Eski Godot `gl_compatibility` 3D hattı **varsayılan kapalı**. 3D çekim artık Blender 5.3 (bpy)
EEVEE + AgX ile üretiliyor.

## Akış

```
yonetmen.sahne_tarifi(set)          saf Python: olaylar, kurgu ritmi, çekim dizisi, ışık geometrisi, kurallar.cekim_denetle
   └─ qa3d.on_denetim               render ÖNCESİ kapı: Anti-Warband, yakın yüz, ritim, match-on-action, set varlıkları,
                                    final'de proxy yasağı / motion blur / hacim gölgesi
render_blender.calistir             varlık + doku seçimi, kalabalık planı, is.json → Blender alt süreci
   └─ blender_sahne.py (bpy)        set + PBR + ışık/sis + kamera yönetmeni + fizik + kalabalık → kareler + rapor.json
   └─ ffmpeg                        önizleme: anahtar kareler gerçek zaman konumunda, aralar çapraz geçiş (24 fps)
                                    final: her kare, 24 fps
   └─ qa3d.son_denetim              render SONRASI kapı: Blender'ın yazdığı gerçek olgular + görüntü ölçümü + video
```

## Modüller

| Dosya | Görev |
| --- | --- |
| `motor/sahne3d/yonetmen.py` | Aksiyon olayları (adım/toynak, atış, kırılma). Kurgu ritmi: çekim süreleri kırılmaya doğru geometrik daralır (2,2 sn × 0,68ᵏ, en kısa 0,7 sn) ve dizi kırılmaya tam oturur. Match-on-action: her kesme en yakın aksiyon olayına kaydırılır, kırılma kesmesi tam kırılma karesinde. Çekim dizisi: geniş (135 mm, f/4, 34 m) → omuz üstü takip (85 mm, f/2.8, 10 m) → çapraz takip → … → kırılmada geniş. El kamerası genliği takipte daha güçlü. Işık geometrisi: güneş/pencere aksiyonun gittiği yönde, kameraya karşı (ters ışık ≥ 120°). Klonsuz kalabalık planı: ≥ 3 varyant, (sütun + 2·satır) mod n ile komşular asla aynı değil, zaman kaydırma, boy ölçeği, sapma. |
| `motor/sahne3d/blender_sahne.py` | bpy tarafı (kendi kendine yeter; `python3 … is.json` ya da `blender -b -P … -- is.json`). **Setler:** açık arazi (eğimli arazi, kama düzeninde 5 süvari, karşıdan yürüyen ordu, çarpışma), kale surları (mazgallı sur + kuleler + kütüphaneden kapı modeli, kolu dönen mancınık, balistik mermi, sur darbesi), saray salonu (yüksek pencereler, sütunlar, kürsü/taht, meşaleler, karar anında duran yürüyüş, koridorda muhafızlar). **Işık:** AgX + Medium High Contrast, alçak sıcak güneş, gök dokusu (MULTIPLE_SCATTERING), hacim kutusu (Principled Volume, anizotropi). EEVEE'de dünya hacmi güneşi tamamen yuttuğu için kutu kullanılır. **Kamera:** her çekim ayrı kamera + marker; DOF odağı özne (kırılmada darbe noktası); nişan boşluğuna gürültü = el kamerası; iç mekânda kamera salon kutusuna kırpılır. **Fizik:** rüzgâr alanı, kumaş sancak/perde (sabit kenar grubu), toynak/ayak tozu (yumuşak puf), darbe kıvılcımı + ışık çakması, sur kırpıntısı, duman, havada asılı toz. Simülasyon `ptcache.bake_all` ile sırayla pişer. **Kalabalık:** araziye ışınla oturur, atlar eğime göre eğilir, NLA şeridiyle zaman kaydırma, süvari için geometriden bulunan bacak zinciriyle oturuş pozu. Bu poz doğrulanamazsa model binici olmaz (rapora uyarı). **Yükleyici:** glb/gltf/fbx/blend; glTF kemik-görünüm küresi atılır; boy normalize; ileri yön ayak kemiğinden ya da at için baş ucundan; iskelet/animasyon yoksa red. |
| `motor/sahne3d/render_blender.py` | Orkestrasyon + CLI. `MINI_DUNYA_BLENDER=/yol/blender` ya da bpy modülü. Doku rolleri (zemin/taş/ahşap) ada göre; eksikse red (yedek yok). |
| `motor/sahne3d/qa3d.py` | Ön ve son QA kapısı. Son QA ölçülemeyen şeyi geçmiş saymaz. |
| `motor/sahne3d/test_proxy.py` | **Yalnız test**: çevrimdışı rig'li proxy insan (3 varyant, Walk/Run/Idle) + proxy at (Gallop). `kaynak_turu=test_proxy` → üretimde/final'de red. |
| `motor/sahne3d/final_cli.py`, `colab/sahne3d_final.ipynb` | Tek komut final render (GPU yoksa red; `--cycles-gpu` açık seçim). Colab: Blender 5.3 Linux paketi + varlık indirici + tek komut. |
| `motor/uretim/render.py` | `godot_uyumluluk_acik()`: 3D çekim `REDDEDİLDİ` (yalnız `GODOT_UYUMLULUK=1` ile eski yol). |

## Ölçümler (bu ortam: 2 çekirdek Xeon, GPU yok, EEVEE Mesa llvmpipe)

| Koşu | Kare | Blender toplam | Kare başı (ilk kare hariç) | QA |
| --- | --- | --- | --- | --- |
| açık arazi, test proxy | 6 | 30,7 sn | 4,1 sn | geçti |
| kale surları, test proxy | 6 | 30,0 sn | 4,1 sn | geçti |
| saray salonu, test proxy | 6 | 19,4 sn | 2,5 sn | geçti |
| açık arazi, **gerçek GLB** (asker/Xbot/CesiumMan + Horse) | 6 | 74,7 sn | 10,3 sn | geçti |

Boş sahne tabanı yaklaşık 1,75 sn/kare. Çözünürlük süreyi değiştirmiyor, maliyet llvmpipe'ın sabit geçişlerinden
geliyor. Bu yüzden bu CPU'da **30 sn bütçeye yaklaşık 6 anahtar kare sığıyor**. 12–15 anahtar karelik animatik ~50–60 sn
(gerçek varlıkla ~2 dk) sürüyor. GPU'da aynı animatik 30 sn'nin altında kalır. `onizleme.profil_plani` bu durumu
`butce_icinde: false` diye açıkça yazar; `sonuc.json → butce` ölçülen süreyi verir.

Görseller: `docs/faz76b/onizleme_*.jpg` (6 anahtar karelik kontak sayfaları).

## Bilinen sınırlar

- Önizleme 1 örnekli. Hacim ışığında belirgin gürültü ve dama deseni var, çünkü froxel jitter'i birikmiyor. Final (64 örnek, karo 4) bunu temizler.
- three.js Horse.glb iskeletsiz, şekil-anahtarı animasyonlu ve low-poly. Açık rig'li gerçekçi at modeli bulunamadı; kütüphaneye daha iyi bir at eklenirse otomatik kullanılır.
- CesiumMan'de iki bacak zinciri bulunamadı, bu yüzden binici olmuyor (yaya olarak kullanılıyor). Asker ve Xbot binici.
- Planlayıcı entegrasyonu (plan_denetim şemasında yeni çekim türü) korunan modülde olduğu için sonraki faza kaldı. Sahne yönetmeni şimdilik bağımsız API/CLI.
