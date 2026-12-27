"""Fatih ve Drakula 1462: sahne listesi (27 Aralık). Satır: paragraf | parçalar. Parça türleri:
 c:KOD = klip (~5 sn) · H:ad = harita (8 sn) · K:ad = tam ekran bilgi ekranı (8-9 sn) · klip sonunda +ad = klibin üstüne bilgi yazısı.
Kullanıcı kararı: Ankara'daki bilgi ekranları bu filmde daha sık (27 Aralık 13:29). Sahne akarken de bilgi: "canli" türü, görüntüyü kapatmayan ince şerit (kullanıcı, 27 Aralık 14:10). teke_* = birebir dövüş: GERÇEK HIZDA, ağır çekim yok (DOVUS istemi). Kan ve kazık görüntüsü yok; h1 sis, siluet ve yüzlerle anlatılır."""
import json, os
P = """a1|c:gece_ordugah+eflak c:sonen_ates
a2|c:orman_atli c:pusu_genis+pusu c:nefes_buhari
a3|c:vlad_yuz+vlad c:vlad_siluet c:pelerin
a4|c:fatih_otag+fatih c:ordugah_kus+soru
b1|c:edirne_saray c:iki_cocuk+rehin c:saray_avlu
b2|c:radu_genc+radu c:vlad_ayrilis c:iki_yol
b2b|H:uc_devlet:11.5 c:tuna_genis+tuna
b3|c:vlad_taht+taht c:sinir_koy c:macar_elci+macar
b4|c:bos_sandik+harac c:ulak c:hamza_yola+hamza
b5|c:gecit_pusu+gecit H:yergogu c:kale_kapi c:kapi_acilir+yergogu2
c1|c:buz_tuna+donmus c:buz_atli c:iskele_duman+iskele
c2|c:mektup_yaz K:mektup
c3|c:divan c:ordu_toplanma+sefer c:topcu_yol+topcu
c4|H:vlad_hesap:12 c:macar_bos+gelmedi
d1|c:ordu_kol c:ordu_genis K:kac_kisi
d2|c:eflak_koylu c:coban c:eflak_orman+gerilla
d3|H:tuna_gecis c:kayik_gece+kayik
d4|c:siper_kaz c:eflak_hucum c:mizrak_hat+siper c:teke_kiyi
d5|c:top_gecis+top120 c:top_ates c:ordu_gecer+gecildi
e1|c:bos_yol c:sessiz_kol+gunler
e2|c:bos_koy+yanik c:yanik_tarla c:kuyu+susuz
e3|c:sicak_yuruyus H:yanik_ulke c:orman_goz+izlen
f1|c:ordugah_kurulus+targoviste c:hendek_kazik c:ota_kurulus
f2|c:kilik c:golge_yuruyus c:vlad_bakar c:ordugah_ici+kaynak
f2b|H:baskin_plani:10 c:iki_kol+ikikol
f2c|K:ordugah_duzeni c:yeniceri_nobet c:ota_genis+otag
f3|c:mesale_yan+baskin c:gece_akin+kacatli c:cadir_arasi
f4|c:uyanan_asker c:kargasa_kus+kilik2 c:teke_cadir
f5|c:buyuk_cadir c:vlad_atli+hedef
f6|c:yanlis_cadir+vezir c:mahmud_pasa+mahmud c:vlad_saskin
f7|c:yeniceri_saf+saf c:teke_yeniceri c:ota_koruma H:baskin_gercek
f8|c:bos_orman+gales c:ikinci_kol c:vlad_cember+cember c:vlad_bakis
g1|c:teke_safak c:safak_duman+safak c:ormana_cekilis K:kayip
g2|c:fatih_safak c:sabah_yuruyus+devam
g3|K:neden:14.8 c:sabah_ordugah c:yeniceri_yuz
h1|c:acik_kapi+bos_sehir c:sisli_yol c:susan_asker
h2|c:defin+defin2 c:hamza_sancak
h3|c:fatih_dusunce+karar c:kaftan c:sisli_ova+abone
i1|c:radu_atli+radu2 c:radu_yakin
i2|H:radu_yayilma c:boyar_toplanti+boyar c:radu_boyar+baris
i3|c:vlad_dag c:karpat+siginma c:tutuklama+tutsak
j1|c:kule+kule2 K:yillar
j2|c:eski_kitap+roman c:bos_kale
j3|c:gece_son c:otag_isik c:fatih_ordu+son"""
KART = dict(  # klip üstü yazılar: tür, ad, satırlar
 eflak="tarih|Eflak|17 Haziran 1462 · gece yarısına doğru", vlad="isim1|III. Vlad Drakula|Eflak voyvodası;Osmanlı'daki adı: Kazıklı Voyvoda", fatih="isim0|Fatih Sultan Mehmed|Osmanlı padişahı, 30 yaşında;İstanbul'un fethinden 9 yıl sonra",
 rehin="tarih|Edirne|1440'lar · Vlad ve Radu rehin", radu="isim0|Güzel Radu|Vlad'ın kardeşi;Osmanlı'nın yanında kaldı", taht="tarih|Târgovişte|1456 · Vlad Eflak tahtında", harac="tek|Haraç|Eflak'ın her yıl;Osmanlı'ya ödediği vergi", hamza="isim0|Hamza Bey|Niğbolu sancak beyi",
 donmus="tarih|Tuna|Kış 1461-1462 · nehir baştan başa dondu", sefer="tarih|Sefer|Bahar 1462 · ordu Eflak'a yürüyor", gerilla="tek|Vlad'ın yolu|Savaştan kaç,;yorgun olanı vur", siper="tek|Neden hendek?|Atlı hendeği aşamaz,;mızrağa yanaşamaz", top120="tek120|Top|Yaklaşık sayı;Tuna'nın karşısına geçti",
 yanik="tek|Yanık toprak|Düşmana yiyecek, su;ve yem bırakmamak", targoviste="tarih|Târgovişte yakınları|17 Haziran 1462 · akşam", kaynak="not|Kılık değiştirme|Tek kaynakta geçer, kesin değildir", baskin="tarih|Gece baskını|Gün batımından üç saat sonra", vezir="tek|Yanlış çadır|Mahmud Paşa ile;İshak Paşa'nın çadırları", mahmud="isim0|Mahmud Paşa|Sadrazam",
 gales="isim1|Galeş|Gelmeyen ikinci kolun komutanı;bazı kaynaklara göre", bos_sehir="tarih|Târgovişte|Haziran 1462 · kapılar açık, şehir boş", radu2="isim0|Radu|Eflak'ın yeni voyvodası", baris="tek|Radu'nun teklifi|Barış, düşük haraç,;evine dönmek", tutsak="tarih|Karpatlar|Kasım 1462 · Vlad tutuklandı", pusu="canli|Eflak atlıları|7.000 - 10.000 atlı, meşaleler sönük", soru="canli|Osmanlı ordugâhı|Fatih'in otağı tam ortada", tuna="canli|Tuna|İki dünya arasındaki sınır", macar="isim1|Matthias Corvinus|Macar kralı;Vlad'ın beklediği müttefik", gecit="canli|Dar geçit|Hamza Bey'in yolu burada kesildi", yergogu2="canli|Yergöğü Kalesi|Kılık değiştirerek alındı", iskele="canli|Yanan iskeleler|Amaç: ordunun nehri geçememesi",
 topcu="canli|Topçu birliği|Tuna geçişinin anahtarı", gelmedi="canli|Macar yardımı|Hiç gelmedi", kayik="tek80|Kayık|Yaklaşık sayı;gecenin karanlığında", gecildi="canli|Tuna geçildi|Haziran 1462 başı", gunler="canli|Yürüyüş|Altı günden uzun, karşılarında kimse yok", susuz="canli|Su yok|Kuyular kullanılamaz hâlde", izlen="canli|Gerilla|Koldan ayrılan küçük birlikler hedefte", ikikol="canli|Plan|Biri saldıracak, öbürü arkadan vuracak", otag="canli|Hedef|Padişahın otağı",
 kacatli="canli|Baskın başladı|Meşale, boru sesi, dört yandan atlı", kilik2="canli|Kim kim?|Saldıranların bir kısmı Osmanlı kıyafetinde", hedef="canli|Vlad'ın hedefi|Tek çadır, tek kişi", saf="canli|Yeniçeriler|Otağın çevresinde saf tuttu", cember="canli|Çember daralıyor|İkinci kol hâlâ yok", safak="canli|Şafak|Saatler süren çarpışma bitti", devam="canli|Târgovişte'ye doğru|Ordu geri dönmedi", defin2="canli|Hamza Bey ve arkadaşları|Toprağa verildi",
 karar="canli|Yeni plan|Kılıç değil, Radu", boyar="tek|Boyar|Eflak'ın toprak;sahibi soyluları", siginma="canli|Vlad'ın kaçışı|Karpatlar üzerinden Macar topraklarına", kule2="canli|Vişegrad|Yaklaşık 12 yıl esaret", abone="canli|Abone ol|Çarşamba ve pazar 19:00: yeni savaş filmi", son="canli|1481|Fatih'in saltanatının son yılı", roman="tek1897|Dracula|Bram Stoker'ın romanı")
DOVUS = "two fighters only, real-time full speed, fast sharp footwork, quick parry and counter, blades meet once or twice, abrupt weight shifts, handheld camera, short shutter, crisp motion, no slow motion, no floating movement, no blood, bodies stay separate"  # birebir dövüş; kurguda 1,5-2,5 sn kesilir, art arda iki açı
EKRAN = dict(  # tam ekran bilgi animasyonları (kart.py türleri: sayi, liste, yillar, durum, duzen)
 mektup=dict(tur="liste", baslik="Vlad'ın mektubu", alt="11 Şubat 1462 · Macar kralına", madde=[["Sayı", "23.000'den fazla insan", "öldürdüğünü yazdı"], ["Liste", "Kasaba kasaba,", "köy köy döküm"], ["Şüphe", "Kendi iddiası,", "doğrulanamıyor"]]),
 kac_kisi=dict(tur="sayi", baslik="Kaç kişiydiler?", alt="Kaynaklar anlaşamıyor", ordular=[["Osmanlı", "40.000 - 150.000", "Yeniçeri, sipahi, topçu"], ["Eflak", "20.000 - 30.000", "Çoğu köylü ve çoban"]], uyari="Dönem kaynaklarında 300.000 diyen de var; kesin değildir"),
 ordugah_duzeni=dict(tur="duzen", baslik="Osmanlı ordugâhı", halka=["Hendek, kazık, develer", "Hafif birlikler", "Kapıkulu askerleri", "Otağ-ı hümayun"]),
 kayip=dict(tur="durum", baslik="Kim kazandı?", alt="Kaynaklar farklı söylüyor", satir=[["Aşıkpaşazade, Neşri", "Baskın püskürtüldü"], ["Batılı anlatılar", "Osmanlı kaybı ağır"], ["Halkokondil", "İki taraf da az kayıp verdi"]]),
 neden=dict(tur="liste", baslik="Baskın neden başarısız oldu?", alt="17-18 Haziran 1462", madde=[["Yanlış çadır", "Karanlık hedefi", "şaşırttı"], ["Gelmeyen kol", "Vlad yalnız", "kaldı"], ["Dağılmayan ordu", "Yeniçeriler", "saf tuttu"]]),
 yillar=dict(tur="yillar", baslik="Drakula'nın sonu", yil=[["1462", "Tutuklandı"], ["1476", "Tahta döndü, öldürüldü"], ["1897", "Romana adını verdi"]]))
HARITA = dict(uc_devlet="Osmanlı, Eflak, Macaristan; Tuna ve Karpat çizgisi", yergogu="Hamza'nın yolu ve Yergöğü pususu", vlad_hesap="yanan iskeleler ve gelmeyen Macar yardımı", tuna_gecis="Niğbolu karşısından gece geçişi, 80 kayık, top yerleri", yanik_ulke="Tuna'dan Târgovişte'ye yürüyüş, boşalan köyler",
 baskin_plani="iki kol, hedef otağ", baskin_gercek="gerçekte olan: tek kol, vezir çadırları, geri dönüş", radu_yayilma="Radu'ya geçen boyarlar, Vlad'ın Braşov'a çekilişi")
def kartlar():
    """KART + EKRAN → bilgi_kart.py biçimi."""
    C = {}
    for a, v in KART.items():
        t, ad, m = v.split("|"); L = m.split(";")
        if t[:4] == "isim": C[a] = dict(tur="isim", taraf=int(t[4]), ad=ad, satir=L, **({"sag": True} if t[4] == "1" else {}))
        elif t[:3] == "tek": C[a] = dict(tur="tek", ad=ad, satir=L, **({"buyuk": t[3:]} if t[3:] else {}))
        else: C[a] = dict(tur="tarih" if t == "tarih" else "canli", ad=ad, alt=m)
    for a, e in EKRAN.items():
        k = dict(tur=e["tur"], baslik=e["baslik"], **({"alt": e["alt"]} if e.get("alt") else {}))
        if e["tur"] == "liste": k["madde"] = [dict(ad=x[0], satir=x[1:], ac=.9 + 1.2 * i) for i, x in enumerate(e["madde"])]
        elif e["tur"] == "sayi": k["ordular"] = [dict(taraf=i, ad=x[0], aralik=x[1], sayi=int(x[1].split(" - ")[1].replace(".", "")), satir=x[2:]) for i, x in enumerate(e["ordular"])]; k["not"] = e["uyari"]
        elif e["tur"] == "durum": k["tur"] = "liste"; k["madde"] = [dict(ad=x[0], satir=x[1:], ac=.9 + 1.2 * i) for i, x in enumerate(e["satir"])]
        elif e["tur"] == "duzen": k["halka"] = e["halka"]
        elif e["tur"] == "yillar": k["tur"] = "cizelge"; k["aralik"] = [0, len(e["yil"]) - 1]; k["yillar"] = [dict(yil=i, yazi=x[0], satir=x[1:], ac=.9 + 1.3 * i) for i, x in enumerate(e["yil"])]
        C["K_" + a] = k
    return C


ZEMIN = dict(mektup="macar_elci,mektup_yaz", kac_kisi="ordu_kol,ordu_genis", ordugah_duzeni="ordugah_ici,ota_genis", kayip="safak_duman,ormana_cekilis", neden="sabah_ordugah,cadir_arasi,vlad_saskin", yillar="kule,karpat")   # tam ekran bilginin arkasında buğulu akan klipler


def kurgu():
    """P → kurgu2.py planı. teke_* (birebir dövüş) gerçek hızda 2,4 sn kesilir."""
    C = {}
    for s in P.split("\n"):
        i, r = s.split("|"); o = []
        for x in r.split():
            t, ad, *sn = x.split(":")
            if t == "c": k, a, y = ad.partition("+"); o.append(k + (":0.5-2.9" if k.startswith("teke_") else "") + a + y)
            elif t == "H": o.append("H:" + ad)
            else: o.append(f"K:K_{ad}:{sn[0] if sn else 8.5}:{ZEMIN[ad]}")
        C[i] = " ".join(o)
    return C


if __name__ == "__main__":
    B = os.path.dirname(os.path.abspath(__file__)); json.dump(kartlar(), open(B + "/drakula_kartlar.json", "w"), ensure_ascii=False, indent=1); json.dump(kurgu(), open(B + "/drakula_kurgu2.json", "w"), ensure_ascii=False, indent=1); L = {x["id"]: x for x in json.load(open(B + "/drakula_anlatim.json"))}; S = {}; T = dict(c=0, H=0, K=0); az = []
    for s in P.split("\n"):
        i, r = s.split("|"); S[i] = r.split(); n = 0
        for x in S[i]:
            t, ad, *sn = x.split(":"); T[t] += 1; ad, *k = ad.split("+"); n += float(sn[0]) if sn else dict(c=4.9, H=8, K=8.5)[t]; assert t != "K" or ad in EKRAN, ad; assert t != "H" or ad in HARITA, ad; assert all(q in KART for q in k), k
        g = len(L[i]["metin"]) / 13.4 + .6
        if n < g - .3 or n > g + 6: az.append((i, round(g, 1), round(n, 1)))
    assert list(S) == list(L), set(L) ^ set(S); c = [x.split(":")[1].split("+")[0] for r in S.values() for x in r if x[0] == "c"]; assert len(c) == len(set(c)), "tekrar eden klip"
    print(T, "klip üstü yazı", sum("+" in x for r in S.values() for x in r), "yazı tanımlı", len(KART), "\nuymayan (paragraf, gereken sn, eldeki sn):", az)
