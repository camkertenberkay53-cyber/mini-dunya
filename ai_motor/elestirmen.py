"""YAPAY ZEKÂ ELEŞTİRMEN: biten filmi Gemini baştan sona İZLER (görüntü + ses) ve bölüm bölüm not verir.
Bakılanlar: yapay zekâ bozukluğu (eriyen yüz/el/at, titreme), oyun/CGI görünümü, anlatım-görüntü uyumsuzluğu,
dönem hatası (modern nesne), sıkıcı/uzun bölüm, ses dengesi (anlatım müzikte boğuluyor mu), kanca gücü (ilk 60 sn).
Çıktı: KURGU_DIZINI/elestiri.json + elestiri.md. 'yeniden' işaretli VİDEO çekimlerinin adları yeniden.json'a yazılır:
motor.py YENIDEN_LISTE ile o çekimleri yeni tohumla bir kez daha üretir (yalnız eleştirmenin bozuk bulduğu çekimler).
Kullanım: python ai_motor/elestirmen.py FILM.mp4 KURGU_DIZINI [EN_COK_YENIDEN=6]"""
import json, os, re, sys, time

FILM, KDIZ = sys.argv[1], sys.argv[2]
EN_COK = int(sys.argv[3]) if len(sys.argv) > 3 else 6
MODEL = os.environ.get("ELESTIRMEN_MODEL", "gemini-flash-latest")

ISTEM = """You are a demanding film critic and editor reviewing a Turkish cinematic history documentary (target: looks like
real live-action cinema, NOT a video game). Watch the WHOLE video with audio. Sections (start-end seconds, type, id):
{bolumler}
For EACH section return a verdict. Return ONLY JSON:
{{"genel_puan":0-10,"kanca_puani":0-10,"ses_dengesi":"short Turkish note","en_iyi_anlar":["..."],
 "bolumler":[{{"no":index,"puan":0-10,"sorunlar":["short Turkish notes"],"karar":"tamam|yeniden|kisalt|ses"}}],
 "genel_oneriler":["max 6 short Turkish suggestions"]}}
karar=yeniden ONLY for video sections with clear AI artifacts (melting faces/hands/horses, flicker, morphing),
game/CGI look, or modern objects. kisalt=too long/boring. ses=narration/music/effects balance problem."""


def anahtar():
    a = os.environ.get("GEMINI_API_KEY")
    if not a and os.path.exists("/root/.gemini_anahtar"):
        a = open("/root/.gemini_anahtar").read().strip()
    return a


def main():
    from google import genai
    R = json.load(open(os.path.join(KDIZ, "rapor.json")))
    B = R["bolumler"]
    liste = "\n".join(f"{i}: {b['bas']:.1f}-{b['son']:.1f} {b['tip']} {b.get('ad') or ''}" for i, b in enumerate(B))
    client = genai.Client(api_key=anahtar())
    f = client.files.upload(file=FILM)
    for _ in range(120):                                  # video işlenene kadar bekle
        f = client.files.get(name=f.name)
        if f.state.name == "ACTIVE":
            break
        if f.state.name == "FAILED":
            sys.exit("video işlenemedi")
        time.sleep(5)
    r = client.models.generate_content(model=MODEL, contents=[f, ISTEM.format(bolumler=liste)],
                                       config={"response_mime_type": "application/json", "temperature": 0.2})
    E = json.loads(re.sub(r"^```(?:json)?\s*|\s*```$", "", r.text.strip()))
    json.dump(E, open(os.path.join(KDIZ, "elestiri.json"), "w"), ensure_ascii=False, indent=1)
    yeniden = []
    for x in sorted(E.get("bolumler", []), key=lambda x: x.get("puan", 10)):
        i = x.get("no")
        if x.get("karar") == "yeniden" and isinstance(i, int) and i < len(B) and B[i]["tip"] == "klip" and len(yeniden) < EN_COK:
            yeniden.append(B[i]["ad"])
    json.dump(yeniden, open(os.path.join(KDIZ, "yeniden.json"), "w"), ensure_ascii=False)
    md = [f"# Eleştiri — genel {E.get('genel_puan')}/10, kanca {E.get('kanca_puani')}/10", f"Ses: {E.get('ses_dengesi', '')}", ""]
    md += [f"- **{x.get('no')}** ({x.get('puan')}/10, {x.get('karar')}): " + "; ".join(x.get("sorunlar", [])) for x in E.get("bolumler", [])]
    md += ["", "## Öneriler"] + [f"- {o}" for o in E.get("genel_oneriler", [])]
    open(os.path.join(KDIZ, "elestiri.md"), "w").write("\n".join(md))
    try:
        client.files.delete(name=f.name)
    except Exception:
        pass
    print(f"ELESTIRI_TAMAM genel={E.get('genel_puan')} kanca={E.get('kanca_puani')} yeniden={yeniden}", flush=True)


if __name__ == "__main__":
    main()
