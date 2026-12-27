"""Fatih ve Drakula 1462 haritaları (sefer_harita.py biçimi). taraf 0 = Osmanlı (kırmızı), 1 = Eflak (mavi), 2 = altın.
Sınırlar yaklaşık ve temsilîdir (15. yy ortası, Tuna güneyi Osmanlı, Karpat güneyi Eflak). Yerler gerçek koordinat."""
import json, os
IST, EDR, NIG, NIGK, YER, RUS, TAR, BUK, BRA, VID, SIL = [41.01, 28.97], [41.68, 26.56], [43.70, 24.90], [43.76, 24.87], [43.89, 25.97], [43.85, 25.97], [44.92, 25.46], [44.43, 26.10], [45.65, 25.61], [43.99, 22.87], [44.12, 27.26]
TUNA = [[44.62, 22.68], [43.99, 22.87], [43.80, 23.5], [43.72, 24.3], [43.70, 24.9], [43.62, 25.35], [43.87, 25.97], [44.06, 26.62], [44.12, 27.26], [44.35, 28.02], [45.2, 27.97]]
KARPAT = [[45.25, 22.9], [45.4, 24.0], [45.45, 25.3], [45.75, 26.4]]                       # Eflak'ın kuzeyi = Macar toprağının güneydoğusu
OSM = TUNA[1:10] + [[43.6, 28.5], [42.4, 27.7], [41.5, 28.6], [41.0, 28.6], [40.7, 26.4], [40.6, 24.2], [39.8, 22.6], [40.6, 20.6], [42.3, 20.6], [43.4, 21.6]]
EFL = TUNA + KARPAT[::-1]
MAC = KARPAT + [[46.9, 26.0], [47.8, 24.6], [48.4, 22.0], [48.6, 18.5], [47.6, 16.6], [46.0, 16.6], [45.2, 19.0], [44.9, 21.2]]
yer = lambda ad, p, ac, **k: dict(ad=ad, yer=p, ac=ac, **k)
kam = lambda b1, b2, u1, u2, y=(94, 88), e=(57, 50): dict(bak=[b1, b2], uzak=[u1, u2], yon=list(y), egim=list(e))
H = dict(
 uc_devlet=dict(sure=11.5, olcek="sefer", konum=dict(lat=44.4, lon=24.0, yari_km=1200), abarti=5, baslik="İki gücün arasında Eflak", alt="1450'ler · Tuna ve Karpatlar arasında", kamera=kam([44.2, 24.2], [44.5, 24.4], 1650, 1330),
  alanlar=[dict(taraf=0, ac=.6, kose=OSM), dict(taraf=2, ac=2.6, kose=MAC), dict(taraf=1, ac=4.8, kose=EFL)], yollar=[dict(taraf=-1, ac=7.0, sur=2.6, en=9, asker=0, yol=TUNA)],
  yerler=[yer("Edirne", EDR, 1.0), yer("Târgovişte", TAR, 5.4, ofs=[16, 34]), yer("Budin", [47.50, 19.04], 3.0)],
  etiketler=[dict(ad="OSMANLI DEVLETİ", alt="Fatih Sultan Mehmed", taraf=0, yer=[42.4, 25.4], ac=1.0, ofs=[60, 60]), dict(ad="MACAR KRALLIĞI", alt="Matthias Corvinus", taraf=2, yer=[46.7, 21.6], ac=3.0, ofs=[-120, 60]), dict(ad="EFLAK", alt="Voyvoda Vlad", taraf=1, yer=[44.7, 24.2], ac=5.2, ofs=[-430, 60])],
  yazilar=[yer("KARADENİZ", [43.6, 30.4], 0)], olaylar=[[1.0, "Güneyde Osmanlı"], [3.0, "Kuzeyde, dağların ardında Macaristan"], [5.2, "İkisinin arasında Eflak"], [7.6, "Sınırı çizen: Tuna"]]),
 yergogu=dict(sure=8, olcek="sefer", konum=dict(lat=43.95, lon=25.7, yari_km=260), abarti=4, baslik="Pusu ve Yergöğü", alt="Kış 1461-1462", kamera=kam([43.8, 25.5], [43.9, 25.8], 360, 290),
  yollar=[dict(taraf=0, ac=.6, sur=2.6, en=11, yol=[NIG, [43.66, 25.35], [43.78, 25.75], [43.96, 25.86]]), dict(taraf=1, ac=2.8, sur=2.2, en=12, yol=[TAR, [44.5, 25.7], [44.12, 25.88]]), dict(taraf=1, ac=5.2, sur=1.2, en=12, yol=[[44.12, 25.88], [43.98, 25.93], YER])],
  yerler=[yer("Niğbolu", NIG, .3, ofs=[0, 40], hiza="orta"), yer("Yergöğü", YER, 4.6, ofs=[18, 6], punto=36), yer("Târgovişte", TAR, 2.4)],
  etiketler=[dict(ad="HAMZA BEY", alt="Görüşmeye gidiyor", taraf=0, yer=[43.68, 25.4], ac=1.0, ofs=[-90, 170]), dict(ad="VLAD", alt="Dar geçitte bekliyor", taraf=1, yer=[44.2, 25.85], ac=3.4, ofs=[90, -130])], olaylar=[[.9, "Hamza Bey yola çıktı"], [3.4, "Yol, dar bir geçitte kesildi"], [5.4, "Ardından Yergöğü Kalesi düştü"]]),
 vlad_hesap=dict(sure=12, olcek="sefer", konum=dict(lat=44.6, lon=25.0, yari_km=900), abarti=5, baslik="Vlad'ın hesabı", alt="Bahar 1462", kamera=kam([43.6, 25.0], [44.7, 25.0], 860, 900),
  yollar=[dict(taraf=0, ac=.8, sur=3.0, en=13, yol=[EDR, [42.6, 25.9], [43.2, 25.4], [43.62, 25.0]]), dict(taraf=2, ac=5.6, sur=2.8, en=11, sol=8.8, yol=[[47.3, 22.4], [46.6, 23.6], [46.0, 24.6], [45.7, 25.4]])],
  yerler=[yer("Edirne", EDR, .4), yer("Niğbolu", NIG, 2.2, ofs=[-16, 10], hiza="sag"), yer("Târgovişte", TAR, 4.0), yer("Braşov", BRA, 6.6, ofs=[16, -8])],
  etiketler=[dict(ad="YANAN İSKELELER", alt="Ordu nehri geçemesin", taraf=1, yer=[43.89, 26.0], ac=3.2, ofs=[230, 50]), dict(ad="MACAR YARDIMI", alt="Hiç gelmedi", taraf=2, yer=[46.3, 24.0], ac=6.2, ofs=[-330, -70])], olaylar=[[.9, "Osmanlı ordusu Tuna'ya yürüyecek"], [3.2, "İskeleler yanarsa geçiş zorlaşır"], [6.2, "Zaman kazan, Macar ordusunu bekle"], [9.2, "Beklenen ordu gelmedi"]]),
 tuna_gecis=dict(klip=["harita_tuna"], sure=8, baslik="Tuna'yı gece geçiş", alt="Haziran 1462 başı · Niğbolu yakınları", yakin=[1, 1.04], merkez=[.5, .55],
  yollar=[dict(taraf=0, ac=1.0, sur=2.8, en=12, yol=[[.50, .60], [.50, .52], [.50, .44], [.49, .37]]), dict(taraf=1, ac=4.0, sur=2.0, en=12, yol=[[.80, .08], [.70, .14], [.61, .21], [.55, .27]])],
  etiketler=[dict(ad="YENİÇERİLER", alt="Yaklaşık 80 kayık", taraf=0, yer=[.33, .66], ac=1.6, ofs=[-330, -120]), dict(ad="EFLAK ATLILARI", alt="Karşı kıyıda bekliyor", taraf=1, yer=[.76, .10], ac=4.4, ofs=[60, 120])],
  olaylar=[[.8, "Kayıklar karanlıkta açıldı"], [3.4, "Karşıda hendek ve mızrak hattı"], [5.6, "Atlılar siperi aşamadı"]], **{"not": "Geçiş yeri kaynaklarda farklı verilir; temsilî gösterim"}),
 yanik_ulke=dict(sure=8, olcek="sefer", konum=dict(lat=44.4, lon=25.3, yari_km=400), abarti=4, baslik="Boşaltılmış ülke", alt="Haziran 1462 · Tuna'dan Târgovişte'ye", kamera=kam([44.0, 25.2], [44.38, 25.35], 380, 390),
  alanlar=[dict(taraf=2, ac=2.2, kose=[[43.85, 24.6], [43.9, 25.8], [44.3, 26.4], [44.85, 26.0], [45.0, 25.3], [44.7, 24.7], [44.2, 24.4]])], yollar=[dict(taraf=0, ac=.6, sur=5.6, en=13, yol=[NIGK, [44.0, 25.0], [44.3, 25.25], [44.6, 25.3], [44.86, 25.42]])],
  yerler=[yer("Niğbolu", NIG, .3, ofs=[0, 40], hiza="orta"), yer("Târgovişte", TAR, 5.4, ofs=[18, -6], punto=36), yer("Bükreş", BUK, 2.8)], etiketler=[dict(ad="YANIK TOPRAK", alt="Yiyecek yok, su yok", taraf=2, yer=[44.35, 25.9], ac=2.8, ofs=[150, 60]), dict(ad="OSMANLI ORDUSU", alt="Boş ülkede yürüyor", taraf=0, yer=[44.2, 25.2], ac=1.6, ofs=[-470, 90])], olaylar=[[.8, "Ordu kuzeye yürüyor"], [2.8, "Köyler, tarlalar, kuyular boş"], [5.4, "Hedef: Târgovişte"]]),
 radu_yayilma=dict(sure=8, olcek="sefer", konum=dict(lat=44.8, lon=25.2, yari_km=640), abarti=5, baslik="Eflak el değiştiriyor", alt="Yaz - sonbahar 1462", kamera=kam([44.5, 25.2], [44.75, 25.2], 640, 600),
  alanlar=[dict(taraf=0, ac=.6, kose=[[44.0, 25.2], [44.2, 27.2], [45.1, 27.6], [45.3, 26.4], [44.9, 25.6], [44.4, 25.0]]), dict(taraf=0, ac=2.6, kose=[[43.85, 24.3], [44.0, 25.2], [44.4, 25.0], [44.9, 25.6], [45.2, 25.2], [45.2, 24.4], [44.6, 24.0]]), dict(taraf=0, ac=4.2, kose=[[44.5, 22.8], [44.05, 23.2], [43.85, 24.3], [44.6, 24.0], [45.2, 24.4], [45.25, 23.4]])],
  yollar=[dict(taraf=1, ac=4.8, sur=2.2, en=11, yol=[TAR, [45.2, 25.3], [45.42, 25.35], BRA])], yerler=[yer("Târgovişte", TAR, .4, ofs=[18, 30]), yer("Braşov", BRA, 5.4, ofs=[18, -8])],
  etiketler=[dict(ad="RADU", alt="Boyarlar ona geçiyor", taraf=0, yer=[44.6, 26.6], ac=1.0, ofs=[-60, 90]), dict(ad="VLAD", alt="Dağlara çekiliyor", taraf=1, yer=[45.4, 25.35], ac=5.2, ofs=[-420, -90])], olaylar=[[.8, "Radu barış öneriyor"], [3.0, "Boyarlar birer birer katılıyor"], [5.2, "Vlad, Macar topraklarına sığınıyor"]]),
 # Zemini kuşbakışı ordugâh klibi (kamera sabit, tek uzun çekim); koordinatlar 0-1 (sol üst köşeden). Otağ ortada (.50,.50), vezir çadırları sol altta.
 baskin_plani=dict(klip=["harita_ordugah"], sure=10, baslik="Vlad'ın planı", alt="17 Haziran 1462 · iki kol, tek hedef", yakin=[1, 1.05], merkez=[.5, .5],
  yollar=[dict(taraf=1, ac=1.4, sur=3.2, en=13, yol=[[.03, .30], [.16, .34], [.30, .41], [.44, .48]]), dict(taraf=1, ac=4.6, sur=3.0, en=13, yol=[[.97, .56], [.84, .55], [.70, .53], [.57, .51]])],
  etiketler=[dict(ad="BİRİNCİ KOL", alt="Vlad'ın kendisi", taraf=1, yer=[.14, .33], ac=1.8, ofs=[20, -150]), dict(ad="İKİNCİ KOL", alt="Öbür yandan vuracak", taraf=1, yer=[.86, .55], ac=5.0, ofs=[-160, 170]), dict(ad="OTAĞ", alt="Fatih Sultan Mehmed", taraf=0, yer=[.5, .47], ac=7.2, ofs=[60, -230])], olaylar=[[1.4, "Kuvvet ikiye bölündü"], [4.8, "İki kol, iki ayrı yönden"], [7.4, "Hedef ordu değil, hükümdar"]], **{"not": "Temsilî gösterim"}),
 baskin_gercek=dict(klip=["harita_ordugah2"], sure=8, baslik="O gece gerçekte ne oldu?", alt="17-18 Haziran 1462", yakin=[1, 1.05], merkez=[.5, .5],
  yollar=[dict(taraf=1, ac=.8, sur=2.0, en=13, yol=[[.02, .38], [.09, .44], [.16, .52], [.22, .60]]), dict(taraf=1, ac=5.2, sur=1.8, en=11, yol=[[.20, .72], [.14, .80], [.08, .87], [.02, .93]])],
  etiketler=[dict(ad="VEZİR ÇADIRLARI", alt="Yanlış hedef", taraf=2, yer=[.28, .66], ac=2.6, ofs=[130, 150]), dict(ad="OTAĞ", alt="Yeniçeriler saf tuttu", taraf=0, yer=[.5, .46], ac=3.8, ofs=[60, -230]), dict(ad="İKİNCİ KOL", alt="Hiç gelmedi", taraf=1, yer=[.95, .46], ac=4.6, ofs=[-330, -120])], olaylar=[[.8, "Vlad'ın kolu içeri daldı"], [2.8, "Ama yanlış çadırlara yöneldi"], [5.2, "Çember kapanmadan çekildi"]], **{"not": "Temsilî gösterim"}))
if __name__ == "__main__":
    json.dump(H, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "drakula_haritalar.json"), "w"), ensure_ascii=False, indent=1); print(len(H), {k: v["sure"] for k, v in H.items()})
