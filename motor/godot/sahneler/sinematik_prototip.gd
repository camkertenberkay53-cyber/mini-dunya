extends Node3D
## Cinematic History Engine — 10 saniyelik, konu bağımsız fragman prototipi.
## 4 plan: geniş yaklaşma -> yan takip -> kılıç aksiyonu -> final kahraman pozu.
## Yalnızca repodaki MPFB/ekipman GLB'leri, Godot, yerel parçacıklar ve kamera hareketi kullanır.
## Ücretli video API'si, Gemini, Veo veya GPU modeli çağırmaz.
## CI doğrulaması: ayrı prototip workflow'u; ana üretim hattına bağlı değildir.

const DONATICI := preload("res://sahneler/donatici.gd")
const TAKIM_DOSYASI := "res://varlik/faz3/takimlar.json"
const SAHNE_SURE := 10.0
const CESIT := {
	"acik": true,
	"kumas_ton": 0.16,
	"kumas_deger": [0.84, 1.12],
	"deri_deger": [0.88, 1.08],
	"metal_deger": [0.94, 1.05],
	"ten": [0.88, 1.05],
	"ten_sicak": 0.22,
	"sac": [0.28, 0.92],
	"genislik": [0.96, 1.045]
}

var _takimlar: Dictionary = {}
var _oyuncular: Array[Dictionary] = []
var _kahraman: Dictionary = {}
var _kamera: Camera3D
var _zaman := 0.0
var _aksiyon_basladi := false
var _final_basladi := false
var _baslik_zemin: ColorRect
var _baslik: Label
var _alt_baslik: Label
var _toz: CPUParticles3D
var _duman: CPUParticles3D
var _ates_isigi: OmniLight3D


func _ready() -> void:
	_takimlari_yukle()
	_dunya_kur()
	_karakterleri_kur()
	_kamerayi_kur()
	_parcaciklari_kur()
	_baslik_kur()
	_guncelle(0.0)


func _takimlari_yukle() -> void:
	var metin := FileAccess.get_file_as_string(TAKIM_DOSYASI)
	var veri = JSON.parse_string(metin)
	if not (veri is Array):
		push_error("Takım kataloğu okunamadı: " + TAKIM_DOSYASI)
		get_tree().quit(2)
		return
	for takim in veri:
		if takim is Dictionary and takim.has("ad"):
			_takimlar[str(takim["ad"])] = takim


func _dunya_kur() -> void:
	var env := Environment.new()
	var sky := Sky.new()
	var sky_mat := ProceduralSkyMaterial.new()
	sky_mat.sky_top_color = Color(0.035, 0.065, 0.115)
	sky_mat.sky_horizon_color = Color(0.43, 0.37, 0.28)
	sky_mat.ground_bottom_color = Color(0.055, 0.045, 0.04)
	sky_mat.ground_horizon_color = Color(0.25, 0.23, 0.18)
	sky_mat.sun_angle_max = 18.0
	sky.sky_material = sky_mat
	env.background_mode = Environment.BG_SKY
	env.sky = sky
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color(0.43, 0.48, 0.60)
	env.ambient_light_energy = 0.42
	env.tonemap_mode = Environment.TONE_MAPPER_AGX
	env.tonemap_exposure = 1.08
	env.fog_enabled = true
	env.fog_light_color = Color(0.37, 0.34, 0.27)
	env.fog_density = 0.012
	env.fog_sky_affect = 0.34
	env.fog_height = 1.8
	env.fog_height_density = 0.035
	env.glow_enabled = true
	env.glow_intensity = 0.24
	env.glow_bloom = 0.08
	env.adjustment_enabled = true
	env.adjustment_contrast = 1.16
	env.adjustment_saturation = 0.86
	var dunya := WorldEnvironment.new()
	dunya.environment = env
	add_child(dunya)

	var ana_isik := DirectionalLight3D.new()
	ana_isik.name = "AltinTersIsik"
	ana_isik.rotation_degrees = Vector3(-24.0, -32.0, 0.0)
	ana_isik.light_color = Color(1.0, 0.72, 0.49)
	ana_isik.light_energy = 1.75
	ana_isik.shadow_enabled = true
	ana_isik.directional_shadow_max_distance = 45.0
	add_child(ana_isik)

	var dolgu := DirectionalLight3D.new()
	dolgu.name = "SogukDolgu"
	dolgu.rotation_degrees = Vector3(-18.0, 148.0, 0.0)
	dolgu.light_color = Color(0.48, 0.59, 0.82)
	dolgu.light_energy = 0.42
	dolgu.shadow_enabled = false
	add_child(dolgu)

	var zemin := MeshInstance3D.new()
	zemin.name = "KuruSavasDuzlugu"
	var duzlem := PlaneMesh.new()
	duzlem.size = Vector2(180.0, 180.0)
	zemin.mesh = duzlem
	var zemin_mat := StandardMaterial3D.new()
	zemin_mat.albedo_color = Color(0.19, 0.19, 0.14)
	zemin_mat.roughness = 1.0
	var zemin_noise := FastNoiseLite.new()
	zemin_noise.noise_type = FastNoiseLite.TYPE_SIMPLEX
	zemin_noise.frequency = 0.028
	zemin_noise.fractal_octaves = 4
	var zemin_doku := NoiseTexture2D.new()
	zemin_doku.width = 512
	zemin_doku.height = 512
	zemin_doku.noise = zemin_noise
	zemin_mat.albedo_texture = zemin_doku
	zemin.material_override = zemin_mat
	zemin.position.y = -0.04
	add_child(zemin)

	_arka_sirt(Vector3(-28.0, -2.0, -48.0), Vector3(22.0, 4.5, 8.0), Color(0.085, 0.105, 0.085))
	_arka_sirt(Vector3(24.0, -2.5, -54.0), Vector3(26.0, 5.0, 9.0), Color(0.11, 0.13, 0.10))
	_arka_sirt(Vector3(0.0, -3.0, -64.0), Vector3(34.0, 5.5, 10.0), Color(0.14, 0.15, 0.11))


func _arka_sirt(konum: Vector3, olcek: Vector3, renk: Color) -> void:
	var tepe := MeshInstance3D.new()
	var kure := SphereMesh.new()
	kure.radius = 1.0
	kure.height = 2.0
	var mat := StandardMaterial3D.new()
	mat.albedo_color = renk
	mat.roughness = 1.0
	kure.material = mat
	tepe.mesh = kure
	tepe.position = konum
	tepe.scale = olcek
	add_child(tepe)


func _karakterleri_kur() -> void:
	# Otlukbeli pilotu: yalnız katalogda gerçekten bulunan 15. yy Osmanlı ve Akkoyunlu takımları.
	var osmanli: Dictionary = _takimlar.get("osm_yeniceri_kilic", {})
	var akkoyunlu: Dictionary = _takimlar.get("akk_zirhli_mizrak", {})
	if osmanli.is_empty() or akkoyunlu.is_empty():
		push_error("Tarihî takımlar eksik: osm_yeniceri_kilic / akk_zirhli_mizrak.")
		get_tree().quit(3)
		return

	# Ön hat: Yeniçeri kılıçlılar. Arkadaki iki asker ölçek ve tohum farklarıyla aynı rigden çeşitlenir.
	_kahraman = _oyuncu_ekle(osmanli, Vector3(0.0, 0.0, -8.0), 0.0, 1.38, "Sprint_Loop", true, 2701)
	_oyuncu_ekle(osmanli, Vector3(-3.2, 0.0, -10.5), 0.0, 1.12, "Sprint_Loop", false, 2702)
	_oyuncu_ekle(osmanli, Vector3(3.2, 0.0, -10.5), 0.0, 1.10, "Sprint_Loop", false, 2703)
	_oyuncu_ekle(osmanli, Vector3(-6.0, 0.0, -15.0), 0.0, 0.94, "Walk_Loop", false, 2704)
	_oyuncu_ekle(osmanli, Vector3(6.0, 0.0, -15.0), 0.0, 0.96, "Walk_Loop", false, 2705)

	# Karşı hat: Akkoyunlu zırhlı mızraklılar; karşılıklı yön ve hareket vektörleri birbirine bakar.
	_oyuncu_ekle(akkoyunlu, Vector3(-3.2, 0.0, 10.0), 180.0, 1.08, "Sprint_Loop", false, 2801, -1.0)
	_oyuncu_ekle(akkoyunlu, Vector3(0.0, 0.0, 11.5), 180.0, 1.12, "Sprint_Loop", false, 2802, -1.0)
	_oyuncu_ekle(akkoyunlu, Vector3(3.2, 0.0, 10.0), 180.0, 1.06, "Sprint_Loop", false, 2803, -1.0)
	_oyuncu_ekle(akkoyunlu, Vector3(-6.0, 0.0, 15.0), 180.0, 0.92, "Walk_Loop", false, 2804, -1.0)
	_oyuncu_ekle(akkoyunlu, Vector3(6.0, 0.0, 15.0), 180.0, 0.94, "Walk_Loop", false, 2805, -1.0)


func _oyuncu_ekle(takim: Dictionary, baslangic: Vector3, yon: float, hiz: float,
		animasyon: String, kahraman: bool, tohum: int, yon_carpani: float = 1.0) -> Dictionary:
	var kok := Node3D.new()
	kok.name = "Oyuncu_%d" % tohum
	add_child(kok)
	var model: Node3D = DONATICI.kur(takim.duplicate(true))
	if model == null:
		push_error("Karakter GLB yüklenemedi: " + str(takim.get("ad", "?")))
		return {}
	kok.add_child(model)
	model.rotation.y = 0.0
	DONATICI.cesitle(model, tohum, CESIT)
	kok.position = baslangic
	kok.rotation.y = deg_to_rad(yon)

	var ap: AnimationPlayer = DONATICI.animasyon_oynatici(model)
	if ap == null:
		push_error("AnimationPlayer bulunamadı: " + str(takim.get("ad", "?")))
		return {}
	if not ap.has_animation(animasyon):
		push_error("Animasyon yok: %s; mevcut=%s" % [animasyon, str(ap.get_animation_list())])
		return {}
	var clip: Animation = ap.get_animation(animasyon)
	clip.loop_mode = Animation.LOOP_LINEAR
	ap.play(animasyon)

	var oyuncu := {
		"kok": kok,
		"model": model,
		"ap": ap,
		"baslangic": baslangic,
		"hiz": hiz,
		"yon": yon_carpani,
		"kahraman": kahraman,
		"tohum": tohum,
		"atak": false,
		"son": false
	}
	_oyuncular.append(oyuncu)
	return oyuncu


func _kamerayi_kur() -> void:
	_kamera = Camera3D.new()
	_kamera.name = "FragmanKamerasi"
	_kamera.current = true
	_kamera.near = 0.08
	_kamera.far = 260.0
	_kamera.fov = 39.0
	add_child(_kamera)


func _parcaciklari_kur() -> void:
	_toz = _parcacik_kur(90, Color(0.30, 0.21, 0.13, 0.16), Vector3(9.0, 1.0, 8.0), 0.12, 0.48)
	_toz.name = "AtTozuVeZeminTozu"
	_toz.position = Vector3(0.0, 0.25, -5.0)

	_duman = _parcacik_kur(48, Color(0.12, 0.105, 0.09, 0.12), Vector3(15.0, 2.5, 6.0), 0.08, 0.28)
	_duman.name = "UzakSavasDumani"
	_duman.position = Vector3(-7.0, 0.5, 3.0)
	_duman.gravity = Vector3(0.0, -0.12, 0.0)
	_duman.initial_velocity_min = 0.15
	_duman.initial_velocity_max = 0.65

	_ates_isigi = OmniLight3D.new()
	_ates_isigi.name = "UzakAtesIsigi"
	_ates_isigi.position = Vector3(-8.0, 2.0, 1.0)
	_ates_isigi.light_color = Color(1.0, 0.36, 0.12)
	_ates_isigi.omni_range = 14.0
	_ates_isigi.light_energy = 1.4
	_ates_isigi.shadow_enabled = false
	add_child(_ates_isigi)


func _parcacik_dokusu() -> Texture2D:
	# Yumuşak, gürültülü alfa diski: parçacıkların kare billboard olarak görünmesini engeller.
	var img := Image.create(128, 128, false, Image.FORMAT_RGBA8)
	var merkez := Vector2(63.5, 63.5)
	for y in range(128):
		for x in range(128):
			var uv := (Vector2(x, y) - merkez) / 63.5
			var r := uv.length()
			var kenar := clampf(1.0 - r, 0.0, 1.0)
			var damar := 0.76 + 0.14 * sin(float(x) * 0.19 + sin(float(y) * 0.11)) \
				+ 0.10 * sin(float(y) * 0.23 + float(x) * 0.07)
			var alfa := pow(kenar, 2.0) * clampf(damar, 0.35, 1.0)
			img.set_pixel(x, y, Color(1.0, 1.0, 1.0, alfa))
	return ImageTexture.create_from_image(img)


func _parcacik_kur(adet: int, renk: Color, alan: Vector3, hiz_min: float, hiz_max: float) -> CPUParticles3D:
	var p := CPUParticles3D.new()
	p.amount = adet
	p.lifetime = 3.0
	p.emitting = true
	p.one_shot = false
	p.explosiveness = 0.0
	p.randomness = 0.85
	p.emission_shape = CPUParticles3D.EMISSION_SHAPE_BOX
	p.emission_box_extents = alan
	p.direction = Vector3(0.0, 1.0, 0.0)
	p.spread = 48.0
	p.gravity = Vector3(0.0, 0.35, 0.0)
	p.initial_velocity_min = hiz_min
	p.initial_velocity_max = hiz_max
	p.damping_min = 0.25
	p.damping_max = 1.0
	p.scale_amount_min = 0.34
	p.scale_amount_max = 0.78
	p.color = Color.WHITE

	var kart := QuadMesh.new()
	kart.size = Vector2(0.42, 0.42)
	var malzeme := StandardMaterial3D.new()
	malzeme.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	malzeme.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	malzeme.billboard_mode = BaseMaterial3D.BILLBOARD_ENABLED
	malzeme.albedo_texture = _parcacik_dokusu()
	malzeme.albedo_color = renk
	malzeme.vertex_color_use_as_albedo = true
	malzeme.no_depth_test = false
	kart.material = malzeme
	p.mesh = kart
	p.visibility_aabb = AABB(Vector3(-40.0, -10.0, -45.0), Vector3(80.0, 30.0, 90.0))
	add_child(p)
	return p


func _baslik_kur() -> void:
	var katman := CanvasLayer.new()
	katman.layer = 8
	add_child(katman)

	_baslik_zemin = ColorRect.new()
	_baslik_zemin.color = Color(0.015, 0.018, 0.025, 0.0)
	_baslik_zemin.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	katman.add_child(_baslik_zemin)

	_baslik = Label.new()
	_baslik.text = "OTLUKBELİ  ·  1473"
	_baslik.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_baslik.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	_baslik.position = Vector2(25.0, 1000.0)
	_baslik.size = Vector2(670.0, 86.0)
	_baslik.add_theme_font_size_override("font_size", 43)
	_baslik.add_theme_color_override("font_color", Color(0.96, 0.88, 0.72))
	katman.add_child(_baslik)

	_alt_baslik = Label.new()
	_alt_baslik.text = "OSMANLI  —  AKKOYUNLU  ·  SAVAŞIN EŞİĞİ"
	_alt_baslik.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_alt_baslik.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	_alt_baslik.position = Vector2(30.0, 1080.0)
	_alt_baslik.size = Vector2(660.0, 42.0)
	_alt_baslik.add_theme_font_size_override("font_size", 17)
	_alt_baslik.add_theme_color_override("font_color", Color(0.78, 0.79, 0.82))
	katman.add_child(_alt_baslik)


func _process(delta: float) -> void:
	_zaman = minf(_zaman + delta, SAHNE_SURE)
	_guncelle(_zaman)


func _guncelle(an: float) -> void:
	if _oyuncular.is_empty() or _kamera == null:
		return

	for oyuncu in _oyuncular:
		var kok: Node3D = oyuncu["kok"]
		var bas: Vector3 = oyuncu["baslangic"]
		var hiz: float = oyuncu["hiz"] * float(oyuncu["yon"])
		var hareket_suresi := minf(an, 6.15)
		kok.position = bas + Vector3(0.0, 0.0, hiz * hareket_suresi)
		DONATICI.guncelle(oyuncu["model"])

		if an >= 6.0 and not oyuncu["atak"] and bool(oyuncu["kahraman"]):
			_animasyon_degistir(oyuncu, "Sword_Attack", false)
			oyuncu["atak"] = true
		elif an >= 6.0 and not oyuncu["atak"] and not bool(oyuncu["kahraman"]):
			_animasyon_degistir(oyuncu, "Sword_Attack", false)
			oyuncu["atak"] = true
		if an >= 8.15 and not oyuncu["son"]:
			_animasyon_degistir(oyuncu, "Idle_Loop", true)
			oyuncu["son"] = true

	var hp: Vector3 = _kahraman["kok"].global_position
	if an < 3.0:
		# PLAN 1 — iki tarihî hattı aynı karede tutan yüksek, çapraz establishing shot.
		var u := smoothstep(0.0, 1.0, an / 3.0)
		_kamera.position = Vector3(19.0 - 2.0 * u, 9.0 - 0.8 * u, 25.0 - 1.5 * u)
		_kamera.fov = lerpf(58.0, 54.0, u)
		_kamera.look_at(Vector3(0.0, 1.0, 0.0), Vector3.UP)
	elif an < 5.8:
		# PLAN 2 — yan takip; iki tarafı ve yaklaşan çarpışma hattını kaybetme.
		var u := smoothstep(0.0, 1.0, (an - 3.0) / 2.8)
		_kamera.position = Vector3(17.0 - 3.0 * u, 5.0 - 0.5 * u, 17.0 - 2.0 * u)
		_kamera.fov = lerpf(52.0, 48.0, u)
		_kamera.look_at(Vector3(0.0, 1.0, 0.0), Vector3.UP)
	elif an < 8.15:
		# PLAN 3 — kontrollü orta plan; aksiyonu gösterirken rakip hattı kadrajda tut.
		var u := smoothstep(0.0, 1.0, (an - 5.8) / 2.35)
		_kamera.position = Vector3(12.0 - 1.5 * u, 4.0 - 0.4 * u, 12.0 - 1.0 * u)
		_kamera.fov = lerpf(48.0, 45.0, u)
		_kamera.look_at(Vector3(0.0, 1.2, 0.0), Vector3.UP)
	else:
		# PLAN 4 — kahraman ve karşı hat aynı kompozisyonda; başlık alt güvenli alanda.
		var u := smoothstep(0.0, 1.0, (an - 8.15) / 1.85)
		_kamera.position = hp + Vector3(5.5 - 0.5 * u, 3.2, 9.0 - 0.5 * u)
		_kamera.fov = lerpf(43.0, 41.0, u)
		_kamera.look_at(hp + Vector3(0.0, 1.5, 2.0), Vector3.UP)

	if _toz:
		_toz.global_position = hp + Vector3(0.0, 0.25, -2.0)
	if _ates_isigi:
		_ates_isigi.light_energy = 1.1 + 0.32 * sin(an * 13.0) + 0.13 * sin(an * 23.0)

	var baslik_alfa := clampf((an - 8.25) / 0.85, 0.0, 1.0)
	if _baslik_zemin:
		_baslik_zemin.color.a = 0.36 * baslik_alfa
	if _baslik:
		_baslik.modulate.a = baslik_alfa
	if _alt_baslik:
		_alt_baslik.modulate.a = baslik_alfa
	
	
func _animasyon_degistir(oyuncu: Dictionary, animasyon: String, dongu: bool) -> void:
	var ap: AnimationPlayer = oyuncu["ap"]
	if ap.has_animation(animasyon):
		var clip: Animation = ap.get_animation(animasyon)
		clip.loop_mode = Animation.LOOP_LINEAR if dongu else Animation.LOOP_NONE
		ap.play(animasyon, 0.12)
	else:
		push_warning("Sinematik prototipte animasyon bulunamadı: " + animasyon)
