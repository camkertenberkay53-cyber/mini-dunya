# Bilgi Topu 1. bölüm devir dosyası (29 Aralık 2026)

Bölüm: "Güneş 30 gün doğmadı". Hedef 7 dakika, yaklaşık 100 plan. Kanal adı önerisi Sıfır Saniye (kullanıcı henüz onaylamadı).
Ayrım kuralları: `bilgi_topu/AYRIM.md`. Tam metin ve sahneler: Claude dokümanı "Yeni kanal: kimlik ve ilk bölüm" (https://claude.ai/artifact/7qkAX3Uq9aFBWSp3BCttA6).

## Kullanıcının kuralları
- "Olsaydı" denmez, olay yaşanıyormuş gibi gösterilir. Sesi kapalıyken anlaşılmalı.
- Kalite baştan sona en üstte. Kayık ve köprü manzarası ağırlıkta olmaz.
- Boş üretim yok; Claude kullanım hakkı az, az ekran görüntüsü ve toplu iş.
- Kare üretiminde 1K ya da 2K, hangisinde hak varsa.

## Biten
- Flow projesi "BILGI TOPU - 01 Gunes 30 gun" (951a6442-3d9f-44fe-9f2e-d5cd9a09d6a1). En yeni üstte, gönderim sırasının tersi.
- `gunes_kareler.json`: 85 karenin istemi ve klip hareketi. 101-609 2K, 610-808 1K.
- Düzeltilmiş hâli kullanılacaklar (eskisi kullanılmaz): 212, 303, 307, 308, 403, 412, 602, 603, 707, 708, 802, 806. En yeni sürüm geçerli.
- Fazlalık: 411, 606, 607 iki kez var; 2K olanı kullanılır.
- On büyük kare: uzay, İstiklal, tren, sera, Sahra kervanı, Amazon, metro, pencere, donmuş Haliç, 31. gün.
- Üç hazır klip (Veo 3.1 Lite, 720p, 8 sn): ışığın sönmesi (tamamı), kar (ilk 4,5 sn), buzun kapanması (yeni olanı; dikenli olan kullanılmaz). 11 Flow kredisi kaldı.

## Sıradaki
1. Kareler Flow'dan indirilir, Drive `BILGI_TOPU/01_GUNES_30_GUN` içine konur (köke değil). Ad: `BT_GUNES_<kimlik>.jpg`.
2. Ses: aşağıdaki metin, sonra süre ölçümü.
3. Kullanıcı RunPod'a bakiye yükler (öneri 15 dolar; 29 Aralık'ta 1,32 dolardı).
4. Makine adı `bilgi-topu-1`. Önce üç deneme: İstiklal, Haliç yürüyüşü, tren. LTX-2.5, 1920x1088, 121 kare, `colab/ltx_kart.sh` kurulumu. Son kare için ikinci `--image yol 120 1.0` denenir (doğrulanmadı).
5. İyiyse kalanı toplu; `hareket` alanı istemdir, başına "Locked-off or very slow camera, real footage." eklenir. Beş kareyle denetim. Makine silinir.
6. Bilgi ekranı, sayaç, gerçek ses kayıtları, kurgu, izleme onayı.

## Anlatım metni
1. Güneş söndü.
2. Aslında sekiz dakika önce sönmüştü. Son ışığı yeni bitti.
3. Şu parlak nokta Venüs. Kendi ışığı yok. Üç dakika sonra o da sönecek.
4. Hava hemen soğumadı. Toprak, beton ve deniz dünün sıcağını geri veriyor.
5. Bitkiler artık oksijen üretmiyor. Ama havadaki oksijen binlerce yıl yeter. Tehlike nefes değil, soğuk.
6. Kıyıda sıfırın altı. İç bölgelerde fark daha büyük. Onları ısıtacak deniz yok.
7. Bazı bitkiler uykuya geçti. Haftalarca, belki aylarca dayanabilirler.
8. Haliç sığ. Isısı çabuk bitti. Boğaz ise derin. Ve hiç durmuyor.
9. Sahra'da don var.
10. Amazon'un ağaçları dona dayanıklı değil.
11. Işık, ısı, su. Hepsi aynı kabloya bağlı.
12. Bir tek deniz direniyor. İçinde hâlâ eski Güneş'in ısısı var.
13. Işık geri geldi. Sıcak gelmedi. Kar, ışığın çoğunu uzaya geri gönderiyor.

## 29 Aralık akşam durumu
- Kullanıcı: belgesel değil felaket filmi; kesintisiz 15–20 sn sahneler, kaçan insanlar, kaos. PC kapalıyken üretim durmaz.
- Makine `bilgi-topu-2` (RTX 5090, 1,41 $/saat) `gece_plan_v2.json` ile çekiyor: ışığın sönmesi/kar/buz (ilk+son kare), 10 kaos sahnesi (2x10 sn zincir, `onceki`), 50 uzun plan. 19:20'de çekim biter, `kurgu.py` filmi kurar.
- Colab hücresi klipleri ve `BT_GUNES_FILM_v1_*.mp4` dosyalarını Drive `BILGI_TOPU/01_GUNES_30_GUN/klipler` içine taşır. Film alınınca makine silinir, en geç 21:30.
- Filmde seslendirme ve müzik YOK: metin onayı yok, cümleler ekran yazısı. Klip sesi LTX üretimi, gerçek kayıt değil.
- Sorun notu: `u_istiklal` sonunda uydurma tabela.

## 29 Aralık 21:15: ilk kurgu hazır
- Film Drive `BILGI_TOPU/01_GUNES_30_GUN/BT_GUNES_FILM_v1_1080p.mp4` (11:56, 82 plan), 720p kopyası ve `_harita.txt` (dakika → plan). 112 klip `klipler/` içinde.
- Kontrolde bulunan: `u_601` (8:18) ışıklar sönmüyor, `u_804` (11:02) sonunda ışık artacağına kararıyor, `u_401` (3:44) kar yoğunlaşmıyor, güneş resmi pencereden pencereye değişiyor (`u_708` yüzlü). Sessiz yer: 0:17, 3:37, 4:40.
- Eksik: seslendirme (metin onayı), müzik. Makine kurgudan önce silindi, neden `isci.py` `bitis` hatası, düzeltildi. Kurgu Colab'da `hucre_film.py`, kontrol `hucre_sayfa.py`; 2 işlemcide 36 dk.

## 29 Aralık 23:00: sürüm 2 çekiliyor
- Kullanıcı isteği: iç içe geçen insan/araç ve titreyen el yok, daha uzun film, en az 3 adet 30–40 sn kesintisiz sahne, iki kişilik diyalog, seslendirme, daha bilimsel, merak. Metin 22:14'te onaylandı (`metin_v2.json`), değiştirilmez.
- Makine `bilgi-topu-3` (L40S, 1,11 $/saat). Planlar: `v2b_planlar.json`, `ek_plan`, `ek2_plan`, `ek3_plan`, `muzik_plan`. Bitiş listesi `gerekli.json`.
- Kurgu `kurgu_v2.py` (anlatıcı+diyalog+müzik+ortam), gözetimsiz bitiriş `hucre_v2.py` (Colab Untitled4). Sesler Drive `01_GUNES_30_GUN/sesler`. Yazıya dökme denetimi: 45 replikten 43'ü birebir, `d3a` "uyut" duyuldu, `n17` yalnız rakam farkı.
- Filmden çıkan: `u_204`, `k_kopru` ilk 4,5 sn, `k_market`, `k_otoyol` ilk yarı, `101`, `107`, `u_401`, `u_601`, `u_604`, `u_708`, `u_804`, `u_metro`, `u_pencere`, `109`.
- 30 Aralık 00:28 kullanıcı: `k_kamyon` (adamlar garip düşüyor, eller hızlı) ve `k_cati` (koşarken aniden duruyorlar) kötü → çıkarıldı, `k_trafo` da; yerlerine sabit kameralı `n_kuyruk`, `n_cati`, `n_trafo`. Arabanın içinden geçilen sahne: 1:08 `u_204` ve 1:15 `k_kopru`, çıkarıldı.
- 30 Aralık 00:40 kullanıcı 1:21 karesiyle doğruladı: arabanın içinden geçilen sahne `k_kopru`. `k_kopru_b` de tamamen çıkarıldı.

## 30 Aralık 02:07: sürüm 2 kurguda
- 00:42 kullanıcı: bu gece onay sorma, sabaha film bitsin, her sahneyi denetle, gerekirse yeniden çek, RunPod bakiyesi bitene kadar serbest, topluma ders veren akıcı bilim kurgu.
- Gece eklenen 7 cümle (n22, n27, n25, n28, n23, n24, n26) bu izinle seslendirildi; kullanıcı henüz okumadı.
- Çekilen her klip kare şeridinden denetlendi. Yeniden çekilen: `n_cati` (bina siste yok oluyordu) → `n_cati2`; `n_kuyruk` (herkes aynı anda adım atıyordu) → `n_kuyruk2`. Açılış `102` (kalabalık meydan) → `n_acilis` (güneşli Boğaz). Kısaltılan: `n_catlak`, `n_trafo`, `u_tren`.
- Final: aile kahvaltısı (`n_son`), güneş titreyip söner, ses kesilir, "Sırada ne değişsin?".
- Makine `bilgi-topu-3` silindi. Bakiye 0,61 $.
- Hiçbir şey yayınlanmadı; yayın kullanıcı "tamam" demeden olmaz.

## 30 Aralık 04:05: sürüm 2 bitti
- İzlenecek film: Drive `BILGI_TOPU/01_GUNES_30_GUN/BT_GUNES_FILM_v2_3_1080p.mp4` (12:38, 82 plan, −15,2 LUFS). `_720p` kopyası ve `_harita.txt` (dakika → plan) yanında.
- `v2` ve `v2_2` ara sürüm, kullanılmaz: `v2`'de metro cümlesi (n14) Sahra'ya kaymıştı, ikisinde de ortam sesi sona doğru 2,5 sn geriden geliyordu.
- Kodlanmış parçalar Drive `parcalar/` içinde; `/content/depo`'ya kopyalanırsa kurgu 3 dakikada biter (yalnız değişen plan yeniden kodlanır).
- Sıradaki: kullanıcı izler. Tamam derse başlık, kapak, kanal adı. Yayın onaysız yapılmaz.

## 30 Aralık 09:30: sürüm 3 hazırlığı (kullanıcı v2_3'ü izledi, "onun dışında güzel")
- Düzeltilecek: final titremesi (kodda düzeldi, tek yavaş sönme), 4 diyalogda dudak (`d_dam`, `d_vapur`, `d_mum`, `d_safak` yeniden), balkon korkuluğu, `o_yuruyus` tramvayı (6:58), ara sıra saydam bilgi ekranı (`ekranlar_gunes.json`, 7 ekran), 45–60 sn sahneler.
- Yeni kareler Flow'da (en üst beş): sokak (tramvaysız), şafak, metro, vapur, balkon. Yüzler aynı, ağızlar açıkta.
- Motor: GitHub `ortak-motor` dalı. Kartta sınanmadı; Colab GPU hakkı dolu, RunPod bakiyesi 0,61 $. Kullanıcı tutarı onaylamadan kart açılmaz.
