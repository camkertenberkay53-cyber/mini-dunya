# Faz-76F — Eksik üç varlığın otomasyonu ve final doğrulaması

Bu fazda Cycles T4 hız, denoiser ve ışık ayarlarına (3aaf783) dokunulmadı.

## 1. Kaynaklar

Bütün kaynaklar girişsiz, GitHub LFS üzerinden (`scripts/otomatik_varlik_indir.py`). Her rol için aday bağlantı listesi var.

| Rol | Dosya | Kaynak deposu | Özellik |
| --- | --- | --- | --- |
| insan (zırhlı şövalye) | `karakterler/sovalye_zirhli.glb` | JeremiasMeister/enigma-3d | 15k üçgen, dokulu, kalkan + kılıç, mixamo iskeleti (69 kemik) |
| mızrak | `silah_kusatma/mizrak_demir.glb` | ConcordDev/concord-cognitive-engine | 2.06 m, demir uç |
| gemi | `deniz_gemi/kalyon_nao_victoria.glb` | umitalgan061-sudo/aapw | Nao Victoria karakası, 21k üçgen, 6 doku; kayıtta `on_yonu: -Y` |
| top | `silah_kusatma/top_bronz.glb` | HubKit aynası (Poly Haven cannon_01) | 41k üçgen |
| kaya | `doga/kaya_kaya_blogu.glb`, `doga/kaya_07.glb` | HubKit aynası (Poly Haven) | fotogrametri |
| çalı | `doga/cali_egrelti.glb` | HubKit aynası (Poly Haven fern_02) | — |

Lisanslar denetlenmedi (kullanıcı kararı: lisans filtresi yok). Kaynak URL'leri `kayit.json` ve `indirme_raporu.json` dosyalarına yazılır.

Hugging Face (Objaverse) ve Smithsonian 3D bu bulut ortamından erişilemiyor. Bu yüzden doğrulanabilen GitHub kaynakları kullanıldı.

## 2. Blender üretim yedeği

`insan`, `mizrak` veya `gemi` rollerinden birinin hiçbir kaynağına ulaşılamazsa ve kütüphanede bu rolde gerçekçi (stilize olmayan) bir model yoksa, `scripts/varlik_uret_blender.py` o modeli Blender ile üretir. Üretim bpy modülüyle ya da `MINI_DUNYA_BLENDER` ikilisiyle çalışır. Üretilen model `kaynak_turu: uretim_yedek` olarak kaydedilir ve Colab akışı durmaz.

Üretilen modeller:

- **Şövalye:**
  - Gövde Skin + Subsurf ile, zincir zırh dokulu.
  - Zırh parçaları bevel'li çelik plakalar: büyük miğfer + vizör, göğüslük, omuzluk, kolluk/bacaklık, dizlik, eldiven, solleret.
  - Kıvrımlı kumaş cübbe ve deri kemer.
  - mixamo adlı 20 kemiklik iskelet, ağırlıklandırılmış.
- **Mızrak:** dişbudak sap, elmas kesitli yaprak uç, yuva, dip demiri, deri sargı.
- **Kalyon:**
  - Loft gövde + kaplama, güverte, baş ve kıç kasarası, küpeşte, top lumbarları.
  - 3 direk, serenler, şişkin yelkenler, halatlar ve cıvadra (30 m).

Dokular numpy ile üretilen 2K PBR haritalar: albedo, normal ve glTF düzeninde roughness/metal (G = pürüz, B = metal). Çelik, ahşap, kumaş, deri ve yelken bezi için ayrı setler var.

**Seçim önceliği:** indirilen/taranan model → üretim yedeği → stilize model (yalnız önizlemede).

**QA uyarısı:** Üretim yedeği QA'da hata sayılmaz, `uyarilar` alanında görünür.

Not: Üretim yedekleri gerçek bir taramanın kalitesine ulaşmaz; yalnız akışın durmaması içindir.

## 3. Motor

- **`insansi_dongu`:** Yürü/koş/dur klibi olmayan insan iskeletleri (mixamo ya da üretim yedeği) için Walk, Run ve Idle döngüleri üretir.
  - Kemikler önce adından, sonra taraf bilgisinden bulunur.
  - Salınım dünya ekseninde hesaplanıp kemiğin yerel uzayına çevrilir.
  - T-pozdaki kollar önce yana indirilir.
  - İçe aktarılan klipten kalan kalça ötelemesi sıfırlanır (binici eyer farkı 0,16 m'den 1 cm'ye indi).
- **Deniz:**
  - Su çekimi gemi boyundan hesaplanır.
  - Kameralar gemi büyüklüğüyle orantılı uzaklaşır.
  - Ufka kadar uzanan bir deniz düzlemi eklendi.
  - Su hacmi yalnız Cycles'ta kullanılır; EEVEE'de yüzeyi karartıyordu.
  - Köpük yalnız dalga tepelerinde, sis 0,4 kat, pozlama −0,4 EV.
- **Final kurulum doğrulaması:** `render_blender.calistir(..., profil="final", yalniz_kurulum=True)` final sahneyi tam kurar ama render almaz. Şu durumlarda hata verir:
  - eksik varlık,
  - ilkel yer tutucu,
  - stilize model,
  - binicinin eyerde olmaması.

  Dört setin bu doğrulamadan geçtiği `test_faz76f_eksik_varliklar.py` ile sınanır.

## 4. Colab

"5. İndir" hücresi `final.mp4` dosyalarını şöyle ele alır:

1. Colab Secrets'taki `GITHUB_TOKEN` ile `camkertenberkay53-cyber/mini-dunya` deposunda yeni bir GitHub Release (ön sürüm, etiket `sahne3d-final-<tarih>`) oluşturur ve videoları yükler.
2. Token yoksa ya da yükleme başarısız olursa dosyayı tarayıcıya indirir.

YouTube'a yükleme yapılmaz.
