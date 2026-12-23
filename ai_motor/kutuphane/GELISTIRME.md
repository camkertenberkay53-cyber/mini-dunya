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
