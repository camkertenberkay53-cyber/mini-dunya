"""Hangi bölümde klip anlatımdan kısa kalıyor (ağır çekim / donma riski)? python sure_bak.py film.json KLASOR KURGU_DIZINI"""
import glob, json, os, re, subprocess, sys
B = json.load(open(sys.argv[1]))["bolumler"]; K, D = sys.argv[2:4]
su = lambda p: float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", p], capture_output=True, text=True).stdout or 0)
sys.path.insert(0, "ai_motor"); import film_kurgu
B = film_kurgu.diyalog_ac(B) if hasattr(film_kurgu, "diyalog_ac") else B
for i, b in enumerate(B):
    w = f"{D}/b{i:02d}.wav"; a = su(w) if os.path.exists(w) else 0
    k = glob.glob(f"{K}/[0-9]*_{b.get('dosya', '#')}.mp4"); d = su(k[0]) if k else 0
    h = max(d, a + 1.05 if a else 0)
    if d and h / d > 1.3 or b.get("atla") and d: print(i, b["tip"], b.get("dosya"), "ATLA" if b.get("atla") else "", f"anl {a:.1f} klip {d:.1f} oran {h/d:.2f}", b.get("anlatim", "")[:70], flush=True)
