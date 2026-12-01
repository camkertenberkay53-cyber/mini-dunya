# Faz-77c — Uzun final render dayanıklılığı

## Olay

Colab T4'te ilk gerçek Shorts üretiminde S5 sahnesi yaklaşık 49 dk render edildi. Son ilerleme satırı 118/119 kareyi
gösteriyordu. Ardından `S5: HATA sahne yönetmeni final render başarısız (sessiz geri düşüş yok)` mesajı geldi ve
çıkış kodu 1 oldu.

## Kod incelemesi: kök neden

Bu mesajı `yonlendirme.render_et` üretir. `render_blender.calistir` sonucu `TAMAM` olmadığında yazılır ve iki yoldan
biri olabilir:

- **(a) HATA:** Blender çıkış kodu ≠ 0 ya da `rapor.json` yok. Son karede ya da çıkışta CUDA/OptiX/sürücü çökmesi
  bu yola düşer.
- **(b) QA_RED:** 119 kare bittikten sonra çalışan kare başına QA kurallarından biri ihlal edildi. Bunlar parlaklık,
  kontrast, kırpılma, ters ışık, kadraj ve mesafe kurallarıdır.

Zaman aşımı değildi: 3600 sn henüz dolmamıştı ve `TimeoutExpired` olsaydı başka bir hata görülürdü. "118/119"
15 sn'de bir basılan son ilerleme satırıdır; hata 119. kare biterken ya da bittikten sonra oluştu. İki yoldan
hangisinin gerçekleştiği, ayrıntılar mesajdan atıldığı için Colab çıktısında görünmüyordu.

Gerçek ayrıntı Colab'daki önbellek klasöründedir:

```
<MOTOR_ONBELLEK>/sahne3d/<konu>/S5_<set>_<aksiyon>_<tohum>_final/
```

- `sonuc.json` varsa sonuç QA_RED'dir; `qa.hatalar` alanına bakılır.
- Yoksa sonuç HATA'dır; `blender.log` dosyasının sonuna bakılır.

Hangisi olursa olsun 49 dakikanın kaybolmasına yol açan yapısal kusurlar şunlardı:

1. `calistir()` her başlangıçta çıktı klasörünü `shutil.rmtree` ile siliyordu. Bitmiş 118 kare yeniden denemede
   yok ediliyordu ve kare bazlı devam yoktu.
2. Kare ölçümleri yalnız sonda `rapor.json`'a yazılıyordu. Çıkış kodu ≠ 0 ise tüm kareler ve rapor varken bile
   HATA sayılıyordu. Blender'ın GPU ile çıkışta çökmesi bilinen bir durumdur.
3. QA, 119 kare bittikten SONRA çalışıyordu. Kural ihlali ilk karede de görülebilecekken 49 dk bekleniyordu.
   Geometri kuralları render gerektirmez.
4. Yeniden deneme ya da güvenli mod yoktu. Takılma bekçisi de yoktu; zaman aşımı sabit 3600 sn idi (119 kare ×
   ~25 sn ≈ 50 dk + kurulum, sınırda).
5. Hata mesajı yalnız "başarısız" diyordu; aşama, sınıf, QA hataları ve son satırlar kayboluyordu.
   `parca_render` ilk hatada duruyor, kalan çekimler render edilmiyordu.
6. `DRIVE_ONBELLEK = False` varsayılanı yüzünden kareler `/content/onbellek`'te tutuluyordu; oturum kapanınca
   kayboluyordu.

## Düzeltme (motor korunarak)

- **Kare bazlı checkpoint** (`blender_sahne.py`):
  - Her kare önce `yaziliyor_NNNN.png` adıyla yazılır, sonra `os.replace` ile `kare_NNNN.png` olur, ardından
    `kare_NNNN.json` (ölçüm + süre) atomik olarak yazılır.
  - İkisi de varsa kare bitmiş sayılır ve render edilmez.
  - İş imzası (tarif/profil/kareler/varlıklar) aynı kaldıkça klasör silinmez. İş değişirse temizlenir.
- **Çıkış çökmesi:** `rapor.json` ve tüm kareler varsa çıkış kodu ne olursa olsun TAMAM sayılır; durum uyarı
  olarak yazılır.
- **Kontrollü yeniden deneme:** final profilinde en çok 3 deneme yapılır ve her deneme bitmiş kareleri atlar.
  - Hata sınıfı Blender çıktısından çıkarılır: `cuda`, `optix`, `gpu_bellek`, `cokme`, `takilma`,
    `kurtarilamaz`, `kurulum`. Durum satırları (`[MD] OPTIX: Tesla T4`) hata sayılmaz.
  - 2. deneme güvenli modda çalışır: CUDA aygıtı, OIDN gürültü giderici, kalıcı veri kapalı.
  - Son deneme ve GPU belleği hatasında doku sınırı 2048 ve karo 1024 eklenir.
  - Her denemede motor yine Cycles GPU final'dir. CPU'ya ya da EEVEE'ye sessiz düşüş yoktur ve QA aynıdır.
  - Betik/girdi hataları tekrar edilmez.
- **Erken QA (`KareGozcusu`):**
  - Blender render'dan önce tüm karelerin geometrisini ölçüp `olcum.json`'a yazar. Geometri kuralları burada
    uygulanır.
  - Her yeni kareye görüntü kuralları uygulanır.
  - İhlalde render ilk kanıtta durur. Kurallar ve eşikler değişmedi: `qa3d` içindeki ortak
    `kare_geometri_hatalari` ve `kare_goruntu_hatalari` fonksiyonları kullanılır.
- **Takılma bekçisi:** 900 sn yeni kare gelmezse süreç durdurulur (ilk kare için 1800 sn); kareler kalır.
  Üst sınır kare sayısıyla ölçeklenir: `1800 + 90 × kare`.
- **Gerçek neden mesajda görünür:** durum, aşama, sınıf, kaç karenin bittiği, deneme sayısı, QA hataları, son
  satırlar ve klasör. `parca_render` tüm çekimleri dener ve sonda raporlar.
- **Oturum kapanması:** `DRIVE_ONBELLEK = True` varsayılandır; kareler Drive'a yazılır. Başarılı çekimden sonra
  checkpoint PNG'leri silinir (Drive kotası); `final.mp4` ve rapor kalır.
- **T4 hız:** Görüntü kalitesine dokunmayan ayarlar eklendi: kalıcı veri (persistent data), kostikler kapalı,
  `volume_step_rate` 2, `volume_max_steps` 256, doku sınırı 4096. Örnek (32), adaptif eşik (0.05), sekmeler,
  OptiX denoiser, motion blur ve 1080x1920 değişmedi.

## Kapasite notu

T4'te ~25 sn/kare ile 45 sn'lik bir Shorts (~1080 kare, 2.5D çekimler de sahne3d'ye yönlendiriliyor) yaklaşık
7,5 GPU saati tutar. Hız ayarlarının T4'teki gerçek kazancı ölçülmedi; burada GPU yoktur.

Kaliteden ödün vermeden büyük kazanç sağlanamaz. Çözünürlük ölçeği ya da örnek sayısının düşürülmesi kalite kararıdır
ve kullanıcı onayı gerektirir.
