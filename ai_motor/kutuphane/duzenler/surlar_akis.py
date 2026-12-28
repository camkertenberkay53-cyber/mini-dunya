"""Surlar 1453, akış planı (28 Aralık): her Flow karesi klibin İLK karesi; son kare YOK (iki uzak kare arasında LTX görüntüyü eritiyor ve sonda donuyor). Ek yerleri kurguda hızlı kamera geçişiyle gizlenir."""
import json, os
K = (" One normal third-person handheld film camera outside, three to five steps from Hasan, moving with him the whole time, full bodies in frame. Raw realistic live-action footage of a big-budget historical war film with trained stunt performers: real weight, gravity and momentum, natural human speed, no slow motion."
     " Bodies, hands, weapons and stones stay solid and separate and keep their shape. A struck man reacts with his whole body and stays down. Hasan never stops moving. No blood. One continuous shot. Sound: battle roar, breathing, boots on stone, steel impacts, no music.")
A = {
 "a02": "Hasan climbs the last rungs of the ladder fast, hand over hand, the ladder shakes, he grabs the top of the wall and pulls himself up and over between the battlements; the camera rises with him.",
 "a03": "Hasan runs forward along the wall walk with his curved sabre, the defender with the round shield runs straight at him; they meet, Hasan knocks the shield aside with one hard sabre blow and the defender staggers back.",
 "a04": "Hasan's kick lands on the round shield, the defender is thrown backwards, crashes onto the stone floor on his back and slides; Hasan puts his foot down and charges on past him, the camera runs after him.",
 "a05": "Hasan runs away from the camera along the wall walk toward the tower, the camera runs close behind him, the defenders ahead run toward him with raised weapons, he lifts his sabre and speeds up.",
 "a06": "Hasan drives his shoulder into the defender's chest and slams him against the battlement, the man's sword falls, he slides down the wall and stays there; Hasan turns to the next one and moves on.",
 "a07": "The defender swings his short axe past Hasan and stumbles, Hasan strikes down with the flat of his sabre on the man's shoulder armour, the man falls face down on the stone; Hasan strides over and on.",
 "a08": "Hasan strikes the round shield again and again, the defender sinks lower with every blow, the shield breaks, the man falls onto his side; Hasan straightens up and pushes forward.",
 "a09": "The older Ottoman soldier drags the defender away by the collar and throws him to the ground; Hasan nods once, turns around and runs on along the wall walk, the camera follows.",
 "a10": "Hasan runs through the open arched doorway into the tower, the torchlight falls on his face and armour, the camera follows him inside.",
 "a11": "Hasan charges up the narrow stone stairs, the defender above comes down behind his round shield, Hasan rams the shield with his shoulder and pushes the man back against the wall.",
 "a12": "Hasan climbs the last stone steps quickly toward the bright daylight, passing the man who sits against the wall, the camera climbs behind him into the light.",
 "a13": "Hasan strides across the sunlit tower roof toward the huge man in full steel armour, who lifts his long two-handed sword and walks at him with heavy steps; they close in fast.",
 "a14": "The long sword sweeps through the air above Hasan, he comes up at once and strikes the steel side of the armoured man with his sabre, sparks fly, the armoured man turns and steps after him.",
 "a15": "Hasan lies on his back and scrambles backwards on his elbows, the armoured man steps forward and lifts the long sword high, Hasan rolls to the side and the blade hits the stone floor.",
 "a16": "The long sword presses down on the thick wooden pole, Hasan pushes up with both arms, throws the blade off to the side and rises to his feet; the armoured man stumbles one step back.",
 "a17": "Hasan drives the end of the pole into the steel chest plate, the armoured man staggers back, falls heavily onto his back with a crash of steel and his sword slides away; Hasan steps past him.",
 "a18": "Hasan rams the banner pole down between the stones with both hands and holds it, the plain dark red banner opens wide in the wind above him, he shouts with all his strength.",
 "a19": "The camera rises and circles slowly around the tower with the plain dark red banner waving on top, far below thousands of soldiers raise their arms and cheer as the sun rises.",
}
if __name__ == "__main__":
    B = os.path.dirname(os.path.abspath(__file__)); json.dump(dict(konu="Surlar 1453 akış: ilk kare = Flow karesi, son kare yok", cekim=[dict(id=k, sure=6 if k == "a19" else 5, deneme=1, hareket=v + K) for k, v in A.items()]), open(B + "/surlar_akis.json", "w"), ensure_ascii=False, indent=1); print(len(A))
