"""Kaos sahneleri: her sahne 2 x 10 sn, ikinci klip birincinin son karesinden sürer (kesintisiz ~20 sn). Çıktı kaos_planlar.json"""
import json, os
BAS = "Big budget disaster film, live action, handheld camera, natural physics, real weight and momentum. "
SON = " Bodies, faces and buildings stay solid and consistent. No blood. Sound: real ambience of the scene, crowd shouting, footsteps, no music, no narration."
S = {
 "k_istiklal": ("A dense crowd runs in panic toward and past the camera on a shopping street in sudden darkness. People look back over their shoulders, phone torches swing, someone stumbles and is pulled up. The camera moves backward in front of the running crowd.",
   "The panic continues, the crowd keeps running past the camera on the same street. Cut to a low shot at ground level on the same street: running feet splash over wet cobblestones around a dropped umbrella. Cut back to a wide shot from behind the crowd running away between the shop lights."),
 "k_kopru": ("Hundreds of people run between crashed and abandoned cars on a suspension bridge at night, smoke drifts, hazard lights blink, car doors swing open. The camera follows the running people from behind.",
   "The same crowd keeps running along the bridge. A car engine bursts into flames at the side, people duck and swerve away, the fire light flickers over the cars. The camera keeps moving forward with them, then rises above the cars and shows the whole jammed bridge."),
 "k_iskele": ("A huge crowd surges onto a ferry pier at night, metal barriers bend and fall, the lit ferry pulls slowly away from the pier and the gap of black water grows. The camera pushes forward above the heads.",
   "The ferry moves further away, its ropes snap into the water. The crowd presses to the edge and stops, arms stretched out toward the leaving ship. Cut to a closer shot from behind of a parent lifting a child onto the shoulders in the same crowd, watching the lights go away."),
 "k_market": ("A family runs with a trolley down a supermarket aisle in red emergency light, others grab goods from the shelves, boxes and cans fall and roll over the floor. The camera follows low behind them.",
   "They keep running through the same supermarket, a whole shelf tips over behind them and crashes down in a cloud of dust. The lights flicker and go out, only torch beams sweep through the dark. The camera keeps following."),
 "k_trafo": ("A transformer on a pole explodes above a narrow snowy street, blue white sparks rain down, people run for cover toward the camera, a cable whips through the air. The camera shakes and moves backward.",
   "The sparks fade and window after window along the street goes dark, until only a few torches are left. People press into the doorways, breathing hard. The camera slowly turns up to the dark facades."),
 "k_buz": ("People with lanterns run for the shore across a frozen inlet, a long black crack races through the ice behind them, plates tilt and water sprays up. The camera runs with them.",
   "The ice keeps breaking right behind the runners, big plates tilt and slide into black water, lanterns fall and go out. The last people jump over a widening gap and reach the snowy shore, others pull them up. The camera swings around and shows the broken ice."),
 "k_metro": ("A desperate crowd in heavy coats pushes down the stairs into a glowing metro entrance in a violent blizzard. Snow drives sideways, people hold on to each other. The camera is inside the crowd and moves down the stairs with it.",
   "The camera keeps moving down with the crowd, from the storm into the warm light underground. The wind noise fades, the hall opens up and hundreds of people already fill the floor. People slow down, pull off their hoods and look for space."),
 "k_otoyol": ("A column of people with suitcases and children walks through a blizzard between buried cars on a motorway, a red flare burns in the snow. Wind tears at coats, someone falls and is helped up. The camera walks with them.",
   "The column walks on, the blizzard gets stronger and the car lights fade one after another behind the snow. Cut to a high aerial of the same motorway: an endless line of dim headlights and a thin line of people disappears into the white storm."),
 "k_cati": ("The snow loaded roof of a large market hall collapses, a huge cloud of snow and dust bursts out and rolls after people who run toward the camera. The camera moves fast backward.",
   "The white cloud overtakes the runners and swallows the street lamps, everything turns white. Slowly the snow dust settles, covered figures stand up one after another and turn to look back at the broken hall. The camera stands still, breathing."),
 "k_kamyon": ("A crowd pushes against a fuel truck in a snowy dark square, people climb onto it and throw sacks down, others catch them and pull. Fires burn in barrels, sparks fly. The camera pushes through the crowd.",
   "The pushing gets wilder, the truck rocks from side to side, a barrel of fire tips over and embers scatter across the snow, people jump back. The truck starts to move slowly through the crowd. The camera rises above the square."),
}
C = []
for k, (a, b) in S.items():
    C.append(dict(id=k, sure=10, deneme=1, hareket=BAS + a + SON)); C.append(dict(id=k + "_b", onceki=k, sure=10, deneme=1, hareket=BAS + b + SON))
json.dump({"cekim": C}, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "kaos_planlar.json"), "w"), ensure_ascii=False, indent=0); print(len(C))
