"""Fatih ve Drakula 1462, anlatım taslağı (27 Aralık). Kaynak: Heper 2023 (DergiPark), Târgovişte gece baskını derlemesi. Tartışmalı sayılar 'anlatılır' diliyle.
Kan/kazık görüntüsü YOK: orman sahnesi sis, siluet ve askerlerin yüzünden anlatılır."""
import json, os
S = """a1|gergin|Bin dört yüz altmış iki, Haziran. Gece yarısına az kalmış. Eflak topraklarında, binlerce çadırın arasında ateşler sönüyor.
a2|gergin|Ormanın kenarında atlılar bekliyor. Hiçbiri konuşmuyor. Başlarındaki adamın tek bir hedefi var: bu geceden sonra Fatih Sultan Mehmed'in yaşamaması.
a3|destansi|O adamı dünya, yüzyıllar sonra bir vampir adıyla tanıyacak: Drakula. Osmanlı ise ona çoktan başka bir isim vermişti. Kazıklı Voyvoda.
a4|merak|Peki bir zamanlar Osmanlı topraklarında yetişen bu prens, neden padişahın çadırına yürüdü? Ve o gece gerçekten ne oldu?
b1|sakin|Hikâye yirmi yıl önce başlar. Eflak, Osmanlı ile Macaristan arasında sıkışmış küçük bir ülkedir. Voyvoda Drakul, sadakatinin karşılığı olarak iki oğlunu Osmanlı'ya rehin verir: Vlad ve Radu.
b2|merak|İki kardeş aynı yolu yürümez. Radu, Osmanlı'ya bağlı kalır. Vlad ise yıllar süren esaretten, içinde büyüyen bir öfkeyle ayrılır.
b2b|sakin|Haritaya bakalım. Güneyde Osmanlı, kuzeyde Karpat Dağları ve onların ardında Macaristan. İkisinin arasında Eflak. Aradaki sınırı tek bir şey çizer: Tuna. Bu savaşın tamamı, o nehrin kimin elinde olduğuyla ilgiliydi.
b3|sakin|Bin dört yüz elli altıda Vlad, Eflak tahtına oturur. İlk yıllarda haracını öder, sınır sakindir. Ama gözü artık başka bir ittifaktadır: Macar kralı.
b4|gergin|Sonra haraç kesilir. İstanbul'dan gelen çağrılar cevapsız kalır. Fatih, Niğbolu Beyi Hamza'yı gönderir. Görünürde bu bir görüşmedir. Bazı kaynaklara göre ise asıl emir, Vlad'ı yakalamaktır.
b5|gergin|Buluşma yerine giden yol, dar bir geçitten geçiyordu. Vlad orada bekliyordu. Hamza Bey ve yanındakiler esir alındı. Vlad, mektubunda bundan sonrasını kendi anlatır: Osmanlı kıyafeti giydi, Yergöğü Kalesi'nin kapısına geldi ve kapıyı açtırdı.
c1|gergin|Kış öyle serttir ki Tuna baştan başa donar. Vlad, atlılarını buzun üstünden karşıya geçirir. Kıyıdaki Osmanlı köyleri ve iskeleleri birer birer yanar.
c2|huzunlu|Vlad, Macar kralına yazdığı mektupta öldürdüklerini tek tek saydırdığını anlatır. Verdiği sayı yirmi üç binin üzerindedir. Aralarında siviller de vardı.
c3|destansi|Bu, artık bir sınır kavgası değildi. İstanbul'u alalı henüz dokuz yıl olmuştu. Fatih Sultan Mehmed, ordusunu topladı.
c4|merak|Vlad'ın hesabı büyük ihtimalle şuydu: Tuna kıyısındaki iskeleler yanarsa, büyük bir ordu nehri geçemez. Zaman kazanacak, Macar kralı da yardıma gelecekti. Hesabın ikinci yarısı hiç gerçekleşmedi. Macar ordusu gelmedi.
d1|sakin|Kaç asker yürüdü? Dönemin kaynakları yüz elli binden üç yüz bine kadar sayılar verir. Bugünün bazı tarihçileri ise çok daha azını, kırk bin civarını düşünür. Kesin olan şu: Vlad'ın gücü bunun yanında küçüktü.
d2|merak|Vlad'ın elinde birkaç on bin kişi vardı. Çoğu köylü, çoğu çoban. Açık bir ovada bu orduyla kazanamazdı. O da ovada savaşmamaya karar verdi.
d3|gergin|Önce Tuna geçilmeliydi. Karşı kıyıda Vlad bekliyordu. Bir gece, yeniçeriler seksen kadar kayığa bindi ve sessizce nehre açıldı.
d4|gergin|Kıyıya çıkar çıkmaz hendek kazdılar, mızraklarını toprağa dayadılar. Eflak atlıları üzerlerine geldi. Yüzlerce yeniçeri düştü. Ama siperler tutundu.
d5|destansi|Fatih, topların karşıya geçirilmesini emretti. Yüz yirmi kadar top konuşmaya başladığında Vlad geri çekildi. Tuna geçilmişti.
e1|merak|Sonra garip bir sessizlik başladı. Ordu yürüyor, ama kimseyle karşılaşmıyordu.
e2|gergin|Köyler boştu. Tarlalar yanmıştı. Kuyular zehirlenmişti. Vlad, kendi ülkesini düşmanına yem olmasın diye çöle çevirmişti.
e3|gergin|Haziran sıcağında günlerce yürüdüler. Geride kalan küçük birlikler, ormandan çıkan atlılarca vuruluyordu. Görünen bir ordu yoktu. Ama herkes izlendiğini biliyordu.
f1|destansi|On yedi Haziran akşamı ordu, başkent Târgovişte yakınlarında durdu. Ordugâhın çevresine hendekler kazıldı, kazıklar çakıldı, develer dizildi. Tam ortaya padişahın otağı kuruldu.
f2|merak|Bir kaynağa göre Vlad, gündüz kılık değiştirip bu ordugâhın içinde dolaştı. Fatih'in çadırının yerini kendi gözleriyle görmek istiyordu. Doğru mu, bilmiyoruz. Ama o gece, nereye gideceğini bilen bir adam gibi saldırdı.
f2b|sakin|Planı basitti. Kuvvetini ikiye böldü. Bir kol kendisiyle girecek, ikincisi öbür yandan vuracaktı. Kalabalık bir orduyu gece yenmek için onu yenmeniz gerekmez. Başındaki hükümdara ulaşmanız yeter.
f2c|sakin|Ama Osmanlı ordugâhı rastgele kurulmuş bir çadır kalabalığı değildi. Dışta hafif birlikler, içeride kapıkulu askerleri, en ortada otağ vardı. Dışarıdan gelen biri, padişaha ulaşmak için bütün bu halkaları tek tek geçmek zorundaydı.
f3|gergin|Gün batımından üç saat sonra, karanlık bir anda meşalelerle doldu. Yedi bin, belki on bin atlı, borular çalarak çadırların arasına daldı.
f4|gergin|Ordugâh karıştı. Uykudan fırlayanlar, dostla düşmanı ayıramıyordu. Çünkü saldırganların bir kısmı Osmanlı kıyafeti giymişti.
f5|destansi|Vlad, adamlarını tek bir noktaya sürdü. Büyük bir çadır. Önünde nöbetçiler. Fatih orada olmalıydı.
f6|merak|Ama orada değildi. Karanlıkta yanlış çadıra yönelmişlerdi. Orası padişahın değil, vezirleri Mahmud Paşa ile İshak Paşa'nın çadırıydı.
f7|destansi|Kaybedilen o birkaç dakika her şeyi değiştirdi. Yeniçeriler, otağın çevresinde saf tuttu. Hiç kimse yerini terk etmedi. Ve Vlad, Fatih'e bir daha o kadar yaklaşamadı.
f8|gergin|İkinci kol ise hiç gelmedi. Bazı kaynaklar bunun suçunu, komutanlarından Galeş'in cesaretini yitirmesine yükler. Vlad, düşman ordugâhının ortasında yalnız kalmıştı. Artık mesele Fatih'i öldürmek değil, oradan çıkabilmekti.
g1|sakin|Çarpışma sabaha kadar sürdü. Gün ağarırken Vlad, kalan adamlarıyla ormana çekildi. Kayıplar üzerine anlatılanlar birbirini tutmaz. Osmanlı tarihçileri baskının püskürtüldüğünü yazar, Batılı kaynaklar ağır kayıptan söz eder.
g2|gergin|Ama tartışılmayan bir şey var: Fatih Sultan Mehmed hayattaydı. Ve geri dönmedi. Ertesi sabah ordu, Târgovişte'ye doğru yürüdü.
g3|sakin|Baskın neden başarısız oldu? Karanlık, Vlad'ın en büyük silahıydı. Ama aynı karanlık, ona hedefini şaşırttı. İkinci kol gelmedi. Ve en önemlisi, Osmanlı askeri panikle dağılmadı. Bir kaynağa göre Fatih, gece çadırlardan çıkılmasını önceden yasaklamıştı. Kargaşa, bir bozguna dönüşmedi.
h1|huzunlu|Şehrin kapıları açıktı. İçeride kimse yoktu. Kaynaklar, yolda gördükleri manzaranın en cesur askerleri bile susturduğunu anlatır. Vlad'ın kurbanları, yol boyunca bir orman gibi dizilmişti.
h2|huzunlu|Aralarında, o görüşmeden geri dönmeyen Hamza Bey de vardı. Fatih'in onları indirtip toprağa verdirdiği anlatılır.
h3|merak|Bu, bir ordunun değil, korkunun savaşıydı. Vlad, düşmanının dönüp gitmesini istiyordu. Fatih ise savaşı kılıçla değil, başka bir yoldan bitirecekti.
i1|destansi|O yolun adı Radu'ydu. Vlad'ın kardeşi. Yıllardır Osmanlı'nın yanında, sessizce bekleyen prens.
i2|sakin|Fatih, Radu'yu Eflak'ta bıraktı. Radu boyarlara tek bir şey önerdi: barış. Savaştan, yangından ve kendi voyvodalarından yorulan boyarlar, birer birer onun yanına geçti.
i3|gergin|Birkaç ay önce bütün Eflak'ı ayağa kaldıran Vlad, şimdi kendi ülkesinde yalnızdı. Dağlara, Macar kralına sığındı. Ama kral onu karşılamadı. Tutukladı.
j1|sakin|Drakula, yaklaşık on iki yıl esir kaldı. Bin dört yüz yetmiş altıda tahtına bir kez daha döndü. Birkaç ay geçmeden öldürüldü.
j2|merak|Yüzyıllar sonra bir yazar, onun adını bir romana verdi. Gerçek adam unutuldu, efsane kaldı.
j3|destansi|O gece karanlıkta yanlış çadıra giren atlılar, tarihi değiştirebilirdi. Değiştiremediler. Fatih Sultan Mehmed, on dokuz yıl daha hüküm sürdü."""
L = [dict(zip(("id", "ton", "metin"), x.split("|"))) for x in S.split("\n")]
if __name__ == "__main__":
    json.dump(L, open(os.path.dirname(os.path.abspath(__file__)) + "/drakula_anlatim.json", "w"), ensure_ascii=False, indent=1); k = sum(len(x["metin"].split()) for x in L); h = sum(len(x["metin"]) for x in L); print(len(L), "paragraf", k, "kelime", round(h / 13.4 / 60, 1), "dk")
