"""Hannibal'ın üç Shorts metni → short_hannibal_{fil,okuz,tuzak}.json. Satır: ton | tr | en | yazılar(tr=en;...) | klipler | dev"""
import json, os
D = os.path.dirname(os.path.abspath(__file__)); V = "motor/studyo/sfx_kutuphanesi/impact_deep_down.wav"
M = dict(fil=(60, """
merak|Hannibal, filleri nehirden nasıl geçirdi? Onları kandırarak.|How did Hannibal get elephants across a river? He fooled them.|Hannibal, filleri nehirden=How did Hannibal get;nasıl geçirdi?=elephants across a river?;Onları kandırarak.=He fooled them.|sal_nehir|
gergin|Milattan önce iki yüz on sekiz. Ordusunda otuz yedi savaş fili var.|Two eighteen BC. His army has thirty-seven war elephants.|MÖ 218.=218 BC.;Ordusunda otuz yedi=His army has thirty-seven;savaş fili var.=war elephants.|fil_kolu|37
sakin|Önünde Rhône Nehri akıyor. Filler suya girmek istemiyor.|Before him runs the Rhône. The elephants refuse the water.|Önünde Rhône Nehri akıyor.=Before him runs the Rhône.;Filler suya girmek istemiyor.=The elephants refuse the water.|rhone_kiyi|
merak|Askerler dev sallar kuruyor ve üstlerini toprakla kaplıyor.|His men build giant rafts and cover them with earth.|Askerler dev sallar kuruyor=His men build giant rafts;ve üstlerini toprakla kaplıyor.=and cover them with earth.|fil_sal|
destansi|Filler, hâlâ karada yürüdüklerini sanıyor.|The elephants think they are still walking on land.|Filler, hâlâ karada=The elephants think they are;yürüdüklerini sanıyor.=still walking on land.|sal_nehir:2.2|
gergin|Sonra sıra Alplere geliyor. Kar, uçurum ve yukarıdan yuvarlanan kayalar.|Then come the Alps. Snow, cliffs, and rocks rolling from above.|Sonra sıra Alplere geliyor.=Then come the Alps.;Kar, uçurum ve yukarıdan=Snow, cliffs, and rocks;yuvarlanan kayalar.=rolling from above.|alp_patika,kaya_duser|
huzunlu|Dağı aşıyor ama ordusunun neredeyse yarısını kaybediyor.|He crosses them, but loses almost half his army.|Dağı aşıyor ama ordusunun=He crosses them,;neredeyse yarısını kaybediyor.=but loses almost half his army.|kar_zirve,hannibal_kar|
destansi|Geriye kalanlarla, Roma'yı titretecek.|With the rest, he will make Rome tremble.|Geriye kalanlarla,=With the rest,;Roma'yı titretecek.=he will make Rome tremble.|fil_ova|
merak|Hannibal'ın filmi, Harp Sineması'nda.|The full film is on Harp Sineması.|Hannibal'ın filmi,=The full film;Harp Sineması'nda.=is on Harp Sineması.|hannibal_yuz|"""),
 okuz=(140, """
merak|Hannibal, bu tuzaktan iki bin öküzle kurtuldu.|Hannibal escaped this trap with two thousand oxen.|Hannibal, bu tuzaktan=Hannibal escaped this trap;iki bin öküzle kurtuldu.=with two thousand oxen.|isik_yamac|2000
gergin|Romalı komutan Fabius, onu bir vadide kıstırmıştı. Geçitleri nöbetçiler tutuyordu.|The Roman general Fabius had cornered him in a valley. Guards held the passes.|Romalı komutan Fabius,=The Roman general Fabius;onu bir vadide kıstırmıştı.=had cornered him in a valley.;Geçitleri nöbetçiler tutuyordu.=Guards held the passes.|fabius_tepe,vadi_gece|
sakin|Hannibal geceyi bekledi. Öküzlerin boynuzuna kuru dallar bağlattı.|Hannibal waited for night. He had dry branches tied to the horns of the oxen.|Hannibal geceyi bekledi.=Hannibal waited for night.;Öküzlerin boynuzuna=He had dry branches tied;kuru dallar bağlattı.=to the horns of the oxen.|hannibal_aksam|
destansi|Sonra dalları ateşe verdiler ve sürüyü yamaca sürdüler.|Then they lit the branches and drove the herd up the slope.|Sonra dalları ateşe verdiler=Then they lit the branches;ve sürüyü yamaca sürdüler.=and drove the herd up the slope.|cira_isik|
gergin|Nöbetçiler, binlerce ışığı kaçan ordu sandı.|The guards took thousands of lights for a fleeing army.|Nöbetçiler, binlerce ışığı=The guards took thousands of lights;kaçan ordu sandı.=for a fleeing army.|isik_yamac:2|
merak|Işıkların peşine düştüler ve geçidi bıraktılar.|They chased the lights and left the pass.|Işıkların peşine düştüler=They chased the lights;ve geçidi bıraktılar.=and left the pass.|nobetci_kosar|
destansi|Asıl ordu, o karanlık geçitten sessizce çıkıp gitti.|The real army slipped quietly out through that dark pass.|Asıl ordu, o karanlık geçitten=The real army slipped quietly;sessizce çıkıp gitti.=out through that dark pass.|gecit_bos|
merak|Hannibal'ın filmi, Harp Sineması'nda.|The full film is on Harp Sineması.|Hannibal'ın filmi,=The full film;Harp Sineması'nda.=is on Harp Sineması.|hannibal_merkez|"""),
 tuzak=(270, """
merak|Kalabalık olan ordu, bu çemberin içindeki.|The bigger army is the one inside this circle.|Kalabalık olan ordu,=The bigger army is the one;bu çemberin içindeki.=inside this circle.|cember_kus|
gergin|Milattan önce iki yüz on altı, Cannae. Roma, sekiz lejyonla geliyor.|Two sixteen BC, Cannae. Rome comes with eight legions.|MÖ 216, Cannae.=216 BC, Cannae.;Roma, sekiz lejyonla geliyor.=Rome comes with eight legions.|lejyon_toplanir,lejyon_derin|8
sakin|Hannibal merkezini öne doğru kavisli diziyor. Bu bir yem.|Hannibal bends his centre forward. It is bait.|Hannibal merkezini=Hannibal bends his centre;öne doğru kavisli diziyor.=forward.;Bu bir yem.=It is bait.|kavis_kus|
gergin|Lejyonlar merkeze yükleniyor. Merkez yavaşça geri çekiliyor.|The legions push into the centre. The centre slowly gives way.|Lejyonlar merkeze yükleniyor.=The legions push into the centre.;Merkez yavaşça=The centre slowly;geri çekiliyor.=gives way.|lejyon_yurur,geri_cekilis|
merak|Romalılar kazandıklarını sanıyor. Oysa çuvalın içine giriyorlar.|The Romans think they are winning. They are walking into a sack.|Romalılar kazandıklarını sanıyor.=The Romans think they are winning.;Oysa çuvalın içine giriyorlar.=They are walking into a sack.|cuval_kus|
destansi|Sonra iki kanat içeri dönüyor. Atlılar da arkadan vuruyor.|Then both wings turn inward. The cavalry strikes from behind.|Sonra iki kanat içeri dönüyor.=Then both wings turn inward.;Atlılar da arkadan vuruyor.=The cavalry strikes from behind.|afrikali_doner,arka_hucum|
destansi|Çember kapanıyor.|The circle closes.|Çember kapanıyor.=The circle closes.|cember_kapandi|
merak|Peki bu zafer, savaşı neden kazandırmadı? Filmi, Harp Sineması'nda.|So why did this victory not win the war? The full film is on Harp Sineması.|Peki bu zafer,=So why did this victory;savaşı neden kazandırmadı?=not win the war?;Filmi, Harp Sineması'nda.=The film is on Harp Sineması.|hannibal_son|"""))
for ad, (mz, t) in M.items():
    S = []
    for i, l in enumerate(t.strip().split("\n")):
        ton, tr, en, yz, kl, dev = l.split("|"); s = dict(id=f"h{i + 1}", ton=ton, gec=.1 if i else .05, tr=tr, en=en, yazi=[y.split("=") for y in yz.split(";")], klip=[dict(ad=k.split(":")[0], bas=float((k + ":.4").split(":")[1]), x=.5, pay=1, ses=.35) for k in kl.split(",")], pay=.2)
        assert " ".join(y[0] for y in s["yazi"]).split()[-1] == tr.split()[-1] , tr
        if dev: s["dev"] = [dev, .1]
        if i < 2: s["efekt"] = [[V, 0, .6]]
        S.append(s)
    json.dump(dict(muzik_bas=mz, hiz=1.12, satir=S), open(f"{D}/short_hannibal_{ad}.json", "w"), ensure_ascii=False, indent=1)
