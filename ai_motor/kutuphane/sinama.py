"""Kütüphane süzgeçlerinin sınaması: python sinama.py"""
import kutuphane as k
def red(f, *a, **b):
    try: f(*a, **b); return False
    except (ValueError, KeyError): return True
S = [
 ("Pearl Harbor: Zero geçer", not red(k.istem, "pearl_harbor", "zero", gok="yag_dumani")),
 ("Pearl Harbor: Spitfire reddedilir", red(k.istem, "pearl_harbor", "spitfire")),
 ("Pearl Harbor: kar reddedilir", red(k.istem, "pearl_harbor", "zero", gok="kar")),
 ("Pearl Harbor: gece reddedilir", red(k.istem, "pearl_harbor", "zero", gok="ay_isigi")),
 ("Pearl Harbor: ABD uçak gemisi limanda değildi", "abd_ucak_gemisi" not in k.araclar("pearl_harbor")),
 ("Mohaç: uçak yok", not k.araclar("mohac", "hava")),
 ("Mohaç: uçaksavar göğü reddedilir", red(k.istem, "mohac", "osmanli_klasik.sipahi", gok="flak")),
 ("Mohaç: yeniçeri geçer", not red(k.istem, "mohac", "osmanli_klasik.yeniceri", gok="firtina")),
 ("Malazgirt: barut dumanı yok", "barut_dumani" not in k.gokler("malazgirt")),
 ("Malazgirt: yeniçeri reddedilir", red(k.istem, "malazgirt", "osmanli_klasik.yeniceri")),
 ("Stalingrad: T-34 geçer", "t34" in k.araclar("stalingrad_savasi")),
 ("Stalingrad: Zero yok", "zero" not in k.araclar("stalingrad_savasi")),
 ("Otlukbeli: kar yok (ağustos)", "kar" not in k.gokler("otlukbeli")),
 ("Sarıkamış: kar var", "kar" in k.gokler("sarikamis")),
 ("Mohaç metninde tank yakalanır", bool(k.uyumsuz("a tank", 1526))),
 ("'no tanks' yanlış alarm vermez", not k.uyumsuz("cavalry, no tanks", 1526)),
 ("Otlukbeli: Fatih geçer, 41 yaşında", not red(k.istem, "otlukbeli", "fatih") and k.yas("fatih", "otlukbeli") == 41),
 ("Mohaç: Fatih reddedilir", red(k.istem, "mohac", "fatih")),
 ("İstanbul: Fatih 21 yaşında", k.yas("fatih", "istanbul") == 21),
 ("Çaldıran: Şah İsmail geçer", not red(k.istem, "caldiran", "sah_ismail", "yavuz")),
 ("Ankara: Timur geçer, Fatih reddedilir", not red(k.istem, "ankara", "timur") and red(k.istem, "ankara", "fatih")),
]
for a, ok in S: print("✓" if ok else "✗ HATA", a)
raise SystemExit(not all(ok for _, ok in S))
