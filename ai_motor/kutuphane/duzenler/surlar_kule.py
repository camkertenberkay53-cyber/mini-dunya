"""Surlar 1453, kule bölümü (zincir yöntemi) + düzeltilecek iki klip (a07, v08). Ders: Hasan'ın adı geçen her cümlede kıyafet yazılır (LTX kişileri karıştırıp Hasan'ı düşürmüştü); bittikten sonra yerde yatan adam kadrajdan çıkar."""
import json, os
from surlar_akis import A, K
H = "Hasan (dark red sleeves, rolled red banner on his back)"
D = {
 "a07": (None, None, H + " stays on his feet the whole time. The grey-clad defender with the axe misses, stumbles past him, " + H + " hits him on the back with the flat of the sabre, only the grey-clad defender falls face down; Hasan steps over him and leaves him behind out of frame."),
 "v08": ("a07", "w08_son", "A new grey-clad defender with a round shield steps in from the right, " + H + " turns to him and strikes down on the shield, splinters fly and the grey-clad defender buckles to one knee."),
 "a10": (None, None, H + " runs through the open arched doorway into the dark tower, the torchlight falls on his armour, the camera follows close behind him to the foot of the stairs."),
 "v11": ("a10", "w11_son", H + " charges up the narrow stone stairs, the camera close behind; a grey-clad defender with a round shield comes down toward him."),
 "a11": (None, None, H + " rams the round shield with his shoulder, the grey-clad defender is thrown back against the left wall and slides down to sit on the steps; Hasan pushes past him."),
 "v12": ("a11", "w12_son", H + " climbs on up the stairs toward the bright daylight, the grey-clad defender stays sitting against the left wall."),
 "v13": ("v12", "w13_son", H + " climbs out of the stair opening onto the sunlit tower roof; at the far end a huge man in full steel armour lifts his two-handed sword and walks toward him."),
 "v14": ("v13", "w14_son", "The steel-armoured man reaches Hasan and swings the long sword in a wide arc, " + H + " drops low, the blade passes well above his head."),
 "a14": (None, None, A["a14"]),
 "v15": ("a14", "w15_son", "The steel-armoured man shoves Hasan with his steel shoulder, " + H + " falls onto his back, his sabre slides away, he pulls the rolled banner pole in front of him with both hands."),
 "a15": (None, None, A["a15"]),
 "v16": ("a15", "w16_son", H + " gets up onto one knee and holds the thick pole crosswise above his head, the long sword comes down and stops on the wood, chips fly."),
 "a16": (None, None, A["a16"]),
 "v17": ("a16", "w17_son", H + " drives the end of the pole into the steel chest plate."),
 "a17": (None, None, A["a17"]),
 "v18": ("a17", "w18_son", H + " walks three fast steps to the parapet, the plain dark red banner unrolls in the wind, he plants the pole between the stones with both hands."),
 "a18": (None, None, A["a18"]),
 "v19": ("a18", "w19_son", A["a19"]),
}
if __name__ == "__main__":
    B = os.path.dirname(os.path.abspath(__file__)); C = []; E = {}
    for k, (on, son, h) in D.items():
        x = dict(id=k, sure=5 if k[0] == "a" else 4, deneme=1, hareket=h + K)
        if on: x["onceki"] = on; x["son_guc"] = .75; E[k + "_son"] = son
        else: E[k] = f"w{k[1:]}_son"
        C.append(x)
    json.dump(dict(konu="Surlar 1453 kule + düzeltme", cekim=C), open(B + "/surlar_kule.json", "w"), ensure_ascii=False, indent=1); json.dump(E, open(B + "/surlar_kule_kareler.json", "w"), indent=1); print(len(C), "klip", sum(x["sure"] for x in C), "sn ham"); print(E)
