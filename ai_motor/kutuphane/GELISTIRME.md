# Kütüphane geliştirme planı

Durum: bütün kartlar taslak, kütüphane üretime bağlı değil. Otlukbeli yayınlanınca sırayla:

1. **Bağlama:** Senarist (`yonetmen.py`) savaş adını seçer; ordu, kişi, araç, silah, mekân ve gökyüzü `kutuphane.istem()` üzerinden gelir. Uymayan seçim reddedilir.
2. **Kare kontrolü:** `kare_hakem.py` her kareyi ilgili kartla karşılaştırır (kıyafet, silah, bayrak, çağ).
3. **Karakter yüzleri:** Her kişi için onaylı bir referans seti (önden, yandan, yarım boy; genç/yaşlı). Aynı yüz her filmde kullanılır. Seti kullanıcı onaylar.
4. **Karakter sesleri:** Her ana kişiye sabit ses. Konuşmalar kaynaklı sözden ya da açıkça "canlandırma" etiketiyle.
5. **Kaynak doğrulama:** Her kart, filminden önce müze, minyatür ve akademik kaynakla doğrulanır; `durum: doğrulandı` + kaynak adresi yazılır.
6. **Model eğitimi (LoRA):** Osmanlı klasik dönem ilk; lisansı uygun görsellerle.
7. **Eksik savaş ve ordular:** `python kutuphane.py denetle` ve `osmanli_rakipleri.json` içindeki `yapilacak` alanı.
8. **Ses katmanı:** Döneme göre silah, at, kalabalık ve müzik (mehter 1453'te var, tank sesi yok).
9. **Bayrak ve arma katmanı:** Yıla göre sancak; yanlış haç/hilal ve modern bayrak engeli.
10. **Hata defteri:** Her filmde bulunan hata karta "kaçın" olarak eklenir; aynı hata ikinci kez yapılmaz.

Sınır: Atatürk ve yakın tarih kişileri yapay yüzle ya da uydurma sözle canlandırılmaz. Peygamber ve sahabe tasvir edilmez.

## 23 Aralık: dış öneri incelemesinden alınanlar (ChatGPT listesi)

Otlukbeli yayınlandıktan sonra, bu sırayla:
1. **Üretim manifestosu:** Film başına tek JSON; her sahnenin durumu (kare/video/ses/onay), sürüm sayısı, istem, tohum, model sürümü, kaynak kare, elle kurgu kaydı (ör. 60_s064 = çekim1 0–43 + çekim2 42–80).
2. **Ret kuralı:** Kritik dönem hatası (yanlış silah, kıyafet, bayrak) varsa puana bakılmaz, sahne reddedilir. Ağırlıklı ortalama tek başına karar vermez.
3. **Ayrı ses katmanları:** konuşma, anlatım, müzik, efekt, ortam ayrı dosya olarak saklanır; tek ses için film baştan kurulmaz.
4. **Karakter referans seti:** ön/yan/yarım boy + kıyafet + renk paleti (karakterler.json'a bağlanır).
5. **Sahne türüne göre kamera + mercek + süre tablosu** (yonetmen.py'de kamera alanı var; mercek ve süre eklenecek).

Alınmayanlar / sonraya: yüzdelik "genel film puanı" (yanıltıcı güven), ayrı "ritim motoru" (önce izleyici tutma verisi), karmaşık kuyruk sistemi (tek makinede gereksiz).

## Kalabalık + vuruş (23 Aralık, `film2`)
- `kalabalik.py`: şaha kalkan/yuvarlanan at, düşen binici (kalkıp yaya dövüşür ya da yaralı kalır), sahipsiz at, sancak, kılıç döngüsü, vurulanın geri savrulması. `kayip` alanı düşüş oranını ayarlar.
- Vuruş/düşüş anları `<cikti>.olay.json`'a yazılır → `carpma_katmani.py` kıvılcım ve toz koyar. Kan yok (yaş sınırı).
- Sırada: aynı OLAY.json'dan kılıç/düşme seslerini `ses_katman/vurus`a yerleştirmek; Wan Fun Control ile giydirme sınavı (31 Aralık). Model kendi hareketini uydurursa kıvılcım anı kayabilir → kıvılcımı yalnız gözle doğrulanan klipte kullan.
