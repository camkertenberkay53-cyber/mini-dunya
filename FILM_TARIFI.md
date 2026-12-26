# Film tarifi: konudan yayına

Otlukbeli (24 Aralık 2026) ve Ankara 1402'de işe yarayan yol. Ankara yayınlanınca son hâline getirilecek.

## 1. Konu ve metin
1. YouTube'da konuyu izlenmeye göre sırala: hangi isim aranıyor, son aylarda ne çıkmış, rakip kapaklar nasıl? Başlığa en çok aranan ismi koy.
2. Metin 11–15 dakika. İlk 30 saniyede iki taraf ve ne kaybedilebileceği belli olur. Her bölüm bir soruyla ya da dönüşle biter.
3. Sayılar aralık olarak verilir. Tartışmalı bilgi "anlatılır", "tartışılır" diye söylenir.
4. Metni kullanıcı onaylar. Seslendirme onaydan sonra yapılır, süreler parça parça ölçülür (`anlatim_sure.json`).

## 2. Kurgu planı
1. Her metin parçasına klip, harita ya da kart yazılır (`ankara_kurgu2.json`). `kurgu2.py say` eksik ve fazla süreyi söyler.
2. Bir klip filmde bir kez görünür. Klip yavaşlatılmaz, kare dondurulmaz. Uzun sahne için son kareden devam çekimi alınır (`u` ekli klipler, `devam_ekle.sh`).
3. Haritalar dağıtılır, iki dakika arka arkaya harita olmaz.

## 3. Yüz seti
Ana kişiler için sahnelerden ÖNCE üç açılı set üretilir (`yuz_setleri.json`). Yüzün göründüğü her karede ve kapakta aynı set referans verilir.

## 4. Kareler (Flow, Nano Banana 3)
1. İstem İngilizce: önce "live-action historical epic film frame", sonra kamera yüksekliği, kim nerede, ne giyiyor, yer ve ışık. Sonuna: worn clothes, unposed, daylight, no text, no modern objects, no wide-brimmed hats.
2. Çoğu kuş bakışı ya da geniş. Yakın çekim az ve 2–3 saniye.
3. Renk ayrımı sabit: Osmanlı koyu kırmızı, karşı taraf mavi-gri. Osmanlı sancağı düz kırmızı.
4. Her karede bak: şapka, yol, direk, yazı, birleşmiş beden, fazla bacak. Hatalıysa kareyi yenile, klibe gönderme. **Kötü kareden iyi klip çıkmaz.**

## 5. Klipler (Wan 2.2, L4, tanesi yaklaşık 20 dakika)
1. Hareket istemi kısa: tek kamera hareketi, tek ana olay, "natural real-time speed, every body stays a separate solid shape".
2. En iyi sonuç: ilerleyen atlılar, yürüyen sıra, toz, bayrak. En riskli: göğüs göğüse kalabalık, düşen at, yakından kılıç.
3. Her klibin kontrol sayfasına bakılır. Bozuksa yalnız sağlam saniyeleri kullanılır (`v44_0:4.6-8`).
4. Makine 24 saatte kapanır: ikinci hücre yeniden çalıştırılır, Drive izni verilir, sıra kaldığı yerden sürer.

## 6. Ses
1. Katmanlar: anlatım, müzik, klibe özel sahne sesi (`foley_ankara.py`), sürekli yataklar (`ses_katman.py`: görüntüden üretilmiş nal ve ordu sesi).
2. Kodla üretilen doğa sesi kullanılmaz, cızırtı gibi duyulur. Ses telefonda ve laptopta kontrol edilir.
3. Anlatım konuşurken müzik ve efekt kendiliğinden kısılır. Hedef −14 LUFS.
4. En önemli iki üç anda ses kesilir. Sessizlik, patlamadan güçlüdür.

## 7. Kontrol ve yayın
1. Bütün film baştan sona izlenir, kullanıcıya gönderilir. **Onaysız yayın yok.**
2. Kapak: iki büyük yüz + tek güçlü nesne, en çok üç dört kelime. Üç kapak, üç başlık ("Denemeler").
3. Yapay zekâ beyanı "Evet", çocuklara özel değil, video dili Türkçe.
4. İngilizce: ses (`dublaj.py`), altyazı, başlık, açıklama, kapak. Ses eklerken **Yayınla'dan sonra Güncelle'ye de basılır**, tabloda "İşleniyor" görünmeden sayfadan çıkılmaz.
5. Yayın 19:00. Bitiş ekranı bir önceki filme bağlanır. Günde bir hikâyeli Shorts (`short_hikaye.py`), ilk cümle soru.

## 8. Hata defteri
| Hata | Çare |
|---|---|
| İngilizce seste yıllar Türkçe okundu | Yıllar yazıyla verilir (`dublaj.py`) |
| Yüklenen ses kayboldu | Yayınla + Güncelle |
| Shorts 53 saniye, yavaş | 40 saniyenin altı, ilk karede olay |
| Haritalar boş ve oyun gibi | Uydu görüntüsü + arazi + birlikler + olay yazısı |
| Fragman gibi Shorts tutmadı (97 izlenme) | Fragman değil, tek hikâye |
| Atlılar askerlerin içinden geçti (ilk hamle ve ihanet haritası) | Karede iki taraf arasında geniş boş alan; harekette "nobody touches anybody"; klibin SON karesine de bakılır |
| Yaklaşık 36 klip filme girmedi | Kare kontrolü sıkı, riskli hareket önce kısa önizleme |

## 26–27 Aralık: LTX-2.5 ve FlashVSR denemesi (RTX 5090, 5 sn'lik klip)
| Yol | Ölçülen süre | 100 klip (1,41 $/saat, yükleme dahil, tekrar üretim hariç) |
|---|---|---|
| 1 Wan + SeedVR2 | (eski tahmin) | ~10,3 $ |
| 2 Wan + FlashVSR | netleştirme 70 sn | ~8 $ |
| 3 LTX 720p + FlashVSR | 62 + 106 sn | ~6,5 $ |
| 4 LTX 1080p tek başına | 99 sn | ~3,9 $ |
| **5 LTX 1080p + FlashVSR** | 99 + 106 sn | ~8 $ — en iyi görüntü; doğal hareket ve kumaş + keskin detay |

- Uzun tek çekim: 10 sn 1080p 240 sn'de, 20 sn 720p 156 sn'de çıktı; 20 sn'de sahne dağılmadı.
- LTX riski: sahneyi değiştirebiliyor (çadır sahnesinde kamera içeri girdi). Her klip gözle denetlenir, yeni filmde önce 10 kliplik parti.
- Kurulum: `colab/ltx_kart.sh` (anahtar gerekmez; `uv sync` whl.natten.org kapalı olduğu için çalışmaz). FlashVSR'ın derlenmiş hâli Drive `FILMLER/3_DENEMELER/KURULUM/flashvsr_derlenmis_py312_cu.tar.gz` (Python 3.12.3; paket listeleri içinde) → yeniden derleme.
- FlashVSR'da sürenin çoğu görüntüyü açma adımı (70 sn'nin ~50'si); FlashVSR'ın hafif açıcısı denenmedi, hız kazancı orada olabilir.
- Denetim dersi: bayrak simgesi ve yabancı nesne kontrolü KLİP aşamasında tam boyda yapılır, film kurulduktan sonra değil.
