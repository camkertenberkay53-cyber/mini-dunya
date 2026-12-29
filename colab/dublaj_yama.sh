# Ankara dublajını metin düzeltmesinden sonra terminalden yeniler (sesler ve Demucs önbellekten; saniyeler sürer)
cd /content/bt3 && git fetch -q --depth 1 origin bilgi-topu && git checkout -q origin/bilgi-topu -- ai_motor/kutuphane/dublaj colab
python3 - <<'P'
import json
D = json.load(open("ankara_en.json")); E = json.load(open("ai_motor/kutuphane/dublaj/ankara_anlatim_en.json")); assert len(E) == len(D["satir"])
for s, x in zip(D["satir"], E): s["metin"] = x["metin"]
json.dump(D, open("ankara_en.json", "w"), ensure_ascii=False, indent=1)
P
DINLE=0 python3 -u colab/dublaj.py ankara_en.json /content/ankara_v3.mp4 /content/drive/MyDrive/BILGI_TOPU/2_ANKARA_1402/6_INGILIZCE && cp ankara_en.json /content/drive/MyDrive/BILGI_TOPU/2_ANKARA_1402/6_INGILIZCE/
