"""Yayın paketi: bölüm saatlerini gerçek film süresinden yazar. python3 colab/hannibal_yayin.py CIKTI.txt"""
import json, sys
S = {x["id"]: x["bas"] + 1.5 for x in json.load(open("/content/his/anlatim_sure.json"))}; S["a1"] = 0
B = [("a1", "Az olan, çok olana karşı", "The few against the many"), ("b1", "Kartaca'da bir yemin", "An oath in Carthage"), ("b3", "Kimsenin beklemediği yol", "The road no one expected"), ("c1", "Alpler ve 37 fil", "The Alps and 37 elephants"), ("d1", "Trebia ve Trasimene", "Trebia and Trasimene"), ("d4", "2000 öküzle kaçış", "Escape with 2,000 oxen"), ("e1", "Sekiz lejyon", "Eight legions"), ("f1", "Tuzak kuruluyor", "Setting the trap"), ("g1", "Cannae Savaşı", "The Battle of Cannae"), ("h1", "Çember kapanıyor", "The circle closes"), ("i1", "Kaç kişi öldü?", "How many died?"), ("i2", "Roma'ya neden yürümedi?", "Why not march on Rome?"), ("j1", "Zama ve son", "Zama and the end")]
b = lambda k: "\n".join(f"{int(S[i[0]]) // 60}:{int(S[i[0]]) % 60:02d} {i[k]}" for i in B)
open(sys.argv[1], "w").write(f"""BAŞLIK: Hannibal ve Cannae Savaşı | Roma'yı Yutan Tuzak
YAYIN: 2 Ocak 2027 Cumartesi 19:00   KAPAK: 2_TR.jpg (İngilizce: 2_EN.jpg)

AÇIKLAMA
MÖ 216, Cannae. Roma o güne kadarki en büyük ordularından birini topladı. Karşısında daha az askeri olan bir adam vardı: Hannibal. Akşam olduğunda Roma ordusu çemberin içindeydi.

Bu filmde Hannibal'ın Alpleri filleriyle nasıl aştığını, 2000 öküzle bir tuzaktan nasıl kurtulduğunu ve az askerle çok olanı nasıl kuşattığını izleyeceksiniz.

Bölümler
{b(1)}

Kaynaklar üzerine: Polibios, Livius ve Plutarkhos'un sayıları birbirini tutmaz. Bu yüzden rakamları kaynağıyla ya da aralık olarak verdik, tek kaynakta geçen sahneleri filmde belirttik.

Görüntüler yapay zekâ ile üretilmiş temsilî canlandırmadır. İngilizce ses ve altyazı ayarlardan seçilebilir.
English audio and subtitles available in settings.

Yeni savaş filmlerini kaçırmamak için abone olun.

#Hannibal #Cannae #Tarih

ETİKETLER
hannibal, cannae savaşı, hannibal barca, kartaca, roma imparatorluğu, pön savaşları, savaş belgeseli, tarih belgeseli, alpler filler, skipio, battle of cannae, hannibal barca documentary, second punic war

ENGLISH
Title: Hannibal and the Battle of Cannae | The Trap That Swallowed Rome
Description: 216 BC. Rome gathers one of its largest armies ever. Facing it, with fewer men, stands Hannibal. This is the story of the Alps, the elephants, the two thousand oxen and the most famous encirclement in history, told from Polybius, Livy and Plutarch. Scenes are AI-generated reconstructions.

Chapters
{b(2)}

SABİT YORUM: Siz Hannibal'ın yerinde olsaydınız, o akşam Roma'ya yürür müydünüz?

SHORTS
fil   | 31 Aralık 12:30 | Hannibal Filleri Nehirden Nasıl Geçirdi? | How Did Hannibal Get Elephants Across a River?
okuz  | 1 Ocak 12:30    | Hannibal Bu Tuzaktan 2000 Öküzle Kurtuldu | Hannibal Escaped This Trap With 2,000 Oxen
tuzak | 2 Ocak 12:30    | Hannibal Az Askerle Roma'yı Nasıl Kuşattı? | How Hannibal Encircled a Bigger Roman Army
""")
