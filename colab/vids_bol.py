"""Google Vids'ten tek dosya halinde Drive'a aktarılan klipleri böler ve filmdeki yerine koyar.
python vids_bol.py AKTARIM.mp4 CIKTI_KLASORU ISLER_KLASORU 'u092 u028 - ...'   ('-' = kullanılmayan klip; her klip eşit uzunlukta)"""
import json, os, shutil, subprocess, sys
V, O, P, L = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4].split()
sn = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", V], capture_output=True, text=True).stdout); b = sn / len(L)
sira = {c["ad"]: n for n, c in enumerate(json.load(open(P + "/is.json"))["cekimler"])}; os.makedirs(O + "/_eski", exist_ok=True); print("toplam", sn, "klip", b)
for k, ad in enumerate(L):
    if ad == "-": continue
    hd = f"{O}/{sira.get(ad, 201 + k):02d}_{ad}.mp4"
    for e in (hd, f"{O}/_foley_{ad}.wav", f"{O}/_iyi_film_{ad}.mp4"):
        if os.path.exists(e): shutil.move(e, f"{O}/_eski/{os.path.basename(e)}.vids_oncesi")
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-ss", f"{k * b + 0.12:.3f}", "-t", f"{b - 0.24:.3f}", "-i", V, "-vf", "scale=1280:704:force_original_aspect_ratio=increase,crop=1280:704", "-c:v", "libx264", "-crf", "8", "-c:a", "aac", "-b:a", "256k", hd], check=True)
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", hd, "-vn", "-ac", "1", "-ar", "48000", f"{O}/_foley_{ad}.wav"])
    print("yerleşti", ad, flush=True)
