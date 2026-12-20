# Faz-77b — PLANLA kilidi: "0 ayrı 3D cümle", Gemini geçici hataları, kaldığı yerden devam

## Gerçek hata (Colab T4, Otlukbeli Shorts)

PLANLA 278 sn sonra `0 ayrı 3D cümle; Shorts en az 3 ayrı 3D cümle ister` ile düştü.

**Kök neden:** Eski Godot oyuncu kütüphanesi Colab'da yok. Bu kütüphane `MOTOR_ONBELLEK/takim/*.json`, `karakter3`,
`ekipman` ve `insan` glb'lerinden oluşur; CI'da Actions önbelleğinden gelir.

1. `rol_katalogu()` → boş → istem Gemini'ye *"bu konu için oyuncuya dönüşebilen rol yok — '3d' niyeti KULLANMA"* dedi.
2. Gemini 3D cümle yazmadı → senaryo kapısı `0 ayrı 3D cümle`.
3. 3D cümle olsaydı bile `planlayici.cekim_kur` oyuncu seçemiyor, korunan `plan_denetim` de `ortam`/`kamera` yok
   diye reddediyordu.

3D çekimler Faz-76'dan beri sahne3d (Blender: set + zamanlı aksiyon) ile render edildiği için eski oyuncular render'da
zaten kullanılmıyor. Kapı, render'ın gerçekte kullanmadığı bir kütüphaneye bağlı kalmıştı.

## Düzeltme

### 3D planlama modu (`motor/sahne3d/yonlendirme.py: plan_modu`)

- **sahne3d:** eski oyuncu kütüphanesi boşsa otomatik seçilir (Colab). `MINI_DUNYA_3D_PLAN=sahne3d` ile zorlanır.
- **eski:** kütüphane varsa seçilir (CI / yerel). Davranış bayt bayt aynı kalır.

sahne3d modunda değişen yerler:

- **İstem:** 3D sahne kataloğu verilir: setler, zamanlı aksiyonlar, kamera türleri. Hedef karışım 3d ≈%60'tır.
  - 3–5 ayrı 3D sahne (`sahne3d.sahne` = A–E) kurulur.
  - Her sahne için set, aksiyon, mekân, kamera ve hareket tanımlanır.
- **Senaryo kapısı (`senaryo_denetle`):** rol/oyuncu kapısı yerine `sahne3d_hatalari` çalışır.
  - Set ve aksiyon önce niyetten, sonra cümle metninden, sonra konudan çözülür. Çözülemezse dürüst hata verilir.
  - 3–5 ayrı sahne zorunludur.
  - Ölçülen seslendirme çizelgesinde '3d' cümlelerinin görüntü toplamı **en az 25 sn** olmalıdır (`EN_AZ_3D_SN`).
  - Fotoğraf (gorsel25d) ve harita 3D sayılmaz.
  - Mevcut "en az 3 ayrı 3D cümle" ve mesafe çeşitliliği eşikleri gevşetilmedi.
- **Planlayıcı (`planlayici.sahne3d_cekim_kur`):** 3D çekim oyuncusuz kurulur.
  - Ortam (arazi/ışık) gerçektir; ışık sahne içinde tutarlıdır.
  - Kamera `kurallar/kamera.yaml` türlerinden kurulur: `plan` = mesafe, `bas`/`son` çekime özgüdür.
  - Aynı sahnede aynı kamera türü tekrarlanmaz.
  - Korunan `plan_denetim` ve `kaos/` değişmedi. Çeşitlilik ve uyum kapıları aynen çalışır; uyum, sahne3d çekiminde
    set, mesafe ve aksiyonu denetler.
- **Yönlendirme:** çekimin `sahne3d` set ve aksiyonu, anahtar kelime tahmininden önce gelir.
- **Şemalar:** senaryo niyeti ve çekim planına isteğe bağlı `sahne3d` nesnesi eklendi.

### Gemini geçici hataları (`URETIM_TEKRAR_PROFILI`, yalnız `otonom_uret.gemini`)

| Hata | Davranış |
|---|---|
| 503 | Üstel 4 → 8 → 16 sn bekleme (en çok 3 tekrar), sonra tek atışlık yedek model |
| 429 (dakika sınırı) | 5 → 10 → 20 sn bekleme (en çok 3 tekrar); günlük kota (`PerDay`) anında durur |
| Zaman aşımı / ağ | En çok 3 tekrar |
| Retry-After | Uyulur; tek bekleme tavanı 30 sn |

Sınıf varsayılanları değişmedi; canlı dry-run ve diğer çağıranlar eski davranıştadır.

Gemini yine başarısız olursa ya da senaryo kapısı 3 denemede tükenirse **yerel şablon senaryo** kullanılır
(`pilotlar/<konu>/yedek_senaryo_shorts.json`).

- Şablon AYNI kapılardan geçmek zorundadır ve raporda `kaynak: yerel_sablon` olarak görünür.
- Şablon yoksa ya da kapıdan geçmezse dürüst hata verilir.
- Bütçe kilidi (`ButceKilidiAsildi`) ve yetki hatası şablona düşürülmez.
- Görsel sorgusu da aynı şablonun sorgu listesiyle yedeklenir.
- Otlukbeli şablonu:
  - 10 cümle, ≈44,6 sn (piper ölçümü).
  - 7 '3d' cümle, 5 sahne, ≈31,6 sn 3D.
  - 3 tarihî görsel.
  - Yalnız pilotun doğrulanmış C1–C6 kartlarına dayanır.

### Kaldığı yerden devam (`<iş kökü>/_devam/`)

PLANLA şunları önbelleğe yazar:

- araştırma havuzu;
- görsel sorguları ve indirilen, doğrulanmış görseller;
- plan kapısından geçmiş Shorts senaryosu.

Hata sonrası ADIM 2 yeniden çalıştırıldığında bunlar yeniden indirilmez ya da üretilmez; Gemini çağrılmaz. Render
çekimleri zaten `MOTOR_ONBELLEK`'ten devam eder.

Önbellek anahtarı konu, mod, görsel motoru ve 3D planlama modundan oluşur; anahtar değişirse önbellek sıfırlanır.
Kapatmak için not defterinde `BASTAN = True` ya da `MINI_DUNYA_DEVAM=0` kullanılır.

### Not defteri

3 hücre korunur. ADIM 2 `MINI_DUNYA_3D_PLAN=sahne3d` ayarlar ve `BASTAN` bayrağını içerir. Hata sonrası kod
değiştirmek, dal değiştirmek ya da elle adım gerekmez: hücre yeniden çalıştırılır.

## Değişmeyenler

- YouTube yayın kilidi.
- 300 TL haftalık bütçe kilidi ve API ücret korumaları.
- Cycles T4 hız, denoiser ve ışık ayarları.
- `plan_denetim.py` ve `kaos/`.
- Ücretli yeni servis eklenmedi.
