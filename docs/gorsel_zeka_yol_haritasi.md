# Görsel Zekâ Motoru — yol haritası

Bu belge kullanıcının (kanal sahibi) ilettiği fikirleri, uygulanabilirlik değerlendirmesini ve sırayı tutar.

Temel kural: hedef yeni efekt eklemek değil, başka kanalların hazır şablonlarla taklit edemeyeceği anlatım teknolojileri geliştirmek. Bütün çizimler kodla yapılır: video başına ek maliyet yok, haftalık 650 TL bütçe korunur.

Doğruluk kuralları:
- Ölçüler matematiksel olarak doğrulanır.
- Gerçek ölçek, temsilî ve yaklaşık değerler ekranda ayrı gösterilir.
- Basitleştirilmiş modeller gerçek bir tahmin gibi sunulmaz.
- Güvenilir veri olmayan dönemde tahmin kesin gibi gösterilmez.

## Yapılanlar (PR'lar)

| Faz | Teknoloji | PR | Anahtar |
|---|---|---|---|
| 142 | Anlamsal Yönetmen (paragraf sürekliliği, gereksiz kesme denetimi) | #141 | açık |
| 143 | Güç Nehri (yüzölçümü kodla, nüfus/ekonomi/ordu yalnız kaynaklı, güven seviyeleri) | #142 | `GUC_NEHRI` |
| 144 | Ölçek Teleskobu (oranlar kodda; ÖLÇEKLİ / YAKLAŞIK / TEMSİLİ çipleri) | #143 | `OLCEK_TELESKOP` |
| 145 | Fizik simülasyonları — tsunami kesiti, deprem P/S | #144 | `FIZIK_SIM` |
| 146 | Evren Ölçek Motoru: protondan evrene 23 kaynaklı nesne, gerçek çizimler, mikro → yeryüzü → uzay yolculuğu | #145 | `OLCEK_TELESKOP` |
| 147 | Gerçek tsunami: Natural Earth deniz tabanında 2B sığ su denklemleri, saatlik varış cepheleri | #146 | `FIZIK_SIM` |
| 148 | Görünmeyen Dünya (dipol alan, manyetopoz, PREM iç yapı) | #148 | `GORUNMEZ_DUNYA` |
| 148 | Alternatif Gelecek (eksen eğikliği → güneş ışınımı / gün uzunluğu dalları) | #148 | `ALTERNATIF_GELECEK` |
| 148 | Canlı Akış (OpenFlights 2014 uçuş ağı, Natural Earth kent nüfusu — gerçek veri) | #148 | `CANLI_AKIS` |
| 148 | Çok Ölçekli panel (aynı saatte 2-4 sahne) | #148 | `COK_OLCEK_PANEL` |
| 148 | Zaman Katmanları (sabit kamera, sınır kesitleri, odak noktası sahipliği) | #148 | `ZAMAN_KATMANLARI` |
| 148 | Strateji Laboratuvarı (arazi / ordular / ikmal / kararlar; BELGELİ – VARSAYIM) | #148 | `STRATEJI_LAB` |
| 148 | Kayıp Şehir (Konstantinopolis paketi; 2.5D eğik bakış, yıl filtresi) | #148 | `KAYIP_SEHIR` |

## Bekleyenler

Sıra, etki ve uygulanabilirliğe göre verildi.

1. **Görsel Keşif Motoru** (senaryo cümlesi → görsel keşif rotası). Anlamsal Yönetmen'in üstüne kurulur. Cümlenin anlamı (ölçek, yer, süreç) bir kamera rotasına çevrilir; örnek: yüzeyden suyun altına, mikroskobik yaşama, sonra geri. Teleskop, küre, kesit ve veri sahneleri birer durak olarak kullanılır. **Etkisi: çok yüksek.**
2. **Nedensellik Motoru** (Tarih Sahnesi önceliği). Bir olayın başlangıcı, ara aşamaları ve sonuçları bir neden-sonuç grafiği olarak gösterilir: düğümler, oklar, zaman ekseni ve "kanıt" rozetleri. Her ok bir kaynak kartına bağlanır; kaynaksız bağlantı "yorum" etiketi alır. Güç Nehri'nin olay düğümleriyle birleşir.
3. **Zaman Katmanları Motoru.** Aynı coğrafyanın, örneğin İstanbul'un, yüzyıllar içindeki hâli gösterilir: historical-basemaps sınırları, OSM ve tarihî harita katmanları, kamera sabit kalırken katmanların çözülerek geçişi. Yapılar kaynaklı temsilî ikonlarla çizilir. Kayıp şehir rekonstrüksiyonu bunun alt kümesidir; Konstantinopolis surları ve limanları için yalnız belgelenmiş planlar kullanılır, "temsilî" etiketiyle.
4. **Strateji Laboratuvarı.** Ordu, ikmal hattı, arazi (ETOPO/Natural Earth kabartması) ve kararlar ayrı katmanlarda gösterilir. **BELGELİ** ve **VARSAYIM** çipleri kesin olarak ayrılır.
5. **Canlı Dünya Akış Motoru.** Küre sahnesindeki parçacık akışı gerçek veriyle beslenir: ticaret rotaları, göç, rüzgâr. Veri kaynağı CI'da indirilebilir olmalı; yoksa temsilî olarak işaretlenir.
6. **Görünmeyen Dünya Görselleştiricisi.** Fizik denklemleriyle hesaplanıp çizilir: manyetik alan (dipol alan çizgileri, IGRF katsayıları), atmosfer basıncı, elektrik akımı, Dünya'nın iç katmanları (PREM modeli). Hücre içi süreçler temsilî olur.
7. **Alternatif Gelecek Motoru.** Aynı model farklı başlangıç koşullarıyla koşturulur ve sonuçlar yan yana gösterilir (örnek: eksen eğikliği ile mevsimler, güneş ışınım denklemleri). Her kol "MODEL" etiketi taşır.
8. **Çok Ölçekli Eş Zamanlı Görüntüleme.** Ekran paneller ızgarasına bölünür: genel görünüm, yakın plan, kesit ve veri aynı saatte. Teleskop, fizik ve küre sahneleri panel olarak kullanılır.
9. **Dijital Dünya Motoru.** Atmosfer, okyanus, kara, nüfus ve iklim katmanlarından oluşan tek bir küre modeli. 5, 6 ve 8 bunun parçaları olarak birleşir.
10. **Yaşayan Diorama** (2.5D, Python + Cairo; Godot ancak gerekirse). Derinlik altyapısı 146 ve 147'den gelir.

### Fizik ve ölçek için açık iyileştirmeler
- **Kesit kamerası:** haritadaki tsunami ile kıyıya giden 1B kesit aynı ekranda.
- **P/S mekanizma paneli:** P dalgası sıkışma-genleşme, S dalgası yana salınım.
- **Zaman kontrolü:** anlatımla senkron yavaşlatma ve dondurma.
- **Ölçek yolculuğu:** çok büyük oran geçişlerinde (×10⁴ ve üstü) kataloğa ara nesneler eklemek.

## Yapılamayanlar (dürüst sınır)

- **Fotogerçekçi 3D sahneler** (ör. Dünya önünde duran adam, su altına dalan sinematik kamera): bunlar yapay zekâ çizimidir. Her video için üretmek bütçeyi ya da render süresini aşar; yerine 2.5D derinlik, paralaks, ışık ve atmosfer kullanılır.
- **Gerçek zamanlı ya da etkileşimli simülasyon:** video formatında yalnız önceden hesaplanmış zaman kontrolü mümkündür.
