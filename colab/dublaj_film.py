"""İngilizce ses + iki altyazı, her film için. python3 colab/dublaj_film.py drakula FILM.mp4 CIKTI_KLASORU [ses]   'ses': yalnız İngilizce anlatımı üretip saklar (film beklenmez)
Türkçe filmin sesinden anlatım ayrılır, yerine aynı anlatıcının İngilizcesi konur (colab/dublaj.py)."""
import json, os, re, subprocess, sys
ad, film, C = sys.argv[1:4]; IS = os.environ.get("IS_DIR", f"/content/drive/MyDrive/BILGI_TOPU/motor/isler/{ad}_1462"); os.makedirs(C, exist_ok=True); oku = lambda y: json.load(open(y))
S = oku(IS + "/anlatim_sure.json"); E = oku(f"ai_motor/kutuphane/dublaj/{ad}_anlatim_en.json"); T = {x["id"]: x["metin"] for x in oku(f"ai_motor/kutuphane/duzenler/{ad}_anlatim.json")}; tam = os.path.basename(IS)
assert [x["id"] for x in S] == [x["id"] for x in E], "İngilizce metnin sırası Türkçeyle aynı değil"; b = [x["bas"] + 1.5 for x in S] + [S[-1]["bas"] + S[-1]["sure"] + 3.5]
D = dict(film=tam, sure=b[-1], dil="en", konusma=[], satir=[dict(bas=round(b[i], 2), son=round(b[i + 1], 2), ton=x["ton"], metin=x["metin"]) for i, x in enumerate(E)]); j = f"{C}/{tam}_en.json"; json.dump(D, open(j, "w"), ensure_ascii=False, indent=1)
z = lambda t: "%02d:%02d:%02d,%03d" % (t // 3600, t % 3600 // 60, t % 60, round(t % 1 * 1000) % 1000); L = []
for x in S:                                                    # Türkçe altyazı: paragraf cümlelere bölünür, süre harf sayısına göre dağılır
    P = []
    for c in re.split(r"(?<=[.!?:])\s+", T[x["id"]]):
        while len(c) > 84: k = c.rfind(" ", 0, 84); P.append(c[:k]); c = c[k + 1:]
        P.append(c)
    t = x["bas"] + 1.5; h = sum(map(len, P))
    for c in P: u = t + x["sure"] * len(c) / h; L.append((t, u, c)); t = u
open(f"{C}/{tam}_TR.srt", "w").write("".join(f"{i + 1}\n{z(a)} --> {z(u)}\n{c}\n\n" for i, (a, u, c) in enumerate(L)))
subprocess.run([sys.executable, "-u", "colab/dublaj.py", j, film, C], env=dict(os.environ, **({"YALNIZ_SES": "1"} if len(sys.argv) > 4 else {})))
