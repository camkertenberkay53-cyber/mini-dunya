"""Google Flow'dan gelen klipleri (Drive cikti/flow/: s0xx*.mp4 ya da zip) filmdeki yerine koyar.
python flow_yerlestir.py CIKTI_KLASORU ISLER_KLASORU FLOW_KLASORU   — eskiler _eski'ye taşınır, klibin kendi sesi kullanılır.
Kesim (sn): 8 sn'lik kliplerin en iyi aralığı; anlatım daha uzunsa kurgu ağır çekimle doldurur."""
import json, os, re, shutil, subprocess, sys, zipfile
O, P, K = sys.argv[1:4]
KES = {"s066": (0.3, 9.7), "s044": (0.3, 9.7), "s003": (0.3, 9.7), "s075": (0.3, 9.6), "s093": (0.3, 9.6), "s084": (0.6, 9.6), "s061": (1.0, 7.2), "s006": (1.6, 7.8), "s004": (1.4, 8.0), "s085": (0.6, 6.6), "s045": (0.8, 7.8), "s070": (0.8, 7.6)}
AD = {"duel": "s066", "ascent": "s044", "turkmen": "s003", "qoyunlu": "s003", "clash": "s061", "cavalry": "s061", "banner": "s075", "steppe": "s093", "defeat": "s093", "sultan": "s084"}
os.makedirs("/content/flow", exist_ok=True)
for f in os.listdir(K):
    if f.lower().endswith(".zip"): zipfile.ZipFile(os.path.join(K, f)).extractall("/content/flow")
    elif f.lower().endswith(".mp4"): shutil.copy(os.path.join(K, f), "/content/flow")
sira = {c["ad"]: n for n, c in enumerate(json.load(open(P + "/is.json"))["cekimler"])}; os.makedirs(O + "/_eski", exist_ok=True)
for kok, _, ds in os.walk("/content/flow"):
    for f in sorted(ds):
        m = re.search(r"[su]\d{3}", f); ad = m.group(0) if m else next((v for k, v in AD.items() if k in f.lower()), None)
        if ad not in sira or not f.lower().endswith(".mp4"): print("eşleşmedi:", f); continue
        hd = f"{O}/{sira[ad]:02d}_{ad}.mp4"; bas, son = KES.get(ad, (0.1, 4.95)); y = os.path.join(kok, f)
        for e in (hd, f"{O}/_foley_{ad}.wav", f"{O}/_iyi_film_{ad}.mp4"):
            if os.path.exists(e): shutil.move(e, f"{O}/_eski/{os.path.basename(e)}.flow_oncesi")
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-ss", str(bas), "-to", str(son), "-i", y, "-vf", {"s093": "crop=iw:ih*0.86,", "s044": "crop=iw:ih*0.81,"}.get(ad, "") + "scale=1280:704:force_original_aspect_ratio=increase,crop=1280:704", "-c:v", "libx264", "-crf", "8", "-c:a", "aac", "-b:a", "256k", hd], check=True)
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", hd, "-vn", "-ac", "1", "-ar", "48000", f"{O}/_foley_{ad}.wav"])
        print("yerleşti:", ad, os.path.basename(hd), f"{son - bas:.1f} sn", flush=True)
