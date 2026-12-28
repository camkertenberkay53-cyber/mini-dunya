"""Hannibal ve Cannae: sahne listesi + bilgi ekranları (28 Aralık). Kullanıcı kararı: HER klipte bilgi ekranı, Drakula'dan bir adım ileri.
Satır: paragraf | parçalar. c:KOD+kart = klip (~5 sn) · c:A,B+kart = aynı kart iki klip boyunca sürer · H:ad:sn = harita · K:ad:sn = tam ekran bilgi.
Renk: Roma kırmızı (0), Kartaca mavi (1). Yeni kart türleri: taktik (canlı savaş krokisi), kesit (dağ yolu), kalan (azalan ordu), kiyas (iki silah)."""
import json, os
P = """a1|c:lejyon_akar,lejyon_yakin+enbuyuk
a2|c:hannibal_yuz+hannibal c:kartaca_hat,kalkan_yakin+guc
a3|c:ova_safak+yer c:toz_ova+ders c:gunes_yukselir+gun
a4|c:cember_kus+soru1 c:hannibal_sirt+soru2
b1|c:kartaca_liman+kartaca c:yemin,cocuk_el+yemin c:hamilkar+hamilkar
b2|H:akdeniz:10
b2b|c:saguntum+saguntum c:elci_gelir+elci c:elci_kivrim,kartaca_meclis+secin c:savas_ilani+savas
b3|c:ispanya_yuruyus,galya_orman+yol c:alp_uzak+alp
b4|c:rhone_kiyi+rhone c:fil_sal,sal_nehir+sal
c1|c:fil_kolu+fil c:alp_patika+kesit1
c2|c:kaya_duser+kabile c:urken_at+patika
c3|c:kar_zirve+kesit2 c:yol_acan+yolac c:hannibal_kar+ovayi
c4|c:po_ovasi+kalan c:yorgun_asker,fil_ova+kalan2
d1|c:trebia_nehir+trebia c:trasimene_sis+trasimene H:italya_sefer:7.4
d2|c:bataklik,hannibal_hasta+goz c:yalniz_fil+filsiz
d4|c:fabius_tepe+fabius c:vadi_gece+vadi c:cira_isik,isik_yamac+okuz c:nobetci_kosar+nobetci c:gecit_bos+gecit
d3|c:roma_forum,roma_halk+secim
e1|c:lejyon_toplanir+lejyon K:ordular:9
e2|c:erzak_depo+depo c:cannae_tepe+cannae
e3|c:paullus+paullus c:varro+varro c:komuta_cadir+sira
f1|c:lejyon_derin+taktik1 c:kocbasi,varro_isaret+derin
f2|c:galyali_hat+galyali c:kavis_kus,yem_yakin+taktik2
f3|c:afrikali_bekler,afrikali_zirh+afrikali c:hannibal_merkez+merkez
f4|c:subay_bakar+gisgo c:hannibal_doner+gisgo2 c:subay_guler+gulus c:hat_guler+moral
g1|c:atli_nehir+suvari c:teke_atli+dar c:roma_atli_kacar+taktik3
g2|c:lejyon_yurur,adimlar+duvar
g3|c:iki_kilic+kiyas c:hat_carpisma+direndi c:geri_cekilis+taktik4 c:roma_yuklenir+sandi
g4|c:cuval_kus+cuval
h1|c:afrikali_doner+taktik5 c:yan_hucum+iki
h2|c:hasdrubal_atli,ova_dortnal+hasdrubal c:arka_hucum+taktik6
h3|c:cember_kapandi+kapandi
h4|c:sikisan_lejyon+sikis K:cember_kesit:8
h5|c:paullus_yarali+paullus2 c:varro_kacis+varro2
i1|c:bos_kalkanlar+kayip0 K:kayip:9.5
i2|c:maharbal+maharbal c:hannibal_aksam+roma_yol c:iki_komutan+soz
i2b|c:mago_yol+mago c:yuzuk_dokulur,meclis_susar+yuzuk
i3|c:roma_sur,sur_nobet+sur c:elci_bekler+bekledi
i4|c:yeni_lejyon+direnis c:demirci+yenilejyon
j1|c:guney_italya,hannibal_yasli+onuc
j2|c:skipio_genc+skipio c:zama,zama_atli+zama
j3|c:cannae_bugun+miras c:roma_ufuk+karar c:hannibal_son+abone"""
KART = dict(
 yer="tarih|Cannae|2 Ağustos MÖ 216 · Güney İtalya", hannibal="isim1|Hannibal Barka|Kartaca ordusunun komutanı;MÖ 247 doğumlu, otuz yaşlarında", hamilkar="isim1|Hamilkar Barka|Hannibal'ın babası;Lakabı Barka: Şimşek", paullus="isim0|Aemilius Paullus|Konsül;Temkinli olan", varro="isim0|Terentius Varro|Konsül;Saldırmak isteyen",
 maharbal="isim1|Maharbal|Hannibal'ın süvari komutanı;Hemen Roma'ya yürümek istedi", skipio="isim0|Cornelius Skipio|Cannae'den kurtulan genç subay;Sonraki adı: Africanus", hasdrubal="isim1|Hasdrubal|Sol kanattaki ağır süvarinin başında;Hannibal'ın kardeşi değil, aynı adlı subay",
 trebia="tarih|Trebia|Aralık MÖ 218 · Roma ordusu nehre çekildi", trasimene="tarih|Trasimene Gölü|Haziran MÖ 217 · sisin içinde pusu", sira="tek|Bir gün sen,;bir gün ben|Komuta her sabah;el değiştiriyordu", zama="tarih|Zama|MÖ 202 · Kuzey Afrika",
 soz="tek|Maharbal'ın sözü|Livius'un aktardığı cümle;Söylendiği kesin değil", filsiz="tek0|Cannae'deki fil|Neredeyse hepsi;ilk kışta öldü", iki="tek2|Yön, aynı anda|Sağdan ve soldan;taze birlikler",
 saguntum="tarih|Saguntum|MÖ 219 · sekiz aylık kuşatma", elci="canli|Roma elçileri|Tek soru: bu saldırı Kartaca'nın kararı mı?", secin="tek|Savaş mı, barış mı?|İkisi de elçinin;cübbesinin kıvrımında", savas="tarih|İkinci Pön Savaşı|MÖ 218 - 201 · on yedi yıl", rhone="canli|Rhône Nehri|Fransa'nın en büyük nehirlerinden biri",
 vadi="tarih|Campania|MÖ 217 · Fabius geçitleri tuttu", nobetci="canli|Romalı nöbetçiler|Işıkları kaçan ordu sandılar", gecit="canli|Boş kalan geçit|Ordu sessizce çıktı", gisgo="isim1|Gisgo|Hannibal'ın subaylarından;Plutarkhos'un anlattığı hikâye", gisgo2="canli|Hannibal'ın cevabı|O kalabalıkta senin adında kimse yok", gulus="canli|Bir şakanın gücü|Kaygı yerini güvene bıraktı", moral="canli|Hattın önünde|Bire karşı neredeyse iki",
 mago="isim1|Mago Barka|Hannibal'ın küçük kardeşi;Zaferi Kartaca'ya bildirdi",
 ders="canli|İki bin yıllık ders|Bugün hâlâ harp okullarında anlatılıyor", soru1="canli|Birinci soru|Az olan, çok olanı nasıl çembere aldı?", soru2="canli|İkinci soru|Kazanan neden savaşı kaybetti?", yemin="canli|Hannibal'ın yemini|Yıllar sonra kendisinin anlattığı aktarılır",
 alp="canli|Alpler|Zirveleri dört bin metreyi aşan bir duvar", kabile="canli|Dağ kabileleri|Dar geçitte yukarıdan saldırdılar", patika="canli|En büyük tehlike|Kılıç değil, yol", yolac="canli|Filler için yol|Kayanın içinden günlerce açıldı", ovayi="canli|Zirvede|Askerlerine aşağıdaki İtalya'yı gösterdiği anlatılır",
 goz="canli|Arno bataklıkları|Dört gün, üç gece neredeyse uykusuz", secim="canli|Halkın isteği|Beklemek değil, savaşmak", depo="canli|Erzak deposu|Roma ordusunun tahılı artık Hannibal'da", cannae="canli|Aufidus Nehri|Bugünkü adı Ofanto", dar="canli|Dar alan|Bir yanda nehir, öbür yanda piyade", duvar="canli|Lejyonlar|Kalkan kalkana, omuz omuza",
 direndi="canli|Merkez direniyor|Galyalılar ve İberler ilk darbeyi karşıladı", sandi="canli|Romalıların gördüğü|Kaçan bir merkez. Gerçekte bir tuzak", cuval="canli|Çuval|İlerledikçe yanlar açıkta kalıyor", kapandi="canli|Çember kapandı|Önde piyade, yanlarda Afrikalılar, arkada atlılar", sikis="canli|Kalabalığın bedeli|Kılıç sallayacak yer kalmadı", paullus2="canli|Paullus|Polibios: savaşın ortasında, yara içinde düştü",
 kayip0="canli|Savaştan sonra|Dönemin kaynakları bile sayıda anlaşamıyor", sur="canli|Roma surları|Yaklaşık on bir kilometre taş duvar", bekledi="canli|Hannibal'ın hesabı|Roma barış isteyecek", merkez="canli|Hannibal'ın yeri|Kardeşi Mago ile birlikte merkezde", karar="canli|Karar sizin|O akşam Roma'ya yürür müydünüz?", abone="canli|Abone ol|Her hafta iki yeni savaş filmi")
Z = lambda ad, *a, **k: dict(tur="zincir", ad=ad, adim=[x.split("|") for x in a], **k)
N = lambda ad, say, *s, **k: dict(tur="sayac", ad=ad, say=say, satir=list(s), **k)
O = lambda ad, *o, **k: dict(tur="ordu", ad=ad, ordular=[list(x) for x in o], **k)
T = lambda ad, bas, son, *s: dict(tur="taktik", ad=ad, bas=bas, son=son, satir=list(s), sag=True)
DIGER = dict(
 enbuyuk=N("Roma'nın en büyük ordusu", 8, "lejyon aynı anda", "Alışılan sayı: dört"),
 guc=O("İki ordu", ("Roma", "50 - 86 bin", 50, 86, 0), ("Kartaca", "50 bin kadar", 50, 50, 1)),
 gun=dict(tur="saat", ad="Tek bir gün", bas=0, an=1., uc=["şafak", "gün batımı"], satir=["Sabah başladı", "Akşam her şey bitmişti"]),
 kartaca=Z("Kartaca", "Bugün|Tunus kıyısı", "Gücü|ticaret ve gemiler", "Rakibi|Roma", hiz=2.4, en=1150),
 yol=Z("Hannibal'ın yolu", "İspanya|yola çıkış, ilkbahar", "Pireneler|Galya'ya geçiş", "Rhône|filler sallarla karşıya", "Alpler|sonbahar", vurgu=3, hiz=4.),
 fil=N("Savaş fili", 37, "fil dağa doğru yürüdü", "Çoğunun Kuzey Afrika fili olduğu düşünülür"),
 kesit1=dict(tur="kesit", ad="Alplere tırmanış", bas=.0, son=.42, satir=["9 günde zirve"]), kesit2=dict(tur="kesit", ad="Zirve ve iniş", bas=.42, son=.86, satir=["Yaklaşık 15 günlük geçiş"]),
 kalan=dict(tur="kalan", ad="Alplerin bedeli", bas=46, son=26, taraf=1, satir=["asker İtalya'ya inebildi", "Polibios · her ışık 1.000 kişi"]),
 kalan2=N("Geçiş", 15, "gün kadar sürdü", "Hangi geçitten geçtiği hâlâ tartışılıyor"),
 fabius=Z("Fabius'un yolu", "İzle|yaklaşma", "Yor|yalnız bırak", "Bekle|erzağı bitsin", hiz=2.4, en=1100),
 lejyon=Z("Bir lejyon", "5.000|yaya kadar", "300|atlı", "3 sıra|genç, usta, tecrübeli", hiz=2.4, en=1150),
 taktik1=T("Roma'nın dizilişi", "roma", "roma", "Dar ve derin", "Atlılar iki uçta"), taktik2=T("Hannibal'ın yemi", "duz", "kavis", "Merkez öne çıkar", "Afrikalılar geride"),
 derin=Z("Varro'nun hesabı", "Yığ|her zamankinden derin", "Yüklen|ortadan bastır", "Del|hattı ikiye böl", vurgu=2, hiz=2.4, en=1150),
 sal=Z("Filler nasıl geçti?", "Sal|dev kütüklerden", "Toprak|üstüne serildi", "Çeki|kayıklar götürdü", hiz=2.8, en=1100), okuz=N("Gece hilesi", 2000, "öküz, boynuzlarında çıra", "Polibios ve Livius anlatır"), yuzuk=Z("Altın yüzük", "Kim takardı?|Romalı soylular", "Kaç tane?|en az bir ölçek dolusu", "Anlamı|yönetici sınıfın kaybı", hiz=2.8, en=1300),
 galyali=N("Merkez", 24000, "kadar Galyalı ve İber", "Modern tahmin"), afrikali=N("Afrikalı piyade", 10000, "kadar tecrübeli asker", "Roma zırhı kuşanmış"),
 suvari=O("Atlılar", ("Kartaca", "10 bin", 10, 10, 1), ("Roma", "6 bin", 6, 6, 0), not_="Hannibal'ın asıl üstünlüğü"),
 taktik3=T("Nehir kıyısı", "kavis", "nehir", "Roma süvarisi dağıldı", "Sağ kanat açık"), taktik4=T("Merkez çekiliyor", "nehir", "cokus", "Kavis düzleşti,", "sonra içe çöktü"), taktik5=T("Kapan", "cokus", "kanca", "Afrikalılar iki yandan", "içeri dönüyor"), taktik6=T("Son hamle", "kanca", "cember", "Atlılar arkadan geldi", "Çıkış yok"),
 kiyas=dict(tur="isaret", nokta=[[.38, .39, 420, -120, "Gladius", "kısa: hem saplar hem keser", 0], [.55, .64, 420, 120, "Galya kılıcı", "uzun: savurmak için yer ister", 1]]),   # iki_kilic karesi: gerçek kılıçlar; noktalar kare gelince ayarlanır
 varro2=N("Varro ile kaçan", 70, "atlı", "Polibios'un verdiği sayı"), roma_yol=N("Cannae'den Roma'ya", 400, "kilometre kadar", "Ordu için haftalar süren yol"),
 direnis=N("Silahlandırılan köleler", 8000, "gönüllü köle", "Livius'un verdiği sayı"), yenilejyon=Z("Roma'nın cevabı", "Barış yok|elçi geri çevrildi", "Fidye yok|esirler alınmadı", "Yeni ordu|köleler ve gençler", vurgu=2, hiz=2.6, en=1250),
 onuc=N("İtalya'da", 15, "yıl kaldı", "MÖ 218 - 203"), miras=Z("Cannae'den sonra", "MÖ 216|Cannae", "MÖ 203|İtalya'dan dönüş", "MÖ 202|Zama yenilgisi", hiz=2.6, en=1200))
EKRAN = dict(
 ordular=dict(tur="sayi", baslik="Kim, kaç kişiyle geldi?", alt="Polibios'un sayıları", ordular=[dict(taraf=0, ad="Roma", sayi=86000, satir=["80.000 yaya", "6.000 atlı"]), dict(taraf=1, ad="Kartaca", sayi=50000, satir=["40.000 yaya", "10.000 atlı"])], **{"not": "Bazı tarihçiler Roma ordusunu 50.000 civarında düşünür"}),
 cember_kesit=dict(tur="liste", baslik="Tuzak nasıl kapandı?", alt="Dört yön, dört ayrı birlik", madde=[dict(ad="Ön", satir=["Galyalılar, İberler", "geri çekildi, kopmadı"], ac=.9), dict(ad="İki yan", satir=["Afrikalı piyade", "içeri döndü"], ac=2.4), dict(ad="Arka", satir=["Hasdrubal'ın atlıları", "yolu kapattı"], ac=3.9)]),
 kayip=dict(tur="liste", baslik="Roma kaç kişi kaybetti?", alt="Kaynaklar anlaşamıyor", madde=[dict(ad="Polibios", satir=["70.000", "savaştan 60-70 yıl sonra"], ac=.9), dict(ad="Livius", satir=["48.200", "yaklaşık 200 yıl sonra"], ac=2.6), dict(ad="Bugün", satir=["30.000'e inen", "tahminler var"], ac=4.3)]))
ZEMIN = dict(ordular="lejyon_akar,kartaca_hat", cember_kesit="cember_kapandi,sikisan_lejyon", kayip="toz_ova,bos_kalkanlar")
HARITA = dict(akdeniz="Batı Akdeniz: Kartaca, Roma, İspanya; Roma donanması ve Hannibal'ın kara yolu", italya_sefer="Po ovası → Trebia → Trasimene → Cannae, yıllarıyla")


EK = dict(  # canlı panelin ikinci satırı (kullanıcı, 28 Aralık: her klipte detaylı bilgi)
 ders="Askerî dildeki adı: çift taraflı kuşatma", soru1="Yaklaşık 50 bin kişi, 80 binden fazlasına karşı", soru2="Cannae'den sonra savaş 14 yıl daha sürdü", yemin="Polibios: Suriye kralı Antiokhos'a anlatmış", elci="Senato'nun gönderdiği yaşlı ve saygın bir heyet", rhone="Suyun genişliği ve akıntısı filleri ürküttü",
 alp="Yanlarında binlerce at ve yük hayvanı vardı", kabile="Kaynaklar en ağır kayıpların burada verildiğini yazar", patika="Ürken yük hayvanları kolu uçuruma sürüklüyordu", yolac="Livius: kaya ateş ve sirkeyle çatlatıldı, tartışmalı", ovayi="Orduyu iki gün dinlendirdi, geride kalanları bekledi",
 goz="Göz iltihabı kaptı, tedavi olacak yer yoktu", secim="Fabius'a 'Cunctator' dediler: oyalayan", nobetci="Geçidi bırakıp ışıkların peşine düştüler", gecit="Fabius gece karanlığında tuzaktan korktu, saldırmadı", depo="Kocaman bir orduyu beslemek artık daha zordu", cannae="Güney İtalya'da, bugünkü Barletta yakınlarında", gisgo2="Plutarkhos bu sözü Fabius'un hayatında aktarır", gulus="Askerler, komutanlarının rahatlığını gördü", moral="Hafif birlikler ve sapancılar en önde",
 direndi="Hannibal ve Mago da bu hattaydı", merkez="Geri çekilen hattın dağılmaması ona bağlıydı", dar="Birçok atlı yere inip yaya dövüştü", duvar="Bölükler her zamankinden sıkışık dizildi", sandi="Trebia'da merkezi gerçekten yarmışlardı", cuval="Arkadakiler öndekileri içeri itiyordu", kapandi="Sayıca az olan ordu, çok olanı kuşattı", sikis="Yalnızca dış sıradakiler dövüşebiliyordu", paullus2="Livius'ta ise bir taşın üstünde, kaçmayı reddeder",
 kayip0="Yazdıkları sayılar arasında 20 binden fazla fark var", sur="Kuşatma için makine, zaman ve erzak gerekirdi", bekledi="Esirler için fidye önerdi, elçi yolladı", karar="Cevabınızı yorumlara yazın", abone="Savaşlar, taktikler, komutanlar")


SERIT = dict(ad="Savaşın akışı", evre=["Atlılar", "Çarpışma", "Merkez çöküyor", "Kapan", "Çember"], paragraf=dict(g1=0, g2=1, g3=2, g4=2, h1=3, h2=3, h3=4, h4=4))   # savaş boyunca üstte duran ince akış şeridi (kart_ustu/kurgu ikinci katman olarak basar)


def kartlar():
    C = {}
    for a, v in KART.items():
        t, *r = v.split("|"); ad, m = r[0], r[-1]; L = m.split(";")
        if a == "sira": ad = "Bir gün sen, bir gün ben"
        if t[:4] == "isim": C[a] = dict(tur="isim", taraf=int(t[4]), ad=ad, satir=L, **({"sag": True} if t[4] == "1" else {}))
        elif t[:3] == "tek": C[a] = dict(tur="tek", ad=ad, satir=L, **({"buyuk": t[3:]} if t[3:] else {}))
        else: C[a] = dict(tur=t, ad=ad, alt=m, **({"ek": EK[a]} if t == "canli" else {}))
    C.update({a: {("not" if k == "not_" else k): x for k, x in v.items()} for a, v in DIGER.items()})
    for a in C:
        if C[a]["tur"] in ("canli", "zincir", "sayac", "saat", "ordu", "kesit", "kalan", "kiyas"): C[a]["olcek"] = 1.18
    C.update({"K_" + a: v for a, v in EKRAN.items()}); return C


def coz():
    """Her paragraf → [(tür, [klipler] ya da ad, kart, sn)]"""
    R = {}
    for s in P.split("\n"):
        i, r = s.split("|"); R[i] = []
        for x in r.split():
            t, ad, *sn = x.split(":"); ad, _, k = ad.partition("+"); R[i].append((t, ad.split(",") if t == "c" else ad, k, float(sn[0]) if sn else 4.9 * (ad.count(",") + 1)))
    return R


if __name__ == "__main__":
    B = os.path.dirname(os.path.abspath(__file__)); C = kartlar(); R = coz(); L = {x["id"]: x for x in json.load(open(B + "/hannibal_anlatim.json"))}; json.dump(C, open(B + "/hannibal_kartlar.json", "w"), ensure_ascii=False, indent=1)
    kl = [k for v in R.values() for t, a, _, _ in v if t == "c" for k in a]; ku = [c for v in R.values() for t, _, c, _ in v if t == "c"]
    assert list(R) == list(L), set(R) ^ set(L); assert len(kl) == len(set(kl)), "tekrar eden klip"; assert all(ku), "bilgisiz klip"; assert set(ku) == set(C) - {"K_" + a for a in EKRAN}, set(ku) ^ (set(C) - {"K_" + a for a in EKRAN}); assert len(ku) == len(set(ku))
    az = [(i, round(len(L[i]["metin"]) / 13.4 + .6, 1), round(sum(x[3] for x in v), 1)) for i, v in R.items()]; print(len(kl), "klip,", len(ku), "kart,", len(EKRAN), "tam ekran,", len(HARITA), "harita; eldeki sn", round(sum(x[2] for x in az))); print("kısa kalan:", [x for x in az if x[2] < x[1] - .3], "\nfazla:", [x for x in az if x[2] > x[1] + 4])
