"""Hangi bölümde klip anlatımdan kısa kalıyor (aşırı ağır çekim)? python sure_bak.py film.json KLASOR film.log"""
import glob, json, re, subprocess, sys
sys.path.insert(0, "ai_motor"); import film_kurgu
B = film_kurgu.diyalog_ac(json.load(open(sys.argv[1]))["bolumler"]); K = sys.argv[2]
A = {int(m[1]) - 1: float(m[2]) for m in re.finditer(r"\[(\d+)/132\] .*\(anlatım ([\d.]+)\)", open(sys.argv[3]).read())}
su = lambda p: float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", p], capture_output=True, text=True).stdout or 0)
for i, b in enumerate(B):
    k = glob.glob(f"{K}/[0-9]*_{b.get('dosya', '#')}.mp4"); d = su(k[0]) if k else 0; a = A.get(i, 0); h = a + 1.05
    if b.get("tip") == "konusma" or not d: continue
    if h / d > 1.25 or b.get("atla"): print(i, b["dosya"], "ATLA" if b.get("atla") else f"{h:.1f}/{d:.1f}={h/d:.2f}", b.get("anlatim", "")[:62], flush=True)
