"""Bölüm 1 'Güneş 30 gün doğmadı' yeni kareler. Satır: kimlik | ışık (G gündüz, N karanlık, S gün doğumu) | kare istemi | klip hareketi. python3 bilgi_topu/gunes_planlar.py → gunes_kareler.json"""
import json, os
ORT = "Photorealistic cinematic film still, IMAX documentary quality, 35mm, natural texture, razor sharp detail. "
SON = " Correct anatomy, people only from behind, in silhouette or small, no readable text, no logos."
ISIK = {"G": " Clear cold winter midday sun.", "N": " Endless night: no sun, no moon, no moonlight and no shadows from the sky, only faint even starlight plus the light sources named.", "S": " First low sunrise light, white gold, long blue shadows, breath glowing."}
P = """
101|G|Macro of a small child's hand colouring a yellow crayon sun on white paper on a wooden table, sunbeam across the page|hand colours slowly, dust floats in the sunbeam
102|G|Istanbul spice bazaar entrance crowded at noon, seen from above, shafts of sunlight through steam and pigeons taking off|pigeons take off, crowd walks
103|G|Simit seller's red cart on Galata bridge from behind, anglers in a row, seagulls hanging in bright air over sparkling water|gulls hover, rods bend, water sparkles
104|G|Looking straight up from a narrow Balat street, laundry lines and colourful houses framing the blazing sun|laundry sways, slow push upward
105|N|Dozens of seagulls in mid air over black water caught only by one ferry searchlight, everything else black|gulls scatter through the beam
106|N|Highway in Istanbul seen from an overpass the second after darkness, hundreds of red brake lights ignite in a river of cars|brake lights flash on, cars slow
107|N|Empty playground, a swing still moving, one street lamp just flickering on, parents and children in silhouette staring upward|swing slows, lamp flickers on
108|N|Hagia Sophia dome interior, the light shafts from the window ring gone, hanging lamps the only glow, tiny visitors looking up|lamps sway slightly, slow tilt up
109|N|Pilot's view through an airliner cockpit from behind two pilots, instruments glowing, pure black star filled sky ahead, city lights below|slow forward flight, instruments blink
201|N|Noon on a tall clock tower in Istanbul showing twelve, black sky dense with stars behind it|stars twinkle, slow push in
202|N|One single very bright white star low over dark rooftops and a mosque silhouette, thousands of faint stars around|the bright star fades out and disappears
203|N|A huge solar farm, endless rows of dark panels reflecting only stars, one technician with a torch walking between them|torch beam moves along the panels
204|N|The Bosphorus suspension bridge deck, traffic stopped, people standing outside their cars looking up, headlights through breath vapour|breath drifts, people shift slightly
205|N|Facade of a large apartment block, a silhouette in nearly every lit window looking out|figures move slightly, more windows light up
206|N|Thin mist rising from warm black asphalt and cobblestones after dark, lamp light grazing it, macro low angle|mist rises and curls
207|N|Sunflower field in total darkness lit by a car's headlights, all the flower heads facing one way, a farmer standing in front of them from behind|flowers sway, headlights steady
208|N|Newsroom control room from behind, a wall of glowing screens showing only black sky and city lights, operators in silhouette|screens flicker, people move
209|N|Observatory dome open on a mountain ridge, astronomer in silhouette beside the telescope, dense stars|dome rotates slowly
210|N|Fishing boats' green lamps scattered over a black sea, one boat close, two fishermen looking at the sky|boats bob, lamps sway
211|N|Cows standing confused in a dark Anatolian meadow lit by a shepherd's lantern, breath vapour|cows shift, breath rises
212|N|Earth from orbit wholly dark, only thin airglow and golden city webs of Europe and the Middle East, a line of lightning storms|slow orbital drift, lightning flickers
301|N|Row of sparrows asleep puffed up on a branch beside a street lamp|feathers ruffle in the wind
302|N|Macro of a red tulip closed tight with tiny water drops, lamp light behind|drops tremble, slow push in
303|N|Dark pine forest from low angle, trunks rising to a star filled gap, a ranger's torch far away|treetops sway, torch moves
304|N|School yard, a line of children with headlamps and reflective vests walking behind a teacher, seen from behind|children walk forward, lamps bob
305|N|Open air market under strings of bulbs, vegetable stalls almost empty, a crowd reaching from behind|bulbs sway, crowd moves
306|N|Ferry deck, passengers wrapped in coats from behind, city lights sliding past on black water|ferry glides, coats flutter
307|N|Macro of a mercury wall thermometer near zero with first frost on the glass, warm lamp edge|mercury sinks slowly
308|N|Child's bedroom window from outside at night, small yellow lamp, crayon sun drawing taped to the glass, small silhouette behind|curtain moves, slow push in
309|N|Tea garden above the Bosphorus, empty chairs, one waiter with a tray under a heater's orange glow|steam from tea glasses, heater glows
401|N|First snowflakes over a ferry pier lamp, close view, dark sea behind|snow thickens
402|N|Convoy of snow ploughs with orange beacons driving in formation on an Istanbul boulevard, snow flying|ploughs advance, snow flies
403|N|A city bus stuck across a steep snowy street, headlights on, people pushing from behind|people push, wheels spin snow
404|N|Cappadocia fairy chimneys under deep snow in a blizzard, one cave house window glowing|snow streams sideways
405|N|Frozen waterfall in an Anatolian gorge, two small climbers with headlamps at its foot|headlamps sweep, spindrift falls
406|N|Shepherd leading a long line of sheep through a snowstorm toward a stone barn with one lit door|sheep walk, snow drives
407|N|Macro of green wheat shoots under a thin glassy layer of snow, torch light through the ice|light moves through the ice
408|N|Inside a greenhouse aisle, tomato plants under magenta lamps, worker in silhouette, snow piled against the glass|leaves stir, snow slides down glass
409|N|Lake Van shore, waves freezing on rocks into white sculptures, a lantern on the jetty|waves splash and ice glistens
410|N|Bakery at night, open oven fire, baker from behind, a long queue outside in the snow through the window|fire flickers, baker moves loaf
411|N|Galata Tower and tangled roofs in heavy snowfall, high drone view, warm windows|snow falls, slow drift forward
412|N|Coal and wood truck unloading in a snowy street, neighbours forming a chain passing sacks, from behind|sacks pass hand to hand
413|N|Power station cooling towers at night, vast steam columns lit orange from below, snow on the ground|steam billows upward
501|N|Seagulls standing on new ice under Galata bridge, bridge lights above, cracks in the ice|gulls walk, light shimmers
502|N|Macro of a crack running through clear black ice with trapped white bubbles, lantern light under it|crack spreads slowly
503|N|Children sliding on a frozen Golden Horn beside anglers fishing through a hole with lanterns, seen from above|children slide, lanterns glow
504|N|The open Bosphorus current as black rushing water between two shelves of white ice, thick sea smoke, a tanker's lights behind|water rushes, smoke drifts
505|N|Maiden's Tower on its islet coated in thick ice from frozen spray, waves of sea smoke around, one lamp lit|smoke drifts, waves break
506|N|Great dune ridge in the Sahara white with frost, lit only by a small camp fire with three hooded figures around it, enormous star sky|fire flickers, sparks rise
507|N|Macro of orange sand grains covered in ice crystals, firelight from one side|crystals glitter, sand trickles
508|N|Pyramids of Giza under a layer of snow, a line of lanterns moving at the base, star filled sky|lanterns move slowly
509|N|Venice Grand Canal frozen, gondolas locked in ice, few lit windows, people crossing on foot with lamps|people walk, breath rises
510|N|Icebreaker ship cutting through ice at the mouth of the Black Sea with powerful searchlights|ship pushes ahead, ice breaks
511|N|Hospital entrance at night in snow, ambulances with blue lights, staff in silhouette carrying blankets|lights rotate, staff walk
512|N|Istanbul rooftops at night with every chimney smoking straight up into still frozen air, aerial|smoke columns rise
601|N|High aerial of Istanbul as half of the city is already black and a last district is still lit|lights go out district by district
602|N|One single lit window in a completely dark snowbound apartment block, wide view|window light flickers
603|N|Electric substation in snow, workers with headlamps on ladders, a shower of blue sparks|sparks fall, workers move
604|N|Hands in wool gloves around a small stove flame, close, steam from a pot|flame flickers, steam rises
605|N|People descending into a glowing metro entrance from a dark snowbound square, seen from behind and above|people walk down, snow blows
606|N|Inside a stopped metro carriage turned into a bedroom, blankets as curtains, a grandmother from behind telling a story to children by lamp light|lamp sways, children lean in
607|N|Basilica Cistern columns reflected in black water, people queuing with buckets and lanterns on the walkway|water ripples, lanterns move
608|N|Tropical river in the Amazon at night with huge steam columns, a canoe with one torch|canoe glides, steam rises
609|N|Macro of a giant tropical leaf, half green, half black and frosted, torch light through its veins|frost creeps, leaf sags
610|N|Coral coast village in the tropics with palm trees bent by snow, fishing boats on a white beach, fire barrels|snow falls from palms, fire flickers
611|N|Bonfires in a snowy Istanbul square before a dark mosque, circles of people around them, high angle|fires flicker, sparks rise
612|N|Candle on a window sill beside a taped crayon sun drawing, frost ferns closing over the glass, no people|frost grows inward, candle flickers
701|N|Empty Bosphorus bridge buried in untouched snow, unlit, cables furred with ice, stars above|slow glide along the deck, snow drifts
702|N|Istiklal Avenue silent and buried, the red tram under snow to its windows, one lantern bearer far away|lantern moves away, snow drifts
703|N|Passenger ferry gripped by thick ice at its pier, icicles from every rail, starlight and one torch on deck|torch moves, ice creaks
704|N|Interior of the Grand Bazaar unlit, frost on the vaults, two people with lanterns walking away|lanterns swing, breath rises
705|N|Low flight just above black Bosphorus water between ice shelves, steam parting toward the camera, stars reflected|fast low forward flight through steam
706|N|Under water beneath the ice, faint blue starlight above, fish moving slowly, a diver's lamp|fish drift, bubbles rise
707|N|Earth from orbit, almost no city lights left, white frozen continents barely visible, thin airglow|slow orbital drift
708|N|Dark window from outside, crayon sun drawing sealed behind thick ice on the glass, torch light passing over it|torch light sweeps across the drawing
709|N|A lone figure with a lantern standing on a snowy hill above the dark city, enormous star sky, from behind|lantern flickers, coat moves
710|N|Macro of frost flowers growing on new sea ice, lantern glow behind|frost flowers glitter, focus shifts
801|S|A thin line of orange light on a black horizon over the frozen Marmara Sea|line brightens slowly
802|S|Sun light touching the top of an ice covered bridge tower while everything below is still blue|light slides down the tower
803|S|Crayon sun drawing on an icy window lit from outside, the paper glowing gold, ice melting at its edge|light floods in, a drop runs down
804|S|Street of Balat full of deep snow, doors opening, people stepping out from behind with hands raised to the light|people step out, light grows
805|S|Snow covered domes of the Blue Mosque blazing white, a cloud of pigeons crossing the sun|pigeons cross, snow glitters
806|S|Earth from orbit at sunrise, the first crescent of light racing over a white frozen planet with dark blue oceans|crescent of light widens
807|S|Macro of a mercury wall thermometer far below zero, thick frost, sun glinting on the glass|mercury sinks a little further
808|S|Wide aerial of white Istanbul with the black Bosphorus running through it, blinding snow, long shadows|slow rise, steam drifts
"""
L = []
for s in P.strip().splitlines():
    k, i, p, h = s.split("|"); L.append({"id": k, "istem": ORT + p + "." + ISIK[i] + SON, "hareket": h})
assert len({x["id"] for x in L}) == len(L)
json.dump(L, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "gunes_kareler.json"), "w"), ensure_ascii=False, indent=0); print(len(L))
