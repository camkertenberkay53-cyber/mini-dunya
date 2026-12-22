"""Görsel hakem (Gemini görme modeli): başlangıç karesi adaylarını puanlar, en iyisi seçilir.
Ölçüt: canlı-çekim gerçekliği (oyun/CGI görünümü cezalı), anatomi bozukluğu (el, yüz, at bacağı), dönem doğruluğu
(modern nesne yok), sinematik kompozisyon (ön/orta/arka plan derinliği, boş ova değil), istemle uyum, net/berrak ışık.
Anahtar: GEMINI_API_KEY ya da /root/.gemini_anahtar. Anahtar/kota yoksa None döner (çağıran ilk adayı kullanır).
Kullanım (modül): puanla(jpg_yolu, istem) -> {"puan": 0-10, ...} | None"""
import base64, json, os, urllib.request

MODELLER = [m for m in os.environ.get("HAKEM_MODELLER", "gemini-flash-latest,gemini-pro-latest,gemini-flash-lite-latest").split(",") if m]
SORU = """You are a strict film-quality judge for a historical war documentary that must look like real live-action
cinema, NOT a video game (Total War / Mount & Blade look is a failure). Judge the image against the intended shot:
"{istem}"
Return ONLY JSON: {{"gercekcilik":0-10,"oyun_gorunumu":0-10,"anatomi":0-10,"donem":0-10,"kompozisyon":0-10,
"istem_uyumu":0-10,"isik":0-10,"sorunlar":["short english notes"]}}
gercekcilik=photographic live-action realism; oyun_gorunumu=how much it looks like a game/CGI (10=very game-like);
anatomi=hands, faces, horse legs, weapons intact; donem=no modern objects, period-plausible armor;
kompozisyon=cinematic depth with rich foreground/midground/background (empty flat plain = low);
isik=clear natural light, not hazy/yellow/washed out."""


def _anahtar():
    a = os.environ.get("GEMINI_API_KEY")
    if not a and os.path.exists("/root/.gemini_anahtar"):
        a = open("/root/.gemini_anahtar").read().strip()
    return a


def puanla(yol, istem):
    a = _anahtar()
    if not a:
        return None
    govde = {"contents": [{"parts": [{"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(open(yol, "rb").read()).decode()}},
                                     {"text": SORU.format(istem=istem[:900])}]}],
             "generationConfig": {"temperature": 0, "responseMimeType": "application/json"}}
    for m in MODELLER:
        try:
            r = urllib.request.Request(f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent",
                                       data=json.dumps(govde).encode(), headers={"Content-Type": "application/json", "x-goog-api-key": a})
            j = json.loads(urllib.request.urlopen(r, timeout=60).read())
            p = json.loads(j["candidates"][0]["content"]["parts"][0]["text"])
            g = lambda k: float(p.get(k, 5))
            p["puan"] = round(0.25 * g("gercekcilik") + 0.15 * (10 - g("oyun_gorunumu")) + 0.15 * g("anatomi") + 0.1 * g("donem")
                              + 0.15 * g("kompozisyon") + 0.1 * g("istem_uyumu") + 0.1 * g("isik"), 2)
            p["model"] = m
            return p
        except Exception as e:   # model yok/kota → sıradaki; hiçbiri olmazsa None
            last = e
    print("hakem kullanılamadı:", type(last).__name__, str(last)[:120], flush=True)
    return None


KIMLIK_SORU = """Image 1 is a frame from a historical film. Image 2 is the reference portrait of the character "{ad}".
Does the main person matching this character in image 1 look like the SAME person as in image 2 (face shape, beard,
age, headwear, costume colours)? Also judge whether image 1 is still a clean, photorealistic film frame.
Return ONLY JSON: {{"benzerlik":0-10,"temiz":0-10,"not":"short english note"}}
benzerlik = identity match (10 = clearly the same person); temiz = no artefacts, no pasted look, natural lighting."""


def kimlik(yol, ref_yol, ad):
    """Karakter tutarlılığı: kare ile referans portre aynı kişi mi? {"benzerlik":0-10,"temiz":0-10} | None"""
    a = _anahtar()
    if not a:
        return None
    oku = lambda y: base64.b64encode(open(y, "rb").read()).decode()
    govde = {"contents": [{"parts": [{"inline_data": {"mime_type": "image/jpeg", "data": oku(yol)}},
                                     {"inline_data": {"mime_type": "image/jpeg", "data": oku(ref_yol)}},
                                     {"text": KIMLIK_SORU.format(ad=ad)}]}],
             "generationConfig": {"temperature": 0, "responseMimeType": "application/json"}}
    for m in MODELLER:
        try:
            r = urllib.request.Request(f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent",
                                       data=json.dumps(govde).encode(), headers={"Content-Type": "application/json", "x-goog-api-key": a})
            j = json.loads(urllib.request.urlopen(r, timeout=60).read())
            p = json.loads(j["candidates"][0]["content"]["parts"][0]["text"])
            p["benzerlik"] = float(p.get("benzerlik", 0)); p["temiz"] = float(p.get("temiz", 0))
            return p
        except Exception:
            continue
    return None


if __name__ == "__main__":
    import sys
    print(json.dumps(puanla(sys.argv[1], sys.argv[2]), ensure_ascii=False))
