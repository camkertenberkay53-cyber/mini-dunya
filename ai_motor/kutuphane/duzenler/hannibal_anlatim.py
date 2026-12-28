"""Hannibal ve Cannae (MÖ 216), anlatım taslağı (28 Aralık). Kaynak: Polybios 3 (özellikle 107-118), Livius 21-23; modern alt tahminler ayrıca söylenir.
Sınır: kapanış kartı dahil 9 dakikayı geçmez. Kan görüntüsü yok. Kesin olmayan her şey 'anlatılır / kaynaklara göre' diye söylenir."""
import json, os
S = """a1|gergin|Bu ordu, düşmanının neredeyse iki katı. Ama akşam olduğunda, ondan geriye neredeyse hiçbir şey kalmayacak.
a2|gergin|Çünkü karşısında, bir gözü görmeyen, otuz yaşlarında bir adam var. Adı Hannibal. Ve Roma, bu sabah tam da onun istediği yere yürüyor.
a3|destansi|Milattan önce iki yüz on altı, iki Ağustos. Güney İtalya'da, Cannae ovası. Burada kurulan tuzak, iki bin yıl sonra bile harp okullarında anlatılıyor.
a4|merak|Peki az olan, çok olanı nasıl çembere aldı? Ve bu kadar büyük bir zafer, savaşı neden kazandırmadı?
b1|sakin|Hikâye bir yeminle başlar. Zengin ticaret şehri Kartaca, Roma'ya karşı ilk büyük savaşı kaybetmiştir. Anlatılana göre komutan Hamilkar, dokuz yaşındaki oğluna bir söz verdirir: Roma'ya asla dost olmayacaksın.
b2|sakin|Batı Akdeniz'de iki güç vardı. Güneyde Kartaca, kuzeyde Roma. Denizler artık Roma'nındı. Hannibal, İtalya'ya gemiyle çıkamazdı.
b2b|gergin|Kıvılcım İspanya'da çaktı. Hannibal, Roma'nın dostu Saguntum'u kuşattı ve sekiz ay sonra aldı. Roma elçileri Kartaca'ya geldi. Livius'un anlattığına göre elçi, cübbesinin kıvrımını tutup sordu: Burada savaş da var, barış da. Hangisini istersiniz? Siz seçin, dediler. Elçi savaşı seçti.
b3|destansi|O da kimsenin beklemediği yolu seçti. İspanya'dan yürüyecek, Galya'yı aşacak ve İtalya'ya kuzeyden inecekti. Arada dev bir duvar vardı: Alpler.
b4|sakin|İlk büyük engel Rhône Nehri'ydi. Filler suya girmek istemiyordu. Askerler dev sallar kurdu ve üstlerini toprakla kapladı. Filler, hâlâ karada yürüdüklerini sandı.
c1|gergin|Sonbahar gelmişti. Kırk bini aşkın asker, binlerce at ve otuz yedi savaş fili dağa tırmanmaya başladı.
c2|gergin|Dar patikalarda dağ kabileleri, yukarıdan üzerlerine kaya yuvarlıyordu. Atlar ürküyor, yükler uçuruma gidiyordu.
c3|gergin|Dokuzuncu gün zirveye vardılar. Sonra kar başladı. Asıl zorluk inişteydi. Yol çökmüştü. Askerler, filler geçebilsin diye kayanın içinden günlerce yeni bir yol açtı.
c4|huzunlu|Ovaya indiklerinde, dağa tırmanan ordunun neredeyse yarısı yoktu. Geriye yirmi bin yaya ve altı bin atlı kalmıştı. Ama Hannibal artık İtalya'daydı.
d1|destansi|Roma, onu durdurmak için ordular gönderdi. Hannibal ilkini Trebia'da, buz gibi bir nehrin kıyısında yendi. İkincisini Trasimene Gölü'nde, sisin içinde pusuya düşürdü.
d2|sakin|Bedeli ağırdı. Bir bataklığı geçerken hastalandı ve bir gözünü kaybetti. Fillerinin neredeyse hepsi ilk kışta öldü. Bundan sonra filleriyle değil, aklıyla kazanacaktı.
d4|gergin|Roma, başına yaşlı ve sabırlı bir komutan getirdi: Fabius. Savaşmıyor, sadece bekliyordu. Bir gün Hannibal'ı bir vadide kıstırdı. Hannibal o gece, iki bin öküzün boynuzuna yanan çıralar bağlattı. Işıkları kaçan ordu sanan nöbetçiler, geçidi bıraktı. Hannibal o geçitten çıkıp gitti.
d3|merak|Roma'nın sabrı taştı. Halk artık beklemek değil, bu işi tek bir günde bitirmek istiyordu. Hannibal'ın istediği de tam olarak buydu.
e1|sakin|Senato, daha önce hiç yapılmamış bir şeyi yaptı: aynı anda sekiz lejyon. Müttefiklerle birlikte, seksen bin yaya ve altı bin atlı. Bazı tarihçiler daha azını, elli bin civarını düşünür.
e2|gergin|Hannibal ise Cannae'deki erzak deposunu ele geçirdi. Romalıların ekmeğini almış, onları kendi seçtiği ovaya çağırmıştı.
e3|merak|Roma ordusunda iki konsül vardı ve komuta her gün el değiştiriyordu. Paullus temkinliydi. Varro saldırmak istiyordu. O sabah sıra Varro'daydı.
f1|sakin|Varro'nun planı basitti: ağırlık. Lejyonları her zamankinden daha dar ve daha derin dizdi. Hannibal'ın merkezini bir koçbaşı gibi delip geçecekti.
f2|merak|Hannibal ise tam da buna izin verdi. Merkeze Galyalıları ve İberleri koydu. Hattı düz değil, düşmana doğru kavisli dizdi. Uzatılmış bir yem gibi.
f3|sakin|En sağlam askerlerini, Afrikalı piyadeyi, iki uca ve biraz geriye sakladı. Üzerlerinde, Romalılardan aldıkları zırhlar vardı. Kendisi ise en tehlikeli yerde, merkezde duruyordu. Tuzak hazırdı.
f4|merak|Plutarkhos'un anlattığına göre, Gisgo adında bir subay düşmanın kalabalığına bakıp ürktü. Hannibal ona döndü: Bir şeyi fark etmedin, dedi. Bu kadar insanın içinde, adı Gisgo olan tek bir kişi yok. Subaylar güldü. O gülüş, bütün orduya yayıldı.
g1|gergin|Savaş, nehir kıyısında atlılarla başladı. Yer o kadar dardı ki kimse manevra yapamıyordu. Hannibal'ın atlıları, Roma süvarisini kısa sürede dağıttı.
g2|destansi|Sonra lejyonlar yürüdü. On binlerce kalkan, tek bir duvar gibi ilerledi.
g3|gergin|Merkez direndi. Sonra yavaş yavaş geri çekilmeye başladı. Öne çıkan kavis düzleşti, ardından içeri doğru çöktü. Romalılar kazandıklarını sandı ve daha da yüklendi.
g4|merak|Oysa her adımda, çuvalın içine biraz daha giriyorlardı.
h1|destansi|İşte o an, iki uçtaki Afrikalılar içeri döndü. Lejyonların sağında ve solunda, aynı anda, hiç yorulmamış birlikler belirdi.
h2|gergin|Hasdrubal'ın atlıları ise ovayı boydan boya geçti, Roma'nın öbür kanadını da kaçırdı ve geri döndü. Şimdi lejyonların tam arkasındaydılar.
h3|destansi|Çember kapandı.
h4|huzunlu|İçeridekiler öyle sıkışmıştı ki çoğu kılıcını bile kaldıramıyordu. Kalabalık olmak, artık Roma'nın gücü değil, tuzağıydı. Bu, saatlerce sürdü.
h5|huzunlu|Konsül Paullus savaş alanında öldü. Livius'a göre seksen senatör de geri dönmedi. Varro ise bir avuç atlıyla kaçtı.
i1|sakin|Kaç kişi öldü? Polibios yetmiş bin der, Livius kırk sekiz bin. Bugün otuz bine kadar inen tahminler var. En düşüğü bile, tek bir gün için akıl almaz bir sayıdır.
i2|gergin|Süvari komutanı Maharbal, hemen Roma'ya yürümek istedi. Hannibal kabul etmedi. Livius, Maharbal'ın şu cevabını aktarır: Kazanmayı biliyorsun Hannibal. Ama zaferi kullanmayı bilmiyorsun.
i2b|sakin|Hannibal'ın kardeşi Mago, zafer haberini Kartaca'ya götürdü. Livius'a göre, senatonun zeminine avuç avuç altın yüzük döktü. Savaş alanında kalan Romalı soyluların yüzükleri.
i3|merak|Haksız mıydı? Roma'nın kalın surları vardı, Hannibal'ın ise kuşatma makineleri yoktu. O, Roma'nın barış istemesini bekledi. Böyle bir yenilgiden sonra herkes isterdi.
i4|destansi|Roma istemedi. Esirlerini geri satın almayı bile reddetti. Binlerce köleyi silahlandırdı ve yeni lejyonlar kurdu.
j1|sakin|Hannibal, on yıldan uzun süre daha İtalya'da kaldı. Ama Roma, bir daha onun seçtiği bir ovaya böyle inmedi.
j2|destansi|Cannae'den sağ çıkan genç bir subay ise o günü unutmadı. Adı Skipio'ydu. On dört yıl sonra Zama'da, Hannibal'ı kendi silahıyla yendi: arkadan gelen atlılarla.
j3|merak|Hannibal, tarihin en kusursuz tuzaklarından birini kurdu. Ama bir ovayı kazanmak başka, bir savaşı bitirmek başkaydı. Siz onun yerinde olsaydınız, o akşam Roma'ya yürür müydünüz?"""
L = [dict(zip(("id", "ton", "metin"), x.split("|"))) for x in S.split("\n")]
if __name__ == "__main__":
    json.dump(L, open(os.path.dirname(os.path.abspath(__file__)) + "/hannibal_anlatim.json", "w"), ensure_ascii=False, indent=1); k = sum(len(x["metin"].split()) for x in L); h = sum(len(x["metin"]) for x in L); print(len(L), "paragraf", k, "kelime", round(h / 13.4 / 60, 2), "dk ses,", round((h / 13.4 + .6 * len(L) + 6) / 60, 2), "dk film")
