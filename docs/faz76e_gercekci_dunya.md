# Faz-76E — Fotogerçekçi dünya ve motor uyumu

Bu fazda Cycles T4 hız, denoiser ve ışık ayarlarına (commit 3aaf783) dokunulmadı.

## 1. Kütüphane düzeni ve rol sistemi

`assets/3d_library/` artık şu kategorilerle çalışıyor:

- `karakterler`
- `hayvanlar`
- `mimari`
- `deniz_gemi`
- `silah_kusatma`
- `doga`
- `dokular_pbr`
- `hdri`
- `animasyon`

Eski klasörler ilk çalıştırmada otomatik taşınır. Bunu `vd.eski_yapidan_tasi` yapar ve `kayit.json` içindeki kimlikleri de günceller.

Her modelin bir **rolü** vardır ve rol dosya adından bulunur (`vd.rol_bul`). Olası roller:

- insan, at, hayvan
- saray, sur, kule, kapı, otağ, yapı
- gemi
- top, mancınık, kılıç, kalkan, mızrak, sancak, miğfer, silah
- ağaç, çalı, çimen, kaya, bitki

Klasöre elle bırakılan bir `.glb`, `.gltf` veya `.fbx` dosyası için kayıt gerekmez; motor onu kendiliğinden tanır.

## 2. Motor uyumu (`motor/sahne3d/blender_sahne.py`)

**Metrik ölçek.** `metrik_olcek` her modeli 1 birim = 1 m olacak şekilde ölçekler:

- Önce birimi algılar: m, cm, mm, dm veya inç.
- Algılanamazsa modeli rolün gerçek boyutuna oturtur (`OLCEK` tablosu).
- Tabanı Z=0'a indirir.
- Yönü düzeltir: gemi ve saray için uzun eksen +Y, sur için +X.
- Ağları Shade Smooth yapar.
- PBR bağlantılarını sayar (Base Color, Normal, Roughness, Metallic). Sonuç RAPOR'da `pbr` alanına yazılır.

**Gerçekçi at.** Rig'siz gerçekçi at için kayda `oto_rig: dortayakli` yazılır. Motor bu ata otomatik bir dört ayaklı iskelet kurar:

- Kemikler: gövde, boyun, 4 üst bacak, 4 alt bacak.
- Ağırlıklar geometrik olarak verilir.
- Gallop, Walk ve Idle hareketleri üretilir.

**Binici ve eyer.**

- Motor eyeri bulur (`eyer_bul`) ve binicinin kalçasını eyerin 4 cm üstüne yerleştirir.
- `binici_dogrula` farkı ölçer ve RAPOR'da `binici_eyer` alanına yazar.
- QA, farkın mutlak değeri 0.15 m'yi aşarsa hata verir.
- Eski stilize model için eklenen 0.63 kafa küçültme yaması kaldırıldı.

**Final koruması.** Final modunda şu ikisi yasaktır ve eksik rol açık hata verir (`ilkel_yasak`):

- Stilize (low-poly) modeller.
- Kodla çizilmiş ilkel yer tutucular.

Önizlemede yer tutucuya izin verilir ve RAPOR'da `ilkel_yer_tutucu` alanına kaydedilir.

**Arazi.**

- Final'de 1 m alt bölüm kullanılır.
- Malzeme eğime göre karışır: düz yerde çimen, dik yamaçta kaya.
- Displacement haritası Cycles'ta gerçek yer değiştirme, EEVEE'de kabartma olarak çalışır.

**Yeşillik.** `yesillik_dagit` kütüphanedeki ağaç, çimen, çalı ve kaya modellerini saç parçacığıyla (koleksiyon örnekleme) dağıtır. Yoğunluğu iki şey belirler:

- Eğim.
- Aksiyon koridoru.

Profile göre seçim değişir: kışta karlı çam, çölde palmiye.

**Deniz.** `set_deniz_savasi` şunları kurar:

- Ocean Modifier (dalga ve köpük katmanı, zamanla canlanır).
- Fiziksel su malzemesi: IOR 1.333, Cycles'ta transmission, hacimsel soğurma.
- Deniz tabanı.
- 3 gemilik filo, salınım hareketiyle.
- Top ateşi, duman ve pruva köpüğü.

**Saray.** Sponza avlusu gerçek saray modeli olarak kullanılır:

- Avlu zemini ışınla bulunup Z=0'a oturtulur.
- Kamera avlu kutusuna sert kırpılır.
- 85 mm telefoto için gereken mesafeyi bulmak üzere kamera uç kemerlerin altına inebilir.

## 3. Varlık kaynakları

`scripts/otomatik_varlik_indir.py` artık yalnız gerçekçi kaynakları kullanır ve lisans filtresi uygulamaz. Zaten var olan dosyayı tekrar indirmez; `--zorla` ile yeniden indirilir.

| Rol | Kaynak |
| --- | --- |
| at (35k üçgen, 2K PBR), meşe, köknar, karlı çam, çam, palmiye, çimen öbeği | ir-engine-assets-basic (Microsoft 3D kitaplığı, CPAL); GitHub LFS üzerinden doğrudan HTTP |
| saray | Khronos glTF-Sample-Assets **Sponza** (çok dosyalı glTF) |
| kaya, çalı, çimen, ağaç, top, kılıç, kalkan, sancak, gemi | Poly Haven model API'si (çalışma anında arama) |
| 9 doku rolü (2K + displacement) | Poly Haven API, ardından AmbientCG, ardından yerel önbellek; hiçbiri yoksa açık RED |

**Elle eklenmesi gerekenler.** Gerçekçi, rig'li tarihî asker, komutan ve denizci modelleri ile tarihî savaş gemileri (kadırga, kalyon) giriş yapmadan doğrudan HTTP ile indirilebilen açık bir kaynakta yok. Bunlar `karakterler/` ve `deniz_gemi/` klasörlerine elle eklenmelidir. O zamana kadar final modu bu rollerde açık hata verir; sessiz yer tutucu kullanılmaz.

`scripts/yerel_varlik_tara.py` şu klasörleri tarar ve bulduğu modelleri dosya adına göre altı kategoriye kopyalar:

- `~/Downloads`
- `~/İndirilenler`
- `assets/`
- verilen ek klasörler

Aynı içerik (sha256) ikinci kez eklenmez.

## 4. Colab

`colab/sahne3d_final.ipynb` isteğe bağlı bir Google Drive önbelleği kullanabilir (`DRIVE_ONBELLEK = True`, klasör `/content/drive/MyDrive/mini-dunya-assets`):

1. İndiriciden önce `rsync --ignore-existing` ile Drive'dan depoya kopyalar.
2. İndiriciden sonra yeni dosyaları Drive'a geri yazar.

Drive'a elle bırakılan `.glb` dosyaları da tarayıcıyla kütüphaneye alınır.

## 5. Sınırlar (dürüst not)

- Bulut ortamında Poly Haven ve AmbientCG erişilemez. Doku rollerinden `kar`, `islak_camur` ve `mermer` burada RED durumunda; Colab'da ya da kendi makinende indirilir.
- Önizlemeler EEVEE ile, 288x512 çözünürlükte doğrulandı. Doğrulanan setler:
  - açık arazi (gerçekçi at, oto rig, eyer farkı ≤ 1 cm)
  - kale
  - Sponza sarayı
  - deniz (test vekili gemiyle)
- Final Cycles render bu ortamda çalıştırılmadı (GPU yok).
