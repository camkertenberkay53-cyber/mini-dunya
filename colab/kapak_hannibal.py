"""Hannibal kapakları (Drakula'dan farklı düzen: kuş bakışı çember / bölünmüş kare / fil kolu). python3 colab/kapak_hannibal.py KARE_KOKU CIKTI_KLASORU"""
import os
exec(open(os.path.dirname(os.path.abspath(__file__)) + "/kapak_drakula.py", encoding="utf-8").read().split("\nG = []")[0])
def bol(a, b, ust=.60, alt=.44):
    """çapraz bölünmüş iki sahne, arada ince altın çizgi"""
    m = Image.new("L", (W, H)); ImageDraw.Draw(m).polygon([(0, 0), (W * ust, 0), (W * alt, H), (0, H)], fill=255); T = b.copy(); T.paste(a, (0, 0), m); ImageDraw.Draw(T).line([(W * ust, 0), (W * alt, H)], fill=ALTIN, width=10); return T
G = []
for ek, (h, a1, a2, b1, c1, c2) in dict(TR=("HANNİBAL", "8 LEJYON", "1 TUZAK", "ROMA'NIN KÂBUSU", "ALPLERİ FİLLERLE AŞTI", "CANNAE · MÖ 216"), EN=("HANNIBAL", "8 LEGIONS", "1 TRAP", "ROME'S NIGHTMARE", "ELEPHANTS OVER THE ALPS", "CANNAE · 216 BC")).items():
    T = karart(ham("cember_kus", False, 1.35), lambda x, y: .85 * np.clip((.30 - y) / .22, 0, 1) + .75 * np.clip((y - .80) / .16, 0, 1)); yaz(T, h, W / 2, 150, 250, KREM, 1600); yaz(T, a1, 480, 980, 150, KIZIL, 760); yaz(T, a2, 1330, 980, 150, ALTIN, 700); G.append(bitir(T, "1_" + ek))
    T = bol(ham("hannibal_merkez", False, 1.5, (.22, .0, .80, .58)).transform((W, H), Image.AFFINE, (1, 0, 420, 0, 1, 0)), ham("cember_kus", False, 1.3, (.1, .05, .95, .9))); T = karart(T, lambda x, y: .85 * np.clip((y - .60) / .25, 0, 1)); yaz(T, h, W / 2, 830, 270, KREM, 1700); yaz(T, b1, W / 2, 1000, 105, KIZIL, 1500); G.append(bitir(T, "2_" + ek))
    T = karart(ham("fil_kolu", False, 1.5), lambda x, y: .8 * np.clip((.34 - y) / .28, 0, 1) + .8 * np.clip((y - .80) / .16, 0, 1)); yaz(T, h, W / 2, 165, 270, KREM, 1700); yaz(T, c1, W / 2, 985, 110, ALTIN, 1500); G.append(bitir(T, "3_" + ek))
s = Image.new("RGB", (1920, 730)); [s.paste(q.resize((636, 358), Image.LANCZOS), (642 * (i % 3), 365 * (i // 3))) for i, q in enumerate(G)]; s.save(C + "/hepsi.jpg", quality=92)
