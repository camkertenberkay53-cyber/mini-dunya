"""Uzun çekimler: her planda 8–10 saniye içinde GELİŞEN bir olay (kullanıcı 29 Aralık: 5 saniyelik sahneler yarım kalıyor). Çıktı uzun_planlar.json"""
import json, os
BAS = "Real footage, live action documentary, natural physics. "
SON = " One continuous shot. Shapes, faces and buildings stay solid and consistent. Sound: only natural ambience, no music, no speech."
P = """
uzay|8|Earth from orbit in total darkness. City lights glimmer, one weather front flickers with lightning, clouds drift across the cities. The camera drifts slowly along the orbit.
202|8|One very bright white star hangs low above dark rooftops and a mosque. For a few seconds it shines steadily, then it fades out completely and only faint stars remain. The camera is locked on a tripod.
204|8|Traffic has stopped on a suspension bridge at night. Car doors open, people step out and slowly gather at the railing, looking up. Breath steams in the red tail lights. The camera glides forward between the cars.
halic|10|A long line of people with lanterns walks across a frozen inlet between boats locked in ice. The line keeps moving forward steadily, snow blows low over the ice. The camera flies slowly forward above them.
sahra|10|A caravan of camels with lanterns walks along a frosted dune ridge under the stars. Wind lifts fine snow and sand from the crest. The camera glides slowly alongside.
amazon|10|A person with a headlamp stands in a freezing rainforest. The beam sweeps slowly from tree to tree, revealing frost on huge leaves, steam rises from the water, one heavy leaf bends and drops. The camera glides forward slowly.
pencere|8|A child in a blanket gently presses a yellow crayon sun drawing onto a frosted window, then lowers the hand and keeps looking out. The candle flickers. The camera pushes in slowly.
gun31|10|The first sunrise over a frozen snow covered city. A crowd on a terrace stands still, then arms rise and people embrace as the golden light grows stronger and reaches the roofs. The camera rises slowly.
303|8|A dark pine forest seen from low between the trunks. Wind grows and the treetops sway against the stars, a lone torch beam travels between the trunks. The camera pushes forward slowly.
307|5|A mercury wall thermometer close up in lantern light. The mercury sinks slowly and steadily, frost grows on the metal. The camera is locked.
308|8|A child's bedroom window from outside at night with a small yellow lamp and a sun drawing on the glass. A curtain moves, a small silhouette comes to the window and stands behind the drawing. The camera pushes in slowly.
309|8|An empty tea garden above the water at night. The waiter puts steaming tea glasses on a table, looks at the dark sky and walks away. Steam curls up. The camera is locked.
401|8|The first snowflakes fall through the light of a pier lamp above black sea. The snow slowly thickens until the air is full of it and the planks turn white. The camera is locked.
402|8|A convoy of snow ploughs with orange beacons drives toward the camera, throwing big arcs of snow to the side, and passes close by. The camera slides backward slowly.
403|8|A city bus is stuck across a steep snowy street. People push from behind, wheels spin and spray snow, the bus rocks and finally moves a little. The camera is locked with slight handheld movement.
404|8|Fairy chimneys under deep snow in a blizzard. Snow streams sideways, a small warm light in one cave window goes on. The camera glides slowly sideways.
405|8|Two climbers with headlamps stand before a huge frozen waterfall. Their beams climb slowly up the ice wall and make it glow blue from inside. The camera rises slowly along the ice.
406|8|A shepherd with a lantern leads a long line of sheep through a snowstorm. They walk past the camera one after another, wind blows snow across them. The camera slides with them.
408|8|A greenhouse aisle under magenta lamps. Vapour drifts between tomato plants, workers move along the rows, outside the glass snow slides down. The camera glides forward along the aisle.
410|8|A bakery at night seen from behind the baker. He slides a peel into the open fire oven, pulls out a round loaf and turns toward the long queue in the snow. The camera pushes in slowly.
411|8|A stone tower above tangled snowy roofs in heavy snowfall. Snow falls thick, a few windows light up one by one. The camera flies slowly forward and around the tower.
501|8|Seagulls walk on new ice under a bridge, reflections of the bridge lights shimmer. One gull slips, spreads its wings, then all of them take off. The camera is locked.
503|8|Children slide on a frozen inlet beside anglers sitting at holes in the ice with lanterns. One child runs, slides past the camera and falls laughing. The camera follows slowly.
504|8|Black sea water rushes between two white frozen shores, ice plates break off, turn and drift past quickly, sea smoke drifts over the water. The camera flies slowly along the current.
505|8|A small sea tower on an islet is coated in thick ice. Heavy waves break against the rocks and the spray freezes on the walls. The camera drifts slowly around it.
506|8|A small fire on a frost white desert dune ridge. Sparks rise into the starry sky, frost glitters, two wrapped people move closer to the fire. The camera glides slowly forward.
510|8|An icebreaker pushes straight ahead, the ice cracks in long lines in front of the bow, plates tilt and black water opens. The camera flies slowly backward in front of the ship.
601|10|High aerial of a huge snowy city at night. District after district the lights go out, from the horizon toward the camera, until nearly everything is black. The camera is locked.
602|8|A completely dark snowbound apartment block with one single lit window. Snow falls. A small silhouette passes behind the lit window. The camera pushes in very slowly.
604|8|Hands in wool gloves around a small stove flame. One hand lowers a metal cup of snow over the flame, the snow slowly melts and steam rises. The camera is locked close.
606|8|Inside a stopped metro carriage used as a bedroom. A lamp sways, an adult reads to children under blankets, they lean closer. The camera glides forward slowly.
608|8|A tropical river at night with huge columns of steam. A canoe with a lantern glides slowly toward the camera through the steam. The camera is locked low over the water.
609|8|Macro of a giant tropical leaf. Frost crystals creep across the green surface, it darkens, the leaf slowly sags and curls. The camera is locked.
611|8|Bonfires in a snowy square before a dark mosque. People feed the fires, sparks shoot up, the circle of silhouettes moves closer. The camera glides slowly around the fire.
612|8|A candle on a window sill beside a crayon sun drawing. Frost grows across the glass from the edges toward the drawing, the flame shrinks and goes out, smoke rises. The camera is locked.
701|8|An empty suspension bridge buried in untouched snow, no lights. Wind drags snow over the deck in long ribbons. The camera glides slowly forward along the deck.
702|8|A silent buried shopping street, a red tram under snow up to its windows. One person with a lantern walks slowly away past the tram and the light gets smaller. The camera follows slowly.
703|8|A passenger ferry gripped by thick ice at its pier. A torch beam moves slowly over the hull and the long icicles, the ice cracks beside the hull. The camera slides slowly along the ship.
705|10|Fast low flight just above black water between ice shelves toward the open sea, thick steam streams past the camera and opens to reveal dark waves. The camera flies forward continuously.
707|8|Earth from orbit in darkness with almost no city lights left, white frozen continents. Slow swirling clouds move, one last cluster of lights flickers and dies. The camera drifts slowly.
708|8|A dark window from outside, a crayon sun drawing sealed behind thick ice. A torch beam moves slowly across the ice and for a moment the yellow sun lights up, then it is dark again. The camera pushes in slowly.
709|8|A lone figure with a lantern stands on a snowy hill above a dead white city. Wind pulls the coat, the lantern flickers, the figure slowly raises it. The camera glides slowly around.
801|10|A thin line of orange light on a black horizon over a frozen sea. The line slowly grows brighter and wider, silhouettes on the shore turn toward it. The camera is locked.
802|8|Sunlight touches the very top of an ice covered bridge tower and slides slowly down while the city below is still dark blue. The camera is locked.
803|8|A crayon sun drawing on an icy window. Real sunlight slowly floods in from outside, the paper begins to glow, drops run down the glass. The camera pushes in slowly.
804|8|A street full of deep snow at dawn. Doors open one after another, people step out, shade their eyes and look up as the light grows on the walls. The camera is locked.
805|8|Snow covered mosque domes blaze white in the sun, a large cloud of pigeons takes off and crosses the frame. The camera rises slowly.
806|8|Earth from orbit at sunrise. The bright crescent of light widens and races across frozen white continents. The camera drifts slowly.
807|8|A thick frosted wall thermometer in bright sunlight, and yet the mercury keeps sinking slowly. Ice glitters. The camera is locked.
808|10|Wide aerial of a white frozen city in low golden sun with a dark strait steaming through the middle. Steam drifts and glows in the light. The camera rises slowly and keeps rising.
"""
C = [dict(id="u_" + a, kaynak=a, sure=int(s), deneme=1, hareket=BAS + h + SON) for a, s, h in (l.split("|", 2) for l in P.strip().split("\n"))]
json.dump({"cekim": C}, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "uzun_planlar.json"), "w"), ensure_ascii=False, indent=0)
print(len(C), "plan", sum(c["sure"] for c in C), "sn")
