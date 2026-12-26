"""Çekime özel EVET/HAYIR soruları: "güzel mi" değil "atın içinden geçiyor mu". Herhangi bir EVET (güven ≥ 6) = klip bozuk.
python ai_motor/klip_sor.py PLAN.json KLASOR      KLASOR/<id>_<deneme>.mp4 → KLASOR/sorgu.json · anahtar yoksa ya da cevap gelmezse sonuç "insan" (geçti sayılmaz)"""
import base64, glob, json, os, re, subprocess, sys, tempfile, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from hakem import _anahtar, MODELLER
GENEL = ["Bir insan, at ya da nesne aniden beliriyor veya kayboluyor mu?", "Sahne kesilip başka bir yere ya da başka bir görüntüye geçiyor mu?", "Başlangıçta istenmeyen yeni kişiler ya da nesneler ekleniyor mu?"]


def sor(klip, S, a):
    k = tempfile.mkdtemp() + "/k.mp4"; subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", klip, "-vf", "scale='if(gt(iw,ih),960,-2)':'if(gt(iw,ih),-2,960)'", "-an", "-c:v", "libx264", "-crf", "24", k], check=True)
    m = ("You are a strict defect inspector for an AI-generated film clip. Watch every second, also the background and the last second. Answer each question separately about THIS clip. "
         "EVET means the defect is really visible. Give the second where it is clearest.\n" + "\n".join(f"{i + 1}. {q}" for i, q in enumerate(S)) + '\nReturn ONLY JSON: [{"no":1,"cevap":"EVET|HAYIR","guven":0-10,"saniye":0.0,"not":"kısa Türkçe"}]')
    g = {"contents": [{"parts": [{"inline_data": {"mime_type": "video/mp4", "data": base64.b64encode(open(k, "rb").read()).decode()}, "video_metadata": {"fps": 8}}, {"text": m}]}], "generationConfig": {"temperature": 0, "responseMimeType": "application/json"}}
    for md in MODELLER:
        try:
            r = urllib.request.Request(f"https://generativelanguage.googleapis.com/v1beta/models/{md}:generateContent", data=json.dumps(g).encode(), headers={"Content-Type": "application/json", "x-goog-api-key": a})
            c = json.loads(json.loads(urllib.request.urlopen(r, timeout=180).read())["candidates"][0]["content"]["parts"][0]["text"])
            if {int(x["no"]) for x in c} == set(range(1, len(S) + 1)): return c
        except Exception as h: print(md, type(h).__name__, str(h)[:120], file=sys.stderr)


def karar(c):
    if not c: return "insan"
    return "bozuk" if any(str(x["cevap"]).upper().startswith("E") and float(x.get("guven", 10)) >= 6 for x in c) else "temiz"


if __name__ == "__main__":
    P = {x["id"]: x for x in json.load(open(sys.argv[1]))["cekim"]}; K = sys.argv[2]; a = _anahtar(); R = {}
    for y in sorted(glob.glob(K + "/*.mp4")):
        ad = os.path.basename(y)[:-4]; i = re.split("_", ad)[0]
        if i not in P: continue
        S = P[i]["sor"] + GENEL; c = sor(y, S, a) if a else None; R[ad] = dict(karar=karar(c), evet=[dict(soru=S[int(x["no"]) - 1], sn=x.get("saniye"), aciklama=x.get("not")) for x in c or [] if str(x["cevap"]).upper().startswith("E")])
        print(ad, R[ad]["karar"], *[f"· {e['soru']} ({e['sn']} sn)" for e in R[ad]["evet"]], flush=True); json.dump(R, open(K + "/sorgu.json", "w"), ensure_ascii=False, indent=1)
