# Faz-76A — Çok Modlu 3D Sahne Yönetmeni: analiz ve mimari plan

Durum: **analiz + temel sözleşme**. Bu fazda render motoru yazılmadı; uzun render ve tam test paketi çalıştırılmadı.
Bütçe kilidi (`MINI_DUNYA_WEEKLY_BUDGET_TL=300`) ve `YOUTUBE_YAYIN=1` korumasına dokunulmadı.

## 1. Ortam bulguları (ölçülen)

| Konu | Bulgu |
| --- | --- |
| Blender | Ayrı bir `blender` uygulaması yok. **bpy 5.3.0** Python modülü olarak kurulu (`/usr/local/lib/python3.13/site-packages/bpy`); başsız çalışıyor. |
| GPU | Yok (`nvidia-smi` yok, `/dev/dri` yok). Cycles yalnız CPU görüyor (Intel Xeon 2,1 GHz, **2 çekirdek**, 7 GB RAM); CUDA/HIP yüklenemiyor. |
| EEVEE | Başsız çalışıyor (Mesa EGL / llvmpipe yazılım OpenGL üzerinden). |
| Renk yönetimi | Fabrika ayarları yüklenince **AgX kullanılabilir** (`read_factory_settings` öncesinde yalnız `NONE` görünüyor; sahne kurucu ayarları yükleyerek başlamalı). |
| Cycles | CPU + OpenImageDenoise çalışıyor. |
| Mevcut 3D yolu | Blender yalnız **varlık üretiminde** kullanılıyor. Sahneler **Godot 4.7 `gl_compatibility`** renderer'ıyla, `xvfb-run` + `--rendering-driver opengl3` (llvmpipe) üzerinden çiziliyor (`motor/uretim/render.py`). |

Render hızı (`deneyler/faz76a/onizleme_olcum.py`; varsayılan sahne + 40 Suzanne, AgX + hacimsel sis + 85 mm DOF +
motion blur):

| Motor | Çözünürlük | Örnek | sn/kare |
| --- | --- | --- | --- |
| EEVEE | 540×960 | 4 | ≈ 5,1 (ilk kare gölgelendirici derlemesi dahil) |
| EEVEE | 360×640 | 1 | ≈ 1,75 |
| EEVEE tek kare (ısınmış) | 360×640 | 4 | ≈ 3,5 |
| Cycles CPU + OIDN | 540×960 | 4 | ≈ 5,4 |
| Workbench (gölgeli) | 360×640 | — | ≈ 1,27 |

**Sonuç: bu makinede 5–6 sn'lik bir sahnenin TAM hareketli (24 fps ≈ 132–144 kare) önizlemesi 30 sn'nin altına
inemez.** En hızlı yol bile ~1,3 sn/kare. 30 sn bütçesi ancak ~15 anahtar kareye yetiyor (aşağıdaki iki profile bak).

## 2. Otlukbeli / blender3d neden "Warband" gibi görünüyor — teknik teşhis

Kaynak: `motor/godot/project.godot`, `motor/godot/sahneler/{ortam,film,sinema,cekim}.gd`,
`motor/uretim/kurallar/{gorsel,kamera}.yaml`, `motor/varlik/blender/*`, pilot karesi
`motor/uretim/pilotlar/roma-lejyon-kartali/video_kareleri.jpg`.

1. **Renderer kapasitesi sessizce düşüyor.**
   - `project.godot`: `renderer/rendering_method="gl_compatibility"`. Godot'nun Compatibility renderer'ı **hacimsel sis,
     SSAO, SSIL, SDFGI ve SSR desteklemez**.
   - `ortam.gd` bunları açıyor (`volumetric_fog_enabled`, `ssao_enabled`, `ssil_enabled`), ama bu sürücüde etkisizler.
     Geriye yalnız mesafe sisi (`fog_density`) ve düz ortam ışığı kalıyor. Derinlik ve atmosfer kaybı buradan geliyor.
   - Sebebi ortam: GPU yok, Godot llvmpipe üzerinde yalnız OpenGL3 (Compatibility) ile çalışabiliyor.
2. **Düz, yüksek anahtarlı (high-key) ışık.**
   - Tek `DirectionalLight3D` güneş + ikinci bir "dolgu" yönsel ışık + gökten ortam ışığı (`ortam_isik 0.38–0.42`).
   - Pozlama 1,24–1,32, sinema profilinde bile.
   - Ters ışık/silüet kuralı yok; güneş çoğunlukla kameranın yanında ya da arkasında. Sonuç: gölgesiz, kontrastsız,
     soluk gök.
3. **Lens oyun kamerası gibi.**
   - `kamera.yaml` dikey FOV 30–46°. Dikey 9:16 kadrajda (36 mm kenar dikeyde) bu yaklaşık **42–67 mm eşdeğeri** demek (normal açı).
   - Telefoto sıkıştırma ve arka plan ayrışması yok.
4. **DOF sahte, motion blur yok.**
   - DOF, `film.gd` içinde ekran uzayı bulanıklaştırma (kenarlarda hale, öznenin etrafında yanlış bulanıklık).
   - Godot'da motion blur yok; hızlı hareket "oyun" gibi keskin ve kesik görünüyor.
5. **Varlıklar oyun/low-poly kökenli.**
   - Atlar: Quaternius **LowPoly Animated Farm Animals**. Köşe rengi, doku yok (`binek_uret.py`).
   - Giysiler gövde yüzeyinin dışarı itilmiş kopyası (`giysi.py`); zırh, miğfer ve kalkan Python ile prosedürel
     (`ekipman_uret.py`, 671 satır). Kumaş ve deri malzemesi yok, "plastik" görünüyor.
   - Kalabalıkta aynı model aynı pozda kopyalanıyor (pilot karesinde birebir tekrar eden askerler).
6. **Zemin ve gök.** Ot kartları ve tek renk arazi; dağlar düz pus katmanı. HDRI, gerçek gök ve hava perspektifi yok.
7. **Renk.** `filmic` / `agx` tonemap var, ama düz ışıkla birleşince ton aralığı dar kalıyor; doygunluk ve kontrast
   bunu kurtaramıyor.

Kısacası sorun tek bir ayar değil: **renderer (Compatibility) + ışık tasarımı + lens + varlık kalitesi** birlikte
"Warband" görüntüsünü üretiyor. Godot yolunu iyileştirmek, Compatibility kısıtı yüzünden aynı tavana takılır.
Yeni yönetmen **Blender (EEVEE/Cycles)** üzerine kurulmalı.

## 3. Çok Modlu 3D Sahne Yönetmeni — mimari

```
plan çekimi (tur: "sahne3d") ─► yonetmen.py ─► sahne tarifi (set, aksiyon, kamera, ışık, atmosfer, fizik, varlıklar)
                                     │
                                     ├─ kurallar.cekim_denetle()   ← anti-Warband kapısı (render'dan ÖNCE)
                                     ├─ varlik_deposu.set_hazir_mi() ← eksik varlık = render yok (prosedürel yedek yok)
                                     ▼
                       render_blender.py (alt süreç: bpy başsız) ─► setler/<set>.py kurar
                         isik.py · kamera.py · atmosfer.py · fizik.py · kalabalik.py · yukleyici.py
                                     ▼
                       PNG dizisi ─► ffmpeg ─► çekim.mp4 ─► qa3d.py (Hard QA) ─► mevcut kurgu.py / uzun_kurgu.py
```

### 3.1 Gerçekçi varlık stratejisi (`assets/3d_library/`) — bu fazda kuruldu

- Klasörler (Faz-76E ile yeniden düzenlendi → `karakterler, hayvanlar, mimari, deniz_gemi, silah_kusatma, doga`; eski düzen:) `insan, at, animasyon, silah_ekipman, yapi, yapi_ic, mobilya, kusatma_aleti, sancak_kumas, dogal,
  dokular_pbr, hdri, yerel`. Ayrıntı: `assets/3d_library/README.md`.
- Kayıt `kayit.json` + denetim `motor/sahne3d/varlik_deposu.py`:
  - lisans yalnız CC0 / atıflı CC-BY / Mixamo;
  - **insan ve at için prosedürel kaynak yasak, rig zorunlu**;
  - PBR setinde albedo + normal + roughness zorunlu;
  - sha256 tutarlılığı.
- **Mixamo:** Adobe koşulları ham dosyanın yeniden dağıtımına izin vermez. Dosya `yerel/` altında durur
  (gitignore'da), yalnız kaydı depoya girer; her makinede kullanıcı kendi hesabıyla indirir.
- **Edinim kısıtı:** bu çalışma ortamından PolyHaven, ambientCG, Mixamo ve Sketchfab'a erişilemiyor (yalnız GitHub ve
  paket depoları açık). İlk varlık seti kullanıcı tarafında indirilip konmalı ya da GitHub'daki CC0 setlerden alınmalı.
- Eksik varlıkta set "hazır değil" sayılır ve render yapılmaz; **sessiz prosedürel yedek yok**.
- Büyük ikili dosyalar için Git LFS önerisi Faz-76B kararı.

### 3.2 Sinematik ışık ve atmosfer — Anti-Warband kuralları (`kurallar/sahne_yonetmeni.yaml`)

`motor/sahne3d/kurallar.cekim_denetle()` her çekim tarifinde zorunlu tutar:

| Kural | Değer |
| --- | --- |
| Renk yönetimi | **AgX** (Filmic/Standard yasak); pozlama −1,5…+0,5 EV (high-key yasak) |
| Lens | **≥ 85 mm** (85/100/135/200), 36 mm sensör |
| Alan derinliği | zorunlu, f/0.95–f/4, odak bir özneye ya da metreye kilitli |
| Motion blur | zorunlu, deklanşör 0,35–0,6 (≈180°) |
| Hacimsel sis | zorunlu, yoğunluk 0,003–0,06; anizotropi 0,3–0,85 (ters ışıkta huzme) |
| Ters ışık / silüet | kameraya ≥ 120° açılı anahtar ya da ters ışık zorunlu; dolgu/anahtar ≤ 0,35; tek düz güneş yasak |
| Rüzgâr / toz | en az bir rüzgâr kuvvet alanı + toz/duman parçacığı |
| Kadraj | **yakın yüz planı yasak** (`ekstrem_yakin`, `yakin`, `yuz`); insan öznesi kadrajın ≤ %45'i, kamera ≥ 6 m |
| Kalabalık | aynı model + aynı poz yasak: ≥ 3 model varyantı + animasyon zaman kaydırma |

### 3.3 Üç ana set

| Set | Aksiyonlar | Işık / atmosfer | Fizik |
| --- | --- | --- | --- |
| `acik_arazi` | koşan süvari, yürüyen ordu, sancak dalgalanması | altın saat, alçak güneş (4–14°) **karşıdan**, HDRI gök, dünya hacmi 0,008 | rüzgâr, toynak tozu, sancak kumaşı, ot salınımı |
| `kale_surlari` | mancınık atışı, sura yaklaşma | bulutlu gök, ters ışık, duman + toz, hacim 0,015 | rüzgâr, duman, mermi yörüngesi, sancak |
| `saray_salonu` | taht, yürüyüş, ışık huzmeleri, karar anı | pencere alan ışığı → hacimsel huzme (kutu hacmi 0,03), dolgu 0,2 | huzmede toz, perde rüzgârı, mum alevi |

Her setin örnek kamerası kurallara uyar (85–135 mm, f/2–f/4). Sahne kurucular (`setler/*.py`) Faz-76B'de yazılır.

### 3.4 Hızlı önizleme profili

`motor/sahne3d/onizleme.kare_plani()` ölçülen kare süresiyle bütçeyi böler:

- **`onizleme_gpu`** (GPU'lu çalıştırıcı): EEVEE 540×960, 24 fps, 8 örnek, hacim karosu 16.
  - 5,5 sn = 132 kare; tipik bir GPU'da ~0,1–0,2 sn/kare → **< 30 sn, tam hareket**.
- **`onizleme_cpu`** (bu ortam): EEVEE 360×640, 1 örnek, hacim karosu 16.
  - Ölçülen ~1,75 sn/kare + ~3,5 sn derleme payıyla 30 sn'ye **~15 anahtar kare** sığıyor.
  - Kareler sahneye eşit aralıkla yayılıyor (ilk ve son kare dahil) ve ffmpeg çapraz geçişle 5–6 sn'lik bir
    **animatiğe** diziliyor.
  - Işık, sis, lens, DOF ve kompozisyon sınanabiliyor; akıcı hareket sınanamıyor.
  - Bu ortamda "< 30 sn'de tam hareketli EEVEE önizlemesi" fiziksel olarak mümkün değil; GPU gerekir.
- **`final`:** Cycles 1080×1920, 128 örnek + OIDN. CPU'da dakikalar/kare; GPU'lu çalıştırıcı ya da gece kuyruğu ister.

## 4. Dosya planı

### 4.1 Bu fazda eklenenler (Faz-76A)

| Dosya | Ne |
| --- | --- |
| `motor/uretim/kurallar/sahne_yonetmeni.yaml` | anti-Warband kuralları, 3 set, render profilleri + ölçümler |
| `motor/sahne3d/__init__.py` | paket |
| `motor/sahne3d/kurallar.py` | `cekim_denetle()` — render öncesi kural kapısı |
| `motor/sahne3d/varlik_deposu.py` | `assets/3d_library` kayıt denetimi, `set_hazir_mi()` |
| `motor/sahne3d/onizleme.py` | önizleme bütçe planı (tam hareket / anahtar kare) |
| `assets/3d_library/` | klasör iskeleti, `README.md`, boş `kayit.json`; `yerel/` gitignore'da |
| `deneyler/faz76a/onizleme_olcum.py` | bu makinede EEVEE/Cycles/Workbench hız ölçümü |
| `motor/testler/test_faz76a_sahne_yonetmeni.py` | 18 offline test (render yok) |

### 4.2 Yeniden kullanılacak mevcut parçalar

| Parça | Nasıl |
| --- | --- |
| `otonom_uret.py`, `sahne_bolucu.py`, `ses_yonetmeni.py`, `seslendirme.py` | senaryo → çekim bölme → zaman çizelgesi → TTS aynen; yeni niyet türü `sahne3d` eklenir |
| `kurgu.py`, `uzun_kurgu.py` | birleştirme, ses karışımı, altyazı, QA aynen; `render.render` yeni türü döndürür |
| `motor/uretim/render.py` | dağıtıcı: `tur == "sahne3d"` → `motor/sahne3d/render_blender.py` (Godot yolu blender3d için kalır) |
| `motor/studyo/{atmosfer,gorsel_efekt,ambiyans,ses_standardi,altyazi_vurgu}.py` | ses ve altyazı aynen; LUT/overlay katmanı 3D çekimde varsayılan kapalı (ışık render'da), istenirse düşük yoğunluk |
| `motor/varlik/goruntu_yonu.py`, `harita.py`, `kunye.py` | yön Hard QA, taktik harita, künye aynen |
| `motor/varlik/blender/mekan_uret.py` | CC0 glTF içe aktarma + PBR koruma + üçgen azaltma → `yukleyici.py`'nin temeli |
| `motor/varlik/blender/olc.py`, `animasyon_hizi.py`, `binek_uret.py` (yalnız zemin hızı ölçüm yöntemi) | ayak kayması / yürüyüş hızı ölçümü yeni atlara uygulanır |
| `motor/uretim/{kamera_denetim,ayak_kaymasi,koreografi,kalabalik}.py` + `kamera.yaml` hareket türleri | kamera hareketi ve dizilim mantığı (lensler 85 mm+ kuralına göre yeniden ayarlanır) |
| `motor/varlik/cc0/polyhaven` (47), `cc0/ambientcg` (6), `oga/ual2`, `makehuman` | PBR doku/modeller, CC0 animasyon kütüphanesi; kayıtları `assets/3d_library/kayit.json`'a taşınır |

### 4.3 Yeni sahne yolunda kullanılmayacaklar (blender3d için yerinde kalır)

- Godot `gl_compatibility` sahne yolu (`motor/godot/sahneler/*`, `film.gd` sahte DOF)
- Quaternius LowPoly at
- Prosedürel giysi ve zırh (`giysi.py`, `ekipman_uret.py`)
- Stilize karakterler

### 4.4 Sıfırdan yazılacaklar (Faz-76B ve sonrası)

| Dosya | Görev |
| --- | --- |
| `motor/sahne3d/yonetmen.py` | plan çekimi → sahne tarifi (set ve aksiyon seçimi, 85 mm+ kamera, ışık şeması, fizik) |
| `motor/sahne3d/render_blender.py` | bpy'yi alt süreçte başsız çalıştırma, profil uygulama, PNG dizisi → ffmpeg, önbellek anahtarı |
| `motor/sahne3d/setler/{acik_arazi,kale_surlari,saray_salonu}.py` | set kurucular (HDRI, zemin PBR, yapı yerleşimi) |
| `motor/sahne3d/isik.py` | AgX, HDRI, ters/rim ışık, alan ışığı, hacim ve huzme |
| `motor/sahne3d/kamera.py` | 85 mm+, DOF odak takibi, motion blur, hareket eğrileri |
| `motor/sahne3d/fizik.py` | rüzgâr kuvvet alanı, kumaş (sancak/perde), toz/duman parçacığı, mancınık yörüngesi |
| `motor/sahne3d/kalabalik.py` | geometri örnekleme (instancing), model/renk varyantı, animasyon zaman kaydırma |
| `motor/sahne3d/yukleyici.py` | GLB/FBX/Blend içe aktarma, Mixamo → ortak iskelet eşleme, ölçek doğrulama |
| `motor/sahne3d/qa3d.py` | Hard QA: siluet kontrastı, sis var mı (derinliğe göre parlaklık eğrisi), yüz kadrajı, motion blur izi, donukluk, yön/en-boy |

## 5. Riskler ve kararlar

1. **GPU yok:** final kalitede 3D render bu ortamda pratik değil (Cycles ~dakika/kare).
   - Öneri: GPU'lu bir çalıştırıcı (bulut GPU ya da kullanıcı makinesi) ya da gece kuyruğu.
   - Ücretli servis gerekirse önce bütçe kilidi içinde maliyet tahmini; bu fazda hiçbir servis eklenmedi.
2. **Varlık edinimi:** ortamdan CC0 kütüphanelerine erişim yok. İlk gerçekçi insan/at seti kullanıcıdan gelmeli.
   Mixamo yalnız yerelde.
3. **Tarihî doğruluk:** CC0 insan modelleri dönem kıyafeti taşımaz. Kıyafet/zırh için dönem uyumlu modeller ya da
   gerçek tarama gerekir. Prosedürel zırh bu yolda kullanılmayacak.
4. **Yakın yüz yasağı:** yüz animasyonu ve ten kalitesi sinema düzeyinde değilken anlatım geniş, boy ve sırt
   planlarıyla kurulur. Komutanlar silüet/arka plan ile gösterilir.
