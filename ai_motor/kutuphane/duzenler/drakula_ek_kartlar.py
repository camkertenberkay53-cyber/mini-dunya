"""Drakula v2: v1'de yazısız geçen sahnelere sonradan basılan bilgi animasyonları (28 Aralık, kullanıcı isteği). Film ve ses aynı kalır; colab/kart_ustu.py basar.
Satır: ilk sahne[>son sahne] | kart. teke_* (2,4 sn) ve susan_asker bilerek boş."""
import json, os
Z = lambda ad, *a, **k: dict(tur="zincir", ad=ad, adim=[x.split("|") for x in a], **k)
C = lambda ad, alt: dict(tur="canli", ad=ad, alt=alt)
N = lambda ad, say, *s, **k: dict(tur="sayac", ad=ad, say=say, satir=list(s), **k)
S = lambda ad, bas, an, *s, **k: dict(tur="saat", ad=ad, bas=bas, an=an, satir=list(s), **k)
E = [
 ("sonen_ates", S("Gecenin saati", 0, .4, "Güneş batalı üç saat", "Yılın en kısa geceleri")),
 ("orman_atli", Z("Vlad'ın planı", "Orman|sessizce bekle", "Ordugâh|karanlıkta gir", "Otağ|padişaha ulaş", vurgu=2, en=1150)),
 ("nefes_buhari", dict(tur="ordu", ad="Güçler", ordular=[["Eflak atlıları", "7 - 10 bin", 7, 10, 1], ["Osmanlı ordusu", "40 - 150 bin", 40, 150, 0]])),
 ("vlad_siluet>pelerin", Z("Drakula adı nereden geliyor?", "Dracul|babasının lakabı: Ejderha", "Drăculea|Ejderha'nın oğlu", "Dracula|1897'de roman kahramanı", hiz=2.6)),
 ("edirne_saray", C("Edirne Sarayı", "İstanbul'un fethine kadar Osmanlı'nın başkenti")),
 ("saray_avlu", C("Rehin prensler", "Sarayda eğitim gördükleri anlatılır")),
 ("vlad_ayrilis>iki_yol", Z("Vlad'ın yolu", "1442|rehin verildi", "1448|ilk kez tahtta, iki ay", "1456|yeniden voyvoda", hiz=2.6, en=1350)),
 ("sinir_koy", N("Tuna", 2850, "kilometreye yakın uzunluk", "Avrupa'nın en uzun ikinci nehri")),
 ("ulak", Z("Cevapsız çağrı", "İstanbul|kuş uçuşu 500 km kadar", "Tuna|sınır", "Târgovişte|Eflak'ın başkenti", hiz=2.2, en=1250)),
 ("kale_kapi", C("Yergöğü", "Bugün Romanya'da: Giurgiu")),
 ("buz_atli", C("Buzdan yol", "Donan nehirde gemiye gerek yok")),
 ("mektup_yaz", C("11 Şubat 1462", "Yergöğü'nden Macar kralına yazılan mektup")),
 ("divan", Z("Savaşa giden yol", "Haraç|kesildi", "Elçiler|dönmedi", "Köyler|yakıldı", "Sefer|kararı", vurgu=3, hiz=2.4)),
 ("ordu_kol>ordu_genis", Z("Yürüyen ordu", "Yeniçeri|yaya, tüfek ve ok", "Sipahi|tımarlı atlı", "Akıncı|öncü atlı", "Topçu|ağır silahlar", hiz=3.)),
 ("eflak_koylu>coban", Z("Vlad'ın askerleri", "Köylü|tarlasından geldi", "Çoban|sürüsünü bıraktı", "Boyar|atlı soylu", hiz=2.6, en=1150)),
 ("siper_kaz", C("Kıyı başı", "Önce hendek, sonra kalkan ve mızrak")),
 ("eflak_hucum", N("Kıyıdaki kayıp", 250, "yeniçeri düştü", "Orada savaşan Mihailović'in anlatımı")),
 ("top_ates", C("Toplar", "Eflak atlılarını kıyıdan uzaklaştırdı")),
 ("bos_yol", Z("Başkente yürüyüş", "Tuna|geçildi", "Boş köyler|kimse yok", "Târgovişte|kuş uçuşu 140 km kadar", hiz=2.2, en=1250)),
 ("yanik_tarla", Z("Yanık toprak", "Köyler|boşaltıldı", "Tarlalar|yakıldı", "Kuyular|zehirlendi", hiz=1.9, en=1100)),
 ("sicak_yuruyus", C("Haziran sıcağı", "Zırhın altında, susuz günler")),
 ("hendek_kazik>ota_kurulus", Z("Ordugâh kuruluyor", "Hendek|çepeçevre", "Kazık|atlıya karşı", "Develer|canlı duvar", "Otağ|tam ortada", vurgu=3, hiz=2.8)),
 ("kilik", C("Vlad Türkçe biliyordu", "Rehin yıllarından kalan bir silah")),
 ("golge_yuruyus>vlad_bakar", Z("Casus mu, efsane mi?", "Kılık|Osmanlı kıyafeti", "Ordugâh|gündüz gözüyle", "Otağ|yerini öğrenmek", hiz=2.6, en=1200)),
 ("yeniceri_nobet", C("Kapıkulu", "Doğrudan padişaha bağlı askerler")),
 ("cadir_arasi", S("Baskın", .15, .4, "Gün batımından üç saat sonra", "Şafağa daha saatler var")),
 ("uyanan_asker", C("İlk dakikalar", "Karanlık, boru sesi, kargaşa")),
 ("buyuk_cadir", C("Büyük çadır", "Önünde nöbetçiler var. Peki kimin?")),
 ("vlad_saskin", C("Kaybedilen dakikalar", "Yeniçeriler toparlanıyor")),
 ("ota_koruma", C("Otağ-ı hümayun", "Çevresindeki halka kırılmadı")),
 ("ikinci_kol", C("İkinci kol", "Plana göre öbür yandan vuracaktı")),
 ("vlad_bakis", C("Yeni hedef", "Ordugâhtan çıkabilmek")),
 ("ormana_cekilis", S("Gecenin sonu", .4, 1., "Çarpışma sabaha kadar sürdü", "Vlad ormana çekildi")),
 ("fatih_safak", C("Fatih Sultan Mehmed", "Hayatta ve ordusunun başında")),
 ("sabah_ordugah>yeniceri_yuz", Z("Ordu neden dağılmadı?", "Yasak|çadırdan çıkılmayacak", "Saf|otağın çevresinde", "Sabır|gün ağarana kadar", hiz=2.6)),
 ("sisli_yol", N("Kurbanlar", 20000, "Halkokondil'in verdiği sayı", "Abartılı olabilir")),
 ("hamza_sancak", C("Hamza Bey", "Görüşmeye gitmişti, geri dönemedi")),
 ("kaftan", Z("İkinci yol", "Kılıç|yıpratır", "Barış|teklif edilir", "Radu|yeni voyvoda", vurgu=2, hiz=2., en=1100)),
 ("radu_yakin", N("Radu", 20, "yıla yakın Osmanlı'nın yanında", "Şimdi sıra onda")),
 ("vlad_dag", C("Yalnız voyvoda", "Boyarlar birer birer Radu'ya geçti")),
 ("bos_kale", C("Efsane", "Vampir hikâyesi tarihten değil, romandan gelir")),
 ("gece_son", Z("Bir gecenin özeti", "Yanlış çadır|hedef şaştı", "Dakikalar|saf kuruldu", "Şafak|baskın bitti", hiz=2.2, en=1200)),
 ("otag_isik", N("Fatih Sultan Mehmed", 19, "yıl daha hüküm sürdü", "1462 - 1481")),
]
if __name__ == "__main__":
    B = os.path.dirname(os.path.abspath(__file__)); P = json.load(open(B + "/drakula_kurgu2.json")); X = [m for v in P.values() for m in v.split()]; bos = {m.split(":")[0] for m in X if m[:2] not in ("H:", "K:") and "+" not in m}; kul = set()
    for a, _ in E: s = a.split(">"); assert set(s) <= bos, s; kul |= set(s)
    json.dump([dict(sahne=a.split(">")[0], son=a.split(">")[-1], kart=k) for a, k in E], open(B + "/drakula_ek_kartlar.json", "w"), ensure_ascii=False, indent=1); print(len(E), "kart · yazısız kalan:", bos - kul)
