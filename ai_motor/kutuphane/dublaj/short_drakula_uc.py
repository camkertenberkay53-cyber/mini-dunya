"""Drakula filminin üç Shorts'u (28 Aralık, kullanıcı isteği: bugün 2, yarın 1). Filmin klipleriyle, ekran kartı gerekmez.
Satır: ton | TR parçaları (/ ile; 'okunan=yazılan') | EN parçaları | klipler ad:bas:x:pay ; dev yazı isteğe bağlı 5. sütun"""
import json, os
S = {
 "ad": """merak|Drakula ne demek,/biliyor musun?|Do you know/what Dracula means?|vlad_siluet:.3 vlad_yuz:.4
destansi|Vampir değil./Ejderhanın oğlu.|Not a vampire./Son of the Dragon.|vlad_atli:.4|EJDERHA
sakin|Babası, Ejderha Tarikatı'na girmişti./Eflaklılar ona bu yüzden/Dracul dedi.|His father had joined/the Order of the Dragon,/so they called him Dracul.|vlad_taht:.3 eski_kitap:.6
merak|Oğluna da/Drakula: Dracul'un oğlu.|And his son:/Dracula, son of Dracul.|iki_cocuk:.4
gergin|Ama bu çocuk,/yıllarını Osmanlı'da/rehin geçirdi.|But the boy spent years/as a hostage/of the Ottomans.|edirne_saray:.4 saray_avlu:.4
gergin|Sonra geri döndü./Bu kez, düşman olarak.|Then he came back./This time, as an enemy.|vlad_ayrilis:.4 buz_atli:.4
destansi|Ve tarih ona/ikinci bir ad verdi:/Kazıklı Voyvoda.|And history gave him/a second name:/Vlad the Impaler.|gece_akin:.5 vlad_saskin:.4
merak|Fatih Sultan Mehmed'le/karşılaştığı gecenin filmi,/Harp Sineması'nda.|The night he came for/Sultan Mehmed: the film/is on Harp Sineması.|mesale_yan:.3 fatih_ordu:.4""",
 "kale": """merak|Drakula bu kaleyi/tek bir merdiven bile/dayamadan aldı.|Dracula took this fortress/without raising/a single ladder.|kale_kapi:.3
gergin|Bin dört yüz altmış ikinin kışı.=1462 kışı./Tuna baştan başa donmuş.|Winter, fourteen sixty-two.=Winter 1462./The Danube is frozen solid.|buz_tuna:.4 buz_atli:2.2|1462
sakin|Kazıklı Voyvoda,/Osmanlı'nın Yergöğü Kalesi'ne/doğru yaklaşıyor.|Vlad the Impaler/closes in on/the Ottoman fort of Giurgiu.|orman_atli:.4 pusu_genis:.4
merak|Ama ordusunu saldırtmıyor./Osmanlı kıyafeti/giydiriyor.|But he does not attack./He dresses his men/as Ottomans.|kilik:.4
gergin|Yıllarca rehin kaldığı için/Türkçe de biliyor./Kapının açılmasını emrediyor.|A hostage for years,/he speaks Turkish./He orders the gate opened.|golge_yuruyus:.4 vlad_bakar:.4
destansi|Ve kapı açılıyor.|And the gate opens.|kapi_acilir:.4
sakin|Bunu bir efsaneden değil,/kendi mektubundan biliyoruz.|We know this not from legend,/but from his own letter.|mektup_yaz:.4 macar_elci:.4
destansi|Fatih'in cevabı/gecikmedi. Bütün ordusuyla/Eflak'a yürüdü.|Sultan Mehmed's answer/came fast: he marched/with his whole army.|ordu_toplanma:.4 top_ates:.4
merak|Bu seferin filmi,/Harp Sineması'nda.|The full film/is on Harp Sineması.|fatih_otag:.4""",
 "radu": """merak|Drakula'yı bir ordu değil,/öz kardeşi devirdi.|Dracula was not brought down/by an army, but by his brother.|vlad_dag:.4 radu_yakin:.4
sakin|İki kardeş, çocukken/Osmanlı'ya rehin verilmişti:/Vlad ve Radu.|Two brothers, given/to the Ottomans as hostages:/Vlad and Radu.|iki_cocuk:1.6
gergin|Vlad öfkeyle ayrıldı./Radu kaldı.|Vlad left in anger./Radu stayed.|vlad_ayrilis:.4 radu_genc:.4
destansi|Bin dört yüz altmış ikide=1462'de/Fatih, Eflak'a yürüdü.|In fourteen sixty-two,=In 1462,/Sultan Mehmed marched in.|ordu_genis:.4|1462
gergin|Drakula'nın gece baskını/başarısız oldu./Ama kendisi hâlâ serbestti.|Dracula's night raid failed./But he was/still free.|cadir_arasi:.4 ormana_cekilis:.4
merak|Fatih bu kez/kılıcı değil,/Radu'yu öne sürdü.|This time Mehmed/did not send the sword./He sent Radu.|fatih_dusunce:.4 radu_atli:.4
sakin|Radu, yorgun soylulara/tek bir şey söyledi:/Barış.|To the weary nobles/Radu offered one thing:/Peace.|boyar_toplanti:.4 radu_boyar:.4
gergin|Birer birer ona geçtiler./Drakula, kendi ülkesinde/yalnız kaldı.|One by one, they joined him./Dracula was alone/in his own land.|karpat:.4 tutuklama:.4
merak|Hikâyenin tamamı,/Harp Sineması'nda.|The whole story/is on Harp Sineması.|kule:.4""" }
MUZIK = dict(ad=330, kale=420, radu=510)


def kur(ad):
    o = []
    for i, s in enumerate(S[ad].split("\n")):
        ton, tr, en, kl, *dev = s.split("|"); T, E = tr.split("/"), en.split("/"); assert len(T) == len(E), s
        ok, ya = (lambda L: " ".join(x.split("=")[0] for x in L)), (lambda x: x.split("=")[-1])
        k = [dict(ad=p[0], bas=float(p[1]), x=float(p[2]) if len(p) > 2 else .5, pay=1, ses=.35) for p in (q.split(":") for q in kl.split())]
        o.append(dict(id=f"h{i + 1}", ton=ton, gec=.05 if i == 0 else .1, tr=ok(T), en=ok(E), yazi=[[ya(a), ya(b)] for a, b in zip(T, E)], klip=k, pay=.2, **({"dev": [dev[0], .1]} if dev else {}), **({"efekt": [["motor/studyo/sfx_kutuphanesi/impact_deep_down.wav", 0, .6]]} if i in (0, 1) else {})))
    return dict(muzik_bas=MUZIK[ad], hiz=1.12, satir=o)


if __name__ == "__main__":
    B = os.path.dirname(os.path.abspath(__file__))
    for ad in S: d = kur(ad); json.dump(d, open(f"{B}/short_drakula_{ad}.json", "w"), ensure_ascii=False, indent=1); k = [x["ad"] for s in d["satir"] for x in s["klip"]]; assert len(k) == len(set(k)), k; print(ad, len(k), "klip ~", round(sum(len(s["tr"]) / 15.5 / 1.12 + .3 for s in d["satir"]) + 3.2, 1), "sn")
