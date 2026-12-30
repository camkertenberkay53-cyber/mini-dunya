"""Kiralık makinede küçük aktarım sunucusu: tarayıcıdan kare ve plan alır, klip ve kontrol sayfası verir. Adresin başındaki BT_TOK bilinmeden hiçbir şey açılmaz."""
import json, os, re, subprocess, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs
T = os.environ["BT_TOK"]; assert len(T) >= 20
K = "/content/bt"; YER = {"ses": K + "/ses", "kare": K + "/ham", "klip": K + "/klip", "sayfa": K + "/sayfa"}
TUR = {"mp4": "video/mp4", "jpg": "image/jpeg", "tar": "application/x-tar", "log": "text/plain; charset=utf-8"}
for d in [*YER.values(), K + "/is"]: os.makedirs(d, exist_ok=True)


class S(BaseHTTPRequestHandler):
    def log_message(self, *a): pass

    def ver(self, kod, b=b"", tur="application/json", ek=()):
        self.send_response(kod); self.send_header("Content-Type", tur); self.send_header("Content-Length", str(len(b)))
        for a, d in (("Access-Control-Allow-Origin", "https://flow.google.com"), ("Access-Control-Allow-Methods", "GET,PUT,POST,OPTIONS"), ("Access-Control-Allow-Headers", "content-type"), *ek): self.send_header(a, d)
        self.end_headers(); self.wfile.write(b)

    def yol(self):
        u = urlparse(self.path); p = u.path.strip("/").split("/")
        return (p[1:], parse_qs(u.query)) if p[0] == T else (None, None)

    def do_OPTIONS(self): self.ver(204)

    def govde(self):
        n = int(self.headers.get("Content-Length") or 0); return self.rfile.read(n) if 0 < n < 60_000_000 else b""

    def do_PUT(self):
        p, _ = self.yol()
        if p and len(p) == 2 and p[0] == "klip" and re.fullmatch(r"muzik_\w+_1\.mp4", p[1]):      # başka makinede bestelenen müzik
            b = self.govde(); g = f"{YER['klip']}/.{p[1]}"; open(g, "wb").write(b); os.replace(g, f"{YER['klip']}/{p[1]}"); return self.ver(200, json.dumps({"boyut": len(b)}).encode())
        if p and len(p) == 2 and p[0] == "ses" and re.fullmatch(r"[\w-]+\.wav", p[1]):      # konuşma sahnesinin sesi
            b = self.govde(); open(f"{YER['ses']}/{p[1]}", "wb").write(b); return self.ver(200, json.dumps({"boyut": len(b)}).encode())
        if not p or len(p) != 2 or p[0] != "kare" or not re.fullmatch(r"[\w-]+", p[1]): return self.ver(404)
        b = self.govde(); g = f"{YER['kare']}/.{p[1]}"; open(g, "wb").write(b); os.replace(g, f"{YER['kare']}/{p[1]}"); self.ver(200, json.dumps({"boyut": len(b)}).encode())

    def do_POST(self):
        p, q = self.yol()
        if p == ["plan"]:
            j = json.loads(self.govde()); f = f"{K}/is/{int(time.time() * 1000)}.json"; open(f + ".g", "w").write(json.dumps(j)); os.replace(f + ".g", f); return self.ver(200, b'{"tamam":1}')
        if p == ["sure"]:
            open(K + "/bitis", "w").write(str(int(time.time() + min(180, int(q["dk"][0])) * 60))); return self.ver(200, b'{"tamam":1}')
        if p == ["iptal"]:      # sıradaki planları durdurur, biten klipler kalır
            for f in os.listdir(K + "/is"):
                if f.endswith(".json"): os.replace(f"{K}/is/{f}", f"{K}/is/{f}.iptal")
            subprocess.run(["pkill", "-f", "konusma.py|ltx_surekli|ltx_parti|ltx_pipelines|muzik_uret|acestep|_film_muzik|ACE-Step"]); return self.ver(200, b'{"tamam":1}')
        if p == ["guncelle"]:      # depodaki yeni işçi ve sunucu
            self.ver(200, b'{"tamam":1}'); subprocess.run("cd /content/bt2 && git fetch -q --depth 1 origin bilgi-topu && git reset -q --hard FETCH_HEAD; cd /content/ortak && git fetch -q --depth 1 origin ortak-motor && git reset -q --hard FETCH_HEAD; pkill -f bilgi_topu/isci.py; sleep 1", shell=True); os._exit(0)
        if p == ["sil"]: open(K + "/bitis", "w").write("0"); return self.ver(200, b'{"tamam":1}')
        self.ver(404)

    def do_GET(self):
        p, _ = self.yol()
        if p == ["durum"]:
            l = open("/content/pod.log", errors="replace").read()[-1500:] if os.path.exists("/content/pod.log") else ""
            kalan = int(open(K + "/bitis").read()) - time.time() if os.path.exists(K + "/bitis") else 0
            return self.ver(200, json.dumps({"kalan_dk": round(kalan / 60), **{k: sorted(f for f in os.listdir(d) if f[0] != ".") for k, d in YER.items()}, "log": l}, ensure_ascii=False).encode())
        if p and len(p) == 2 and p[0] in ("klip", "sayfa") and re.fullmatch(r"[\w-]+\.(mp4|jpg|tar)", p[1]) and os.path.exists(f"{YER[p[0]]}/{p[1]}"):
            f = f"{YER[p[0]]}/{p[1]}"; b = open(f, "rb").read(); r = re.match(r"bytes=(\d+)-(\d*)", self.headers.get("Range", "")); t = TUR[p[1].rsplit(".", 1)[1]]
            if r: a = int(r[1]); s = int(r[2] or len(b) - 1); return self.ver(206, b[a:s + 1], t, (("Content-Range", f"bytes {a}-{s}/{len(b)}"), ("Accept-Ranges", "bytes")))
            self.ver(200, b, t, (("Accept-Ranges", "bytes"),))
            if p[1].startswith("FILM"): open(f"{K}/verildi_{p[1]}", "w").write("1")
            return
        self.ver(404)


if __name__ == "__main__": ThreadingHTTPServer(("0.0.0.0", int(os.environ.get("BT_PORT", 8000))), S).serve_forever()
