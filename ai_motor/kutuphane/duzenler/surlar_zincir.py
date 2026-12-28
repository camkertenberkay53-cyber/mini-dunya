"""Surlar 1453, zincir planı (28 Aralık): GİDİŞ klibi (v: önceki klibin son karesi → darbe karesi) + SONUÇ klibi (a: darbe karesinden serbest: adam uçar, düşer, Hasan geçer). Darbe karesinde havada donma böyle biter.
Kare dosyaları: a04.jpg = w04_son.jpg …; v05_son.jpg = w05_son.jpg …  (colab/zincir_kare.sh)"""
import json, os
from surlar_akis import A, K
V = {
 "v05": ("a04", "Hasan runs on along the wall walk and leaves the fallen man behind him out of frame, the camera swings around behind his back and runs after him toward the big square tower; three defenders come running from there."),
 "v06": ("v05", "Hasan and the first defender run at each other and meet, Hasan ducks under the raised arm and slams his shoulder into the man's chest, driving him against the battlement."),
 "v07": ("a06", "The second defender comes in and swings a short axe, Hasan sidesteps, the axe cuts empty air and the man stumbles past at arm's length; Hasan lifts his sabre for the counter blow."),
 "v08": ("a07", "The third defender steps in with a round shield, Hasan turns to him and strikes down on the shield, splinters fly and the man buckles to one knee."),
 "v09": ("a08", "Another defender comes from behind, an older Ottoman soldier with a grey moustache grabs him by the collar and drags him away shouting; Hasan glances over his shoulder."),
 "v10": ("a09", "Hasan runs on toward the tower and reaches its open arched doorway with torchlight inside, the camera follows behind him."),
}
SIRA = "a04 v05 v06 a06 v07 a07 v08 a08 v09 a09 v10".split()
if __name__ == "__main__":
    B = os.path.dirname(os.path.abspath(__file__)); C = []
    for k in SIRA: C.append(dict(id=k, sure=5 if k[0] == "a" else 4, deneme=1, hareket=(A[k] if k[0] == "a" else V[k][1]) + K, **({} if k[0] == "a" else dict(onceki=V[k][0], son_guc=.75))))
    json.dump(dict(konu="Surlar 1453 zincir, ilk dakika", cekim=C), open(B + "/surlar_zincir.json", "w"), ensure_ascii=False, indent=1); print(len(C), sum(x["sure"] for x in C), "sn ham")
