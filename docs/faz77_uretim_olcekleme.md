# Faz-77 — Üretim ölçekleme (günlük 45 sn Shorts, haftalık 2 × 15 dk belgesel)

Bu fazda yeni bir motor yazılmadı; mevcut zincir bağlandı ve ayarlandı.

## Mevcut zincir

`otonom_uret.py` üç adımda çalışır:

1. **planla** — Wikipedia ve OpenAlex araştırması, Gemini ile senaryo, Commons 2.5D görseller, `uretim_hatti` ile çekim planı ve `sahne3d` yönlendirme tablosu.
2. **render** — `render.render` çağrılır:
   - savaş, kuşatma, saray ve deniz cümleleri → `yonlendirme.render_et` → Blender sahne yönetmeni (`render_blender`)
   - harita, 2.5D ve AI klip çekimleri → mevcut yollar
3. **kurgu** — `kurgu.uret` (Shorts) ya da `uzun_kurgu.uret` (belgesel) çalışır:
   - seslendirme: Piper ya da Edge TTS
   - ses yönetmeni (müzik ve efekt, loudnorm)
   - altyazı: Shorts'ta videoya yakılır, belgeselde ayrı `.srt` dosyası
   - ffmpeg ile birleştirme ve kalite kapısı
   - kapak, Shorts kesitleri ve dublaj

Haftalık 300 TL bütçe kilidi ve `YOUTUBE_YAYIN` kilidi değiştirilmedi.

## Üretim hedefine engel olan sorunlar ve çözümleri

| Sorun | Çözüm |
| --- | --- |
| Format fps'i 30, 3D sahne yönetmeni 24 fps render ediyordu | `format.yaml` profilleri 24 fps oldu. Hedef süreler de buraya taşındı: Shorts 40–50 sn, belgesel 14–20 dk (plan 930 sn) |
| GPU yokken 3D çekimler HATA veriyordu ve üretim tamamen duruyordu | `yonlendirme.mod()` artık `onizleme` modunu da biliyor: 3D çekim `cpu_onizleme` ile render edilip plan çözünürlüğü, fps ve süresine ölçekleniyor. Sonuç "yayın kalitesi değil" diye işaretleniyor. |
| GPU final render EEVEE'yi kullanıyordu; Colab'da başsız EGL riski var | Final render artık Cycles (OptiX ya da CUDA aygıtı Blender içinde seçiliyor, 3aaf783 T4 ayarları). Motor `MINI_DUNYA_SAHNE3D_MOTOR` ile değiştirilebilir. |
| Cümle başına 3D çekim 2–4 sn; iç kurgu kuralı (en az 2 kamera planı) tek planlı çekimi reddediyordu | `ritim.ic_kurgu_en_az_sn: 4.0`: daha kısa çekim tek kamera planı sayılıyor, kesmeyi dış kurgu yapıyor. Bütün set ve aksiyonlarda 2,4 / 3,4 / 4 / 6 sn çekimler ön denetimden geçiyor. |
| Aynı set her çekimde aynı aksiyonla tekrar ediyordu | Aynı set tekrar ettikçe setin zamanlaması tanımlı aksiyonları sırayla kullanılıyor; her çekimin kendi tohumu var. `tekrar_raporu` set/aksiyon dağılımını ve birebir tekrar sayısını yazıyor. |
| Belgesel için süre tahmini yoktu (kontrolsüz uzun render riski) | `motor.sahne3d.kapasite`: GPU'da 2 karelik final sondasıyla kare süresi ölçülüyor ve plandaki 3D süresinden tahmin çıkarılıyor. Kararlar: `TEK_OTURUM`, `COK_OTURUM` (Drive önbelleğiyle devam) ya da `GERCEKCI_DEGIL`. Ölçüm yoksa tahmin verilmiyor. |
| Colab notebook'u yalnız tek bir 3D sahne render ediyordu | Notebook 3 hücreye indi. 2. hücre `VIDEO_TURU` ve `KONU` alıyor; planla → kapasite → render → kurgu adımlarını depodaki hattan çağırıyor. 3. hücre süre ve çözünürlüğü denetleyip MP4'ü indiriyor. |

## Ölçümler (bu ortam: 2 çekirdek CPU, GPU yok)

Pilot Otlukbeli Shorts planındaki 7 adet 3D çekim (toplam 23 sn) `cpu_onizleme` + 1080x1920 ölçekleme ile 275 sn'de render edildi; çekim başına 30–48 sn.

45 sn'lik bir Shorts'ta 3D payı yaklaşık %35 (≈16 sn). Buna göre CPU'da 3D bölüm ≈3–4 dk tutar. Harita, 2.5D, TTS ve kurgu süresi buna eklenir ve bu ortamda ölçülemedi.

GPU final kare süresi bu ortamda ölçülemedi (GPU yok). Colab'da 2. hücre bu süreyi otomatik ölçer ve tahmini yazar.

## 15 dk belgesel kapasitesi (formül; kare süresi T4'te ölçülecek)

- 3D payı en çok %15 (`uzun.yaml`): ≈135 sn → 3240 kare. Yaklaşık 20 çekim × kurulum.
- T4 Cycles 1920x1080 kare süresi 3 sn ise ≈2,7 saat; 6 sn ise ≈5,4 saat. Üstüne 3D dışı işler için ≈45 dk eklenir.
- Ücretsiz Colab oturumu pratikte ≈3 saat. Bu yüzden belgesel büyük olasılıkla 2 ya da daha çok oturum gerektirir.
- Çok oturumda çalışmak için `DRIVE_ONBELLEK = True` gerekir. `MOTOR_ONBELLEK` Drive'a yazıldığı için bitmiş çekimler yeniden render edilmez.
- Kapasite kararı `COK_OTURUM` çıkarsa `URETIM_ONAYI = True` ile bilerek başlatılır.
