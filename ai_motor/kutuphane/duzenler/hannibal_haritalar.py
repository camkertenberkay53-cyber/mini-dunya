"""Hannibal ve Cannae haritaları (sefer_harita.py biçimi). taraf 0 = Roma (kırmızı), 1 = Kartaca (mavi). Alanlar yaklaşık (MÖ 218); yollar temsilî, Alp geçidi tartışmalı. Yerler gerçek koordinat."""
import json, os
ROMA, KART, YENI, SAG, EMP, RHO, TOR, TRE, TRA, CAN, MAS = [41.90, 12.49], [36.85, 10.32], [37.60, -0.98], [39.68, -0.28], [42.13, 3.12], [44.05, 4.75], [45.07, 7.69], [45.05, 9.58], [43.18, 12.10], [41.30, 16.13], [43.30, 5.37]
yer = lambda ad, p, ac, **k: dict(ad=ad, yer=p, ac=ac, **k)
kam = lambda b1, b2, u1, u2, y=(94, 88), e=(57, 50): dict(bak=[b1, b2], uzak=[u1, u2], yon=list(y), egim=list(e))
ITA = [[44.05, 10.0], [44.2, 11.3], [44.05, 12.55], [43.6, 13.5], [42.4, 14.15], [41.95, 15.3], [41.9, 16.15], [41.3, 16.3], [40.65, 17.95], [39.85, 18.4], [40.45, 17.1], [39.8, 16.55], [38.95, 17.1], [37.95, 16.05], [38.2, 15.65], [39.3, 16.0], [40.0, 15.35], [40.6, 14.6], [41.2, 13.4], [41.75, 12.25], [42.4, 11.15], [43.0, 10.5]]
SIC = [[38.25, 15.55], [37.0, 15.3], [36.7, 14.9], [37.1, 13.9], [37.6, 12.6], [38.1, 12.75], [38.05, 13.6]]
SAR = [[41.2, 9.2], [40.0, 9.75], [39.1, 9.5], [38.95, 8.7], [39.9, 8.4], [40.9, 8.25]]
AFR = [[37.3, 9.8], [36.95, 11.0], [35.8, 10.65], [34.3, 10.1], [33.6, 10.6], [33.0, 11.6], [32.7, 13.2], [31.9, 12.6], [32.6, 10.2], [34.4, 8.6], [35.8, 7.4], [36.95, 7.3]]
ISP = [[40.7, 0.85], [39.5, -0.25], [38.75, 0.2], [37.6, -0.8], [36.75, -2.2], [36.7, -4.4], [36.05, -5.5], [36.9, -6.4], [38.2, -5.6], [39.4, -3.2], [40.6, -1.6]]
H = dict(
 akdeniz=dict(sure=10, olcek="sefer", stil="atlas", konum=dict(lat=40.2, lon=6.6, yari_km=1700), abarti=5, baslik="Neden denizden değil?", alt="MÖ 218 · Batı Akdeniz", kamera=kam([38.9, 6.2], [40.2, 5.8], 2900, 2600),
  alanlar=[dict(taraf=0, ac=.5, kose=k) for k in (ITA, SIC, SAR)] + [dict(taraf=1, ac=1.4, kose=k) for k in (AFR, ISP)],
  yollar=[dict(taraf=0, ac=2.6, sur=1.8, en=10, yol=[[41.6, 12.0], [40.2, 11.4], [38.7, 11.2], [37.7, 10.9]]), dict(taraf=1, ac=5.0, sur=4.0, en=13, yol=[YENI, [39.4, -0.5], [41.3, 1.4], EMP, [43.4, 3.6], RHO, [44.9, 5.6], [45.2, 6.8], TOR])],
  yerler=[yer("Roma", ROMA, .7, ofs=[16, 0], punto=36), yer("Kartaca", KART, 1.6, ofs=[18, 24], punto=36), yer("Yeni Kartaca", YENI, 4.8, ofs=[18, 26])],
  etiketler=[dict(ad="ROMA DONANMASI", alt="Deniz Roma'nın elinde", taraf=0, yer=[39.3, 11.3], ac=2.9, ofs=[-420, -40]), dict(ad="HANNIBAL", alt="Karadan, Alplerin üstünden", taraf=1, yer=EMP, ac=6.0, ofs=[-420, -120])],
  yazilar=[yer("AKDENİZ", [38.7, 5.4], 0), yer("ALPLER", [46.4, 8.2], 7.4, punto=30, al=.9)], olaylar=[[.7, "İki güç, tek deniz"], [2.8, "Kısa yol kapalı: Roma donanması"], [5.2, "Kimsenin beklemediği yol: kara"], [7.6, "Önündeki duvar: Alpler"]], **{"not": "Alanlar yaklaşık; Alp geçidinin yeri tartışmalı"}),
 italya_sefer=dict(sure=7.4, olcek="sefer", stil="atlas", konum=dict(lat=43.0, lon=12.2, yari_km=950), abarti=5, baslik="Üç yılda üç felaket", alt="MÖ 218 - 216 · İtalya", kamera=kam([43.3, 11.6], [42.7, 12.6], 1250, 1180),
  yollar=[dict(taraf=1, ac=.5, sur=1.2, en=13, yol=[TOR, [45.05, 8.6], TRE]), dict(taraf=1, ac=2.2, sur=1.6, en=13, yol=[TRE, [44.5, 10.9], [43.9, 11.2], [43.3, 11.8], TRA]), dict(taraf=1, ac=4.4, sur=2.2, en=13, yol=[TRA, [43.0, 13.4], [42.3, 14.1], [41.6, 15.2], CAN])],
  yerler=[yer("Roma", ROMA, .4, ofs=[-16, 26], hiza="sag", punto=36), yer("Trebia", TRE, 1.5, ofs=[0, -26], hiza="orta", punto=34), yer("Trasimene", TRA, 3.6, ofs=[-18, -10], hiza="sag", punto=34), yer("Cannae", CAN, 6.3, ofs=[16, -12], punto=40)],
  etiketler=[dict(ad="MÖ 218", alt="Buz gibi nehir", taraf=1, yer=TRE, ac=1.7, ofs=[70, -170]), dict(ad="MÖ 217", alt="Siste pusu", taraf=1, yer=TRA, ac=3.8, ofs=[-430, 60]), dict(ad="MÖ 216", alt="Sıradaki durak", taraf=1, yer=CAN, ac=6.5, ofs=[-60, 130])],
  olaylar=[[.6, "İlk kış: Trebia"], [2.4, "Ertesi yıl: Trasimene"], [4.6, "Sonra güneye, erzağın olduğu yere"]]))
if __name__ == "__main__":
    json.dump(H, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "hannibal_haritalar.json"), "w"), ensure_ascii=False, indent=1); print({k: v["sure"] for k, v in H.items()})
