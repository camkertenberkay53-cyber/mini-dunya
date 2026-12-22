"""Ok/mızrak koruması (Malazgirt'te görülen hata: oklar havada zincir/merdiven gibi birbirine yapışık kıvrılıyordu).
İş dosyasında ok/yay/mızrak geçen video istemlerine fiziksel tarif eklenir, negatif listeye bağlı-ok yapıları eklenir.
Kullanım: python ai_motor/ok_koruma.py IS.json [IS2.json ...]"""
import json, re, sys

EK = (" Arrows are few, thin and fast: each arrow flies separately on its own straight path and disappears quickly; "
      "no chain, line or ladder of connected arrows in the sky.")
NEG = ("chain of arrows, connected arrows, ladder of arrows, rope of arrows, snake-like arrow structure, "
       "arrows hanging in the air, writhing arrows, floating spears")
for yol in sys.argv[1:]:
    J = json.load(open(yol)); n = 0
    for c in J["cekimler"]:
        if c.get("sadece_kare") or not c.get("istem") or "Arrows are few" in c["istem"]:
            continue
        if re.search(r"\b(arrow|arrows|volley|archer|archers|bow|bows|horse archer)\b", c["istem"], re.I):
            c["istem"] = c["istem"].rstrip() + EK; n += 1
    if NEG not in J.get("negatif", ""):
        J["negatif"] = (J.get("negatif", "") + ", " + NEG).strip(", ")
    json.dump(J, open(yol, "w"), ensure_ascii=False, indent=1)
    print(f"OK_KORUMA {yol}: {n} çekim istemi güçlendirildi, negatif güncellendi", flush=True)
