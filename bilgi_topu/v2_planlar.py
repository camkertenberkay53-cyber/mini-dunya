"""Sürüm 2 çekimleri: 3 kesintisiz 40 sn sahne, 4 diyalog, 5 bilim, 6 yenileme. Kural (kullanıcı 29 Aralık): kimse kimsenin ya da arabanın içinden geçmez, el titremez.
Kamera kalabalığın ve araçların İÇİNDEN geçmez: ya sabit, ya boş alanda ya üstte. Çıktı v2_planlar.json"""
import json, os
BAS = "Prestige feature film scene, live action, natural human movement, real weight. "
SON = " One continuous take with no cuts. People stay whole, separate and solid, hands are still and relaxed, nobody passes through anything, no new people appear. Sound: only natural room and outdoor ambience, no music, no speech."
Z = {   # zincirler: ilk eleman kaynak kare
 "o_mutfak": ["A boy stands still at the kitchen window looking out over sunny rooftops. After two seconds the daylight itself dies: the sun patch on the table fades, colours drain, the sky outside turns black within a few seconds and stars appear. The boy does not move. The camera is locked.",
   "The dark kitchen. The boy stays at the window with his back to the camera and does not turn around, he only raises his head a little toward the sky. The camera moves slowly straight ahead toward the window beside him, until the window with the black starry sky and the dark rooftops fills the whole frame.",
   "Through the window the dark city: the camera keeps moving forward out into the open night air high above a dark street. Street lamps switch on one after another far below, a few neighbours stand quietly on their balconies and look up. The camera keeps gliding forward in empty air.",
   "The camera rises slowly above the rooftops in empty air. The whole dark city opens up below with its lights coming on district by district, and the black sky above fills with stars."],
 "o_yuruyus": ["A woman with a lantern and an old man walk side by side away from the camera down the empty middle of a snowbound street in heavy snowfall. The camera follows them slowly from behind at the same distance.",
   "They keep walking at the same pace through the falling snow, the snow covered red tram comes closer and stays on the left side, they walk past it on the right. The camera follows from behind at the same distance.",
   "They reach a lit metro entrance and walk down the wide empty stairs, warm light comes up from below, the snowfall stays behind. The camera follows them down slowly from behind.",
   "They step into a wide warm metro hall. Families sit in groups on blankets along both walls, small candles burn, the middle of the hall is empty. The two walk slowly along the empty middle. The camera follows and then stops while they walk on."],
 "o_buz": ["Inside a frozen abandoned ferry wheelhouse. The hanging lantern sways a little, frost glitters on the wheel. The camera glides slowly past the wheel toward the broken front window.",
   "The camera glides out through the broken window over the icy bow and out over the frozen dark harbour. Snow blows low over the ice. Nobody is there.",
   "The camera flies low and slowly over black open water between two white ice shelves, thick sea smoke rises and parts in front of the camera, a dark snowy city on a hill comes closer.",
   "The camera rises slowly over the dark snow covered rooftops of the dead city and moves toward one single small window with warm candle light, the only light in the whole city."],
 "d_dam": ["A woman and an old man stand at a rooftop railing at noon in total darkness, seen from behind. She raises her head to the stars, he turns his head slowly to her. Their breath steams. City lights glimmer below. The camera is locked.",
   "She lowers her head, he moves half a step closer and looks out over the city, both stand still side by side. A dog barks far away. The camera pushes in extremely slowly."],
 "d_vapur": ["Two people stand behind the wheel of an old ferry at night, seen from behind. Heavy snow falls outside the windows. The old man rests one hand on the wheel and turns his head to the woman. The ship rolls gently. The camera is locked.",
   "She looks at the brass thermometer on the wall, then back to the window. The wipers push snow aside, the light of the bow lamp fades into the snow. The camera pushes in extremely slowly."],
 "d_mum": ["A woman and an old man sit against a tiled wall by a candle, a boy sleeps on her lap. The candle flame moves, the boy breathes calmly. The adults look at the flame. The camera moves very slowly down and in toward the candle.",
   "The camera moves very slowly closer to the candle flame and the sleeping boy's blanket, the adults stay above the frame. Wax runs down, warm light breathes on the tiles.",
   "The camera rises very slowly from the candle up the tiled wall to the taped crayon drawing of a yellow sun. The candle light flickers on the paper."],
 "d_safak": ["A woman, a boy and an old man stand on a snowy shore seen from behind, looking at a frozen sea. The thin orange line on the horizon slowly grows brighter. Wind moves the yellow scarf. The camera is locked.",
   "The first edge of the sun rises over the ice, golden light runs across the snow toward them and long shadows appear behind them. The boy takes one step forward. The camera is locked."],
}
T = [("v_isik", 10, "The glowing shell of last sunlight expands slowly and evenly outward through space, everything inside it is black. It passes a small planet, which goes dark. Far ahead the small blue Earth is still lit. The camera drifts slowly."),
 ("v_isi", 10, "The Earth rotates slowly in infrared. The continents turn from violet to black, the oceans keep glowing orange but slowly dim at the edges, faint heat streams rise into space. The camera is locked."),
 ("v_deniz", 10, "Above the ice the snowstorm blows and the lantern flickers. Below the ice everything is calm, a fish shoal turns slowly, light sways in the water. The camera sinks slowly from the ice down into the calm deep water."),
 ("v_yaprak", 8, "The tiny pores of the leaf close slowly one after another and ice needles grow between the cells. The camera pushes in extremely slowly."),
 ("v_kontrol", 8, "On the huge wall map section after section of glowing lines goes dark from right to left. The operators sit still and look up. Red lamps pulse slowly. The camera is locked."),
 ("v_sehir", 10, "High aerial of a snowy city at night. District after district the lights go out, one block at a time, until everything is black. The camera is locked."),
 ("v_market", 8, "Seen from above, a few people hurry along separate empty aisles, each in their own aisle, pick up the last cans and walk on. A light tube flickers. The camera is locked high above."),
 ("v_kopru", 10, "A few people run away from the camera along the empty right lanes of the bridge with clear space between them. The stopped cars in the left lanes stay still behind the rail, their hazard lights blink. The camera is locked."),
 ("v_otoyol", 10, "A single file of people with suitcases walks from left to right through a blizzard, keeping their distance. The parked cars behind them stay still, their dim lights fade in the snow. The camera is locked."),
 ("v_sokak", 10, "The first golden sunlight enters the street from the far end and slowly climbs over the coloured houses and the snow, the whole street becomes brighter and warmer. The people stand still and raise their heads. The camera is locked."),
 ("v_radyo", 8, "The candle flame moves, the dial of the old radio glows and flickers, frost grows on the window. The camera pushes in extremely slowly toward the radio.")]
C = []
KA = dict(o_mutfak="v_mutfak", o_yuruyus="v_kar_yol", o_buz="v_buzgemi", d_dam="v_dam", d_vapur="v_kopruustu", d_mum="v_mum", d_safak="v_safak")
def ekle(z):
    for i, h in enumerate(Z[z]):
        c = dict(id=f"{z}{i + 1}", sure=10, deneme=1, hareket=BAS + h + SON)
        if i: c["onceki"] = f"{z}{i}"
        else: c["kaynak"] = KA[z]
        if c["id"] == "o_mutfak1": c["son_kaynak"] = "v_mutfak_son"
        C.append(c)
def tek(a):
    x = next(t for t in T if t[0] == a); c = dict(id="n_" + a[2:], kaynak=a, sure=x[1], deneme=1, hareket=BAS + x[2] + SON)
    if a == "v_sehir": c["son_kaynak"] = "v_sehir_son"
    C.append(c)
for z in ("o_mutfak", "o_yuruyus", "o_buz"): ekle(z)
for a in ("v_kopru", "v_sehir", "v_isik"): tek(a)
for z in ("d_dam", "d_vapur", "d_mum", "d_safak"): ekle(z)
for a in ("v_market", "v_otoyol", "v_sokak", "v_isi", "v_deniz", "v_kontrol", "v_yaprak", "v_radyo"): tek(a)
AD = {"o_mutfak2": "o_pencere2", "o_mutfak3": "o_pencere3", "o_mutfak4": "o_pencere4"}      # 29 Aralık: ilk denemede çocuk pencereyi kapattı, yeni adla çekildi
for c in C:
    c["id"] = AD.get(c["id"], c["id"]); c["onceki"] = AD.get(c.get("onceki"), c.get("onceki"))
    if not c["onceki"]: del c["onceki"]
C = [c for c in C if c["id"] != "o_mutfak1"]
json.dump(dict(cekim=C), open(os.path.dirname(os.path.abspath(__file__)) + "/v2b_planlar.json", "w"), ensure_ascii=False, indent=0); print(len(C), sum(c["sure"] for c in C), "sn")
