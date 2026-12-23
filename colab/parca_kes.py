"""Bozuk anı atılan klipler ve ikinci plan (ek) klipleri: python parca_kes.py CIKTI ISLER FLOW_YEREL"""
import glob, json, os, shutil, subprocess, sys
O, P, Y = sys.argv[1:4]
sys.argv = [sys.argv[0], O, P, "/content/bos"]
PARCA = {"s066": ("s066", [(0.9, 4.2, 1, .5, .5), (7.3, 9.8, 1.45, .12, .1)]), "s070": ("s070", [(0.3, 2.95, 1, .5, .5), (5.35, 7.9, 1.3, .5, .75)]), "e_duello": ("s066", [(0.0, 2.45, 1, .5, .5)])}
sira = {c["ad"]: n for n, c in enumerate(json.load(open(P + "/is.json"))["cekimler"])}
for ad, (kay, ps) in PARCA.items():
    g = glob.glob(f"{Y}/{kay}_*.mp4")[0]; hd = f"{O}/{sira.get(ad, 230):02d}_{ad}.mp4"; f = []
    for n, (a, b, z, x, y) in enumerate(ps):
        f.append(f"[0:v]trim={a}:{b},setpts=PTS-STARTPTS,crop=iw/{z}:ih/{z}:(iw-iw/{z})*{x}:(ih-ih/{z})*{y},scale=1280:704:force_original_aspect_ratio=increase:flags=lanczos,crop=1280:704,setsar=1[v{n}];[0:a]atrim={a}:{b},asetpts=PTS-STARTPTS[a{n}]")
    fc = ";".join(f) + ";" + "".join(f"[v{n}][a{n}]" for n in range(len(ps))) + f"concat=n={len(ps)}:v=1:a=1[v][a]"
    for e in (f"{O}/_iyi_film_{ad}.mp4",):
        if os.path.exists(e): os.remove(e)
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", g, "-filter_complex", fc, "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-crf", "8", "-c:a", "aac", "-b:a", "256k", hd], check=True)
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", hd, "-vn", "-ac", "1", "-ar", "48000", f"{O}/_foley_{ad}.wav"]); print("yerleşti", ad, flush=True)
n = f"{O}/231_e_nehir.mp4"; shutil.copyfile(f"{O}/_eski/27_s027.mp4.flow_oncesi", n); os.utime(n); print("yerleşti e_nehir")
