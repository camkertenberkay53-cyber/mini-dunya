extends Node3D
## Cinematic History Engine — 10 saniyelik, konu bağımsız fragman prototipi.
## 4 plan: geniş yaklaşma -> yan takip -> kılıç aksiyonu -> final kahraman pozu.
## Yalnızca repodaki MPFB/ekipman GLB'leri, Godot, yerel parçacıklar ve kamera hareketi kullanır.
## Ücretli video API'si, Gemini, Veo veya GPU modeli çağırmaz.
## CI doğrulaması: ayrı prototip workflow'u; ana üretim hattına bağlı değildir.

const DONATICI := preload("res://sahneler/donatici.gd")
const KALABALIK := preload("res://sahneler/kalabalik.gd")
const FILM := preload("res://sahneler/film.gd")
const SINEMA := preload("res://sahneler/sinema.gd")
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
var _rakip: Dictionary = {}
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
var _film: ShaderMaterial = null
var _sinema: ShaderMaterial = null
var _film_odak := 24.0
var _sancaklar: Array[Dictionary] = []
var _uzak_osmanli: Node3D
var _uzak_akkoyunlu: Node3D


func _ready() -> void:
	_takimlari_yukle()
	_dunya_kur()
	_karakterleri_kur()
	_uzak_ordu_kur()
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
	zemin.name = "DokuluKuruSavasDuzlugu"
	var duzlem := PlaneMesh.new()
	duzlem.size = Vector2(180.0, 180.0)
	duzlem.subdivide_width = 112
	duzlem.subdivide_depth = 112
	zemin.mesh = duzlem

	var zemin_shader := Shader.new()
	zemin_shader.code = """
shader_type spatial;
render_mode diffuse_burley;
varying vec3 dunya;
float hash21(vec2 p) {
	return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453);
}
float noise21(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	float a = hash21(i);
	float b = hash21(i + vec2(1.0, 0.0));
	float c = hash21(i + vec2(0.0, 1.0));
	float d = hash21(i + vec2(1.0, 1.0));
	return mix(mix(a, b, f.x), mix(c, d, f.x), f.y);
}
float fbm(vec2 p) {
	float v = 0.0;
	float a = 0.5;
	for (int i = 0; i < 5; i++) {
		v += a * noise21(p);
		p = p * 2.03 + vec2(1.7, 9.2);
		a *= 0.5;
	}
	return v;
}
void vertex() {
	dunya = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	float buyuk = fbm(dunya.xz * 0.018) * 1.0;
	float ince = fbm(dunya.xz * 0.11) * 0.16;
	VERTEX.y += buyuk + ince;
	dunya.y = VERTEX.y;
}
void fragment() {
	float buyuk = fbm(dunya.xz * 0.032);
	float ince = fbm(dunya.xz * 0.42);
	float kum = fbm(dunya.xz * 1.6);
	vec3 koyu = vec3(0.105, 0.083, 0.058);
	vec3 orta = vec3(0.235, 0.175, 0.112);
	vec3 acik = vec3(0.37, 0.275, 0.165);
	vec3 renk = mix(koyu, orta, smoothstep(0.24, 0.72, buyuk));
	renk = mix(renk, acik, smoothstep(0.58, 0.82, ince) * 0.28);
	renk *= 0.88 + kum * 0.24;
	float iz = 1.0 - smoothstep(0.0, 0.10, abs(dunya.x - 0.6 * sin(dunya.z * 0.055)));
	renk *= 1.0 - iz * 0.08;
	ALBEDO = renk;
	ROUGHNESS = 0.98;
}
"""
	var zemin_mat := ShaderMaterial.new()
	zemin_mat.shader = zemin_shader
	zemin.material_override = zemin_mat
	zemin.position.y = -0.04
	add_child(zemin)

	_arka_sirt(Vector3(-28.0, -2.0, -48.0), Vector3(22.0, 4.5, 8.0), Color(0.075, 0.095, 0.09))
	_arka_sirt(Vector3(24.0, -2.5, -54.0), Vector3(26.0, 5.0, 9.0), Color(0.095, 0.115, 0.105))
	_arka_sirt(Vector3(0.0, -3.0, -64.0), Vector3(34.0, 5.5, 10.0), Color(0.13, 0.14, 0.115))
	_arka_sirt(Vector3(-48.0, -1.8, -57.0), Vector3(18.0, 4.0, 7.0), Color(0.11, 0.12, 0.105))
	_arka_sirt(Vector3(49.0, -2.3, -61.0), Vector3(21.0, 4.6, 8.5), Color(0.12, 0.13, 0.115))
	_arazi_detaylari_kur()


func _arka_sirt(konum: Vector3, olcek: Vector3, renk: Color) -> void:
	var tepe := MeshInstance3D.new()
	var kure := SphereMesh.new()
	kure.radius = 1.0
	kure.height = 2.0
	kure.radial_segments = 10
	kure.rings = 5
	var mat := StandardMaterial3D.new()
	mat.albedo_color = renk
	mat.roughness = 1.0
	kure.material = mat
	tepe.mesh = kure
	tepe.position = konum
	tepe.scale = olcek
	add_child(tepe)


func _arazi_detaylari_kur() -> void:
	var rng := RandomNumberGenerator.new()
	rng.seed = 1473

	var kaya := SphereMesh.new()
	kaya.radial_segments = 7
	kaya.rings = 4
	kaya.radius = 0.5
	kaya.height = 1.0
	var kaya_mat := StandardMaterial3D.new()
	kaya_mat.albedo_color = Color(0.19, 0.16, 0.125)
	kaya_mat.roughness = 1.0
	kaya.material = kaya_mat
	var kayalar := MultiMesh.new()
	kayalar.transform_format = MultiMesh.TRANSFORM_3D
	kayalar.mesh = kaya
	kayalar.instance_count = 34
	for i in kayalar.instance_count:
		var taraf := -1.0 if i % 2 == 0 else 1.0
		var x := taraf * rng.randf_range(8.5, 25.0)
		var z := rng.randf_range(-22.0, 22.0)
		var olcek := Vector3(rng.randf_range(0.25, 0.8), rng.randf_range(0.18, 0.55), rng.randf_range(0.25, 0.75))
		var basis := Basis(Vector3.UP, rng.randf_range(-PI, PI)).scaled(olcek)
		kayalar.set_instance_transform(i, Transform3D(basis, Vector3(x, olcek.y * 0.45 - 0.02, z)))
	var kaya_dugum := MultiMeshInstance3D.new()
	kaya_dugum.name = "SavasaDagilmisKayalar"
	kaya_dugum.multimesh = kayalar
	kaya_dugum.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(kaya_dugum)

	var ot := CylinderMesh.new()
	ot.top_radius = 0.004
	ot.bottom_radius = 0.028
	ot.height = 0.34
	ot.radial_segments = 5
	var ot_mat := StandardMaterial3D.new()
	ot_mat.albedo_color = Color(0.34, 0.285, 0.17)
	ot_mat.roughness = 1.0
	ot.material = ot_mat
	var otlar := MultiMesh.new()
	otlar.transform_format = MultiMesh.TRANSFORM_3D
	otlar.mesh = ot
	otlar.instance_count = 190
	for i in otlar.instance_count:
		var x := rng.randf_range(-25.0, 25.0)
		var z := rng.randf_range(-23.0, 23.0)
		if absf(x) < 7.0:
			x = signf(x if not is_zero_approx(x) else 1.0) * rng.randf_range(7.5, 12.5)
		var boy := rng.randf_range(0.65, 1.35)
		var don := Basis(Vector3.UP, rng.randf_range(-PI, PI)).scaled(Vector3.ONE * boy)
		otlar.set_instance_transform(i, Transform3D(don, Vector3(x, 0.13 * boy, z)))
	var ot_dugum := MultiMeshInstance3D.new()
	ot_dugum.name = "KuruOtlar"
	ot_dugum.multimesh = otlar
	ot_dugum.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(ot_dugum)

	var sancak_renkleri := [Color(0.34, 0.075, 0.055), Color(0.12, 0.16, 0.23)]
	for i in 4:
		var taraf := -1.0 if i < 2 else 1.0
		var z := -9.0 if i % 2 == 0 else 9.0
		var direk := MeshInstance3D.new()
		var direk_mesh := CylinderMesh.new()
		direk_mesh.top_radius = 0.025
		direk_mesh.bottom_radius = 0.055
		direk_mesh.height = 3.6
		direk_mesh.radial_segments = 7
		var direk_mat := StandardMaterial3D.new()
		direk_mat.albedo_color = Color(0.16, 0.095, 0.055)
		direk_mat.roughness = 0.9
		direk_mesh.material = direk_mat
		direk.mesh = direk_mesh
		direk.position = Vector3(taraf * 12.0, 1.75, z)
		add_child(direk)

		var bayrak := MeshInstance3D.new()
		var bez := PlaneMesh.new()
		bez.size = Vector2(0.9, 0.62)
		var bayrak_mat := StandardMaterial3D.new()
		bayrak_mat.albedo_color = sancak_renkleri[i % sancak_renkleri.size()]
		bayrak_mat.roughness = 0.84
		bayrak_mat.cull_mode = BaseMaterial3D.CULL_DISABLED
		bayrak_mat.emission_enabled = true
		bayrak_mat.emission = bayrak_mat.albedo_color * 0.12
		bez.material = bayrak_mat
		bayrak.mesh = bez
		bayrak.position = direk.position + Vector3(0.42 * taraf, 1.15, 0.0)
		bayrak.rotation.x = PI * 0.5
		add_child(bayrak)
		_sancaklar.append({"dugum": bayrak, "faz": float(i) * 1.7, "temel": bayrak.rotation.z})

	var kazik_mat := StandardMaterial3D.new()
	kazik_mat.albedo_color = Color(0.15, 0.09, 0.05)
	kazik_mat.roughness = 0.95
	for taraf in [-1.0, 1.0]:
		for i in 5:
			var kazik := MeshInstance3D.new()
			var km := CylinderMesh.new()
			km.top_radius = 0.012
			km.bottom_radius = 0.065
			km.height = 1.1
			km.radial_segments = 5
			km.material = kazik_mat
			kazik.mesh = km
			kazik.position = Vector3(taraf * 9.8, 0.5, -10.0 + i * 5.0)
			kazik.rotation.z = taraf * deg_to_rad(9.0 + float(i % 2) * 5.0)
			add_child(kazik)


func _uzak_ordu_kur() -> void:
	# Uzak hatlar aynı portre kadrajının içinde, sol ve sağ kanatta.
	# MultiMesh yönü asker yüzünü hareket vektörünün tersine çevirir: iki hat birbirine bakar.
	var arazi := {"duz_yari": 26.0, "tepe_yuksekligi": 1.2}
	var ortak := {
		"adet": 40,
		"blok": 4,
		"mesafe_m": [1.5, 8.0],
		"saf_genislik": 12,
		"yan_aralik_m": 0.95,
		"sira_aralik_m": 1.3,
		"animasyon": "Walk_Formal_Loop",
		"poz_cesidi": 3,
		"sadelestir_oran": 1.0,
		"golge": false,
		"cesit": CESIT
	}
	var osmanli := ortak.duplicate(true)
	osmanli["takimlar"] = ["osm_yeniceri_kilic"]
	var akkoyunlu := ortak.duplicate(true)
	akkoyunlu["takimlar"] = ["akk_zirhli_mizrak"]
	_uzak_osmanli = Node3D.new()
	_uzak_osmanli.name = "UzakOsmanliOrdusu"
	add_child(_uzak_osmanli)
	_uzak_akkoyunlu = Node3D.new()
	_uzak_akkoyunlu.name = "UzakAkkoyunluOrdusu"
	add_child(_uzak_akkoyunlu)
	var n1 := KALABALIK.kur(_uzak_osmanli, osmanli, _takimlar, arazi, Vector3(-2.8, 0.0, -24.0), Vector3(-1.0, 0.0, 0.0), 314159)
	var n2 := KALABALIK.kur(_uzak_akkoyunlu, akkoyunlu, _takimlar, arazi, Vector3(2.8, 0.0, -24.0), Vector3(1.0, 0.0, 0.0), 271828)
	print("UZAK_ORDU_MULTI_MESH: ", n1 + n2, " asker; yalnız açılış geniş planında görünür")


func _karakterleri_kur() -> void:
	# İki hat artık Z ekseninde üst üste değil: sol Osmanlı ve sağ Akkoyunlu.
	# Her iki taraf da merkezdeki çarpışma noktasına doğru X ekseninde ilerler.
	var osmanli: Dictionary = _takimlar.get("osm_yeniceri_kilic", {})
	var akkoyunlu: Dictionary = _takimlar.get("akk_zirhli_mizrak", {})
	if osmanli.is_empty() or akkoyunlu.is_empty():
		push_error("Tarihî takımlar eksik: osm_yeniceri_kilic / akk_zirhli_mizrak.")
		get_tree().quit(3)
		return

	_kahraman = _oyuncu_ekle(osmanli, Vector3(-8.5, 0.0, -9.0), 90.0, 1.05, "Walk_Formal_Loop", true, 2701)
	_oyuncu_ekle(osmanli, Vector3(-11.5, 0.0, -12.0), 90.0, 0.96, "Walk_Formal_Loop", false, 2702)
	_oyuncu_ekle(osmanli, Vector3(-12.5, 0.0, -16.0), 90.0, 0.92, "Walk_Formal_Loop", false, 2703)
	_oyuncu_ekle(osmanli, Vector3(-15.5, 0.0, -10.0), 90.0, 0.88, "Walk_Formal_Loop", false, 2704)
	_oyuncu_ekle(osmanli, Vector3(-16.0, 0.0, -18.0), 90.0, 0.88, "Walk_Formal_Loop", false, 2705)

	_rakip = _oyuncu_ekle(akkoyunlu, Vector3(8.5, 0.0, -9.0), -90.0, 1.02, "Walk_Formal_Loop", false, 2801)
	_oyuncu_ekle(akkoyunlu, Vector3(11.5, 0.0, -12.0), -90.0, 0.96, "Walk_Formal_Loop", false, 2802)
	_oyuncu_ekle(akkoyunlu, Vector3(12.5, 0.0, -16.0), -90.0, 0.92, "Walk_Formal_Loop", false, 2803)
	_oyuncu_ekle(akkoyunlu, Vector3(15.5, 0.0, -10.0), -90.0, 0.88, "Walk_Formal_Loop", false, 2804)
	_oyuncu_ekle(akkoyunlu, Vector3(16.0, 0.0, -18.0), -90.0, 0.88, "Walk_Formal_Loop", false, 2805)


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
		"yon_derece": yon,
		"yon_carpani": yon_carpani,
		"kahraman": kahraman,
		"tohum": tohum,
		"atak_zamani": 6.0 if kahraman else (6.65 if tohum == 2801 else 99.0),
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

	var isik_verisi := {
		"sis": {"renk": [0.37, 0.34, 0.27]},
		"gunes": {"renk": [1.0, 0.72, 0.49]}
	}
	var film_ayar := {
		"pus_renk": [0.37, 0.34, 0.27],
		"pus_gunes": [1.0, 0.78, 0.56],
		"pus_yogunluk": 0.0022,
		"pus_bas": 28.0,
		"pus_max": 0.30,
		"pus_yukseklik": 0.012,
		"ao_guc": 0.28,
		"ao_yaricap": 0.52,
		"dof_guc": 0.24,
		"dof_max": 1.35,
		"dof_bas": 1.8,
		"dof_fizik": 0.0,
		"egri": 0.13,
		"siyah": 0.006,
		"doygunluk": 0.9
	}
	_film = FILM.kur(_kamera, film_ayar, isik_verisi)

	var sinema_ayar := {
		"vinyet": 0.24,
		"vinyet_yumusak": 0.68,
		"golge_ton": [0.94, 0.98, 1.04],
		"isik_ton": [1.04, 1.0, 0.94],
		"ton_guc": 0.72,
		"gren": 0.012,
		"renk_profili": {
			"kontrast": 1.10,
			"golge_derinlik": 0.08,
			"vurgu_sikistir": 0.28,
			"doygunluk": 0.9,
			"ten_koru": 0.46,
			"gren": 0.012
		}
	}
	_sinema = SINEMA.kur(self, sinema_ayar)


func _parcaciklari_kur() -> void:
	_toz = _parcacik_kur(44, Color(0.40, 0.27, 0.16, 0.20), Vector3(8.0, 0.45, 6.0), 0.10, 0.34)
	_toz.name = "AtTozuVeZeminTozu"
	_toz.position = Vector3(0.0, 0.22, -5.0)
	_toz.scale_amount_min = 0.55
	_toz.scale_amount_max = 1.25
	_toz.lifetime = 3.8

	_duman = _parcacik_kur(28, Color(0.22, 0.235, 0.25, 0.22), Vector3(12.0, 1.8, 4.5), 0.04, 0.22)
	_duman.name = "UzakSavasDumani"
	_duman.position = Vector3(-9.0, 0.2, 2.0)
	_duman.gravity = Vector3(0.0, -0.04, 0.0)
	_duman.initial_velocity_min = 0.15
	_duman.initial_velocity_max = 0.44
	_duman.scale_amount_min = 0.9
	_duman.scale_amount_max = 2.2
	_duman.lifetime = 6.5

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
			var alfa := pow(kenar, 1.35) * clampf(damar, 0.26, 0.78) * 0.36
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
	p.scale_amount_min = 0.5
	p.scale_amount_max = 1.0
	p.color = renk

	var kart := QuadMesh.new()
	kart.size = Vector2(0.68, 0.68)
	var malzeme := StandardMaterial3D.new()
	malzeme.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	malzeme.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	malzeme.billboard_mode = BaseMaterial3D.BILLBOARD_ENABLED
	malzeme.albedo_texture = _parcacik_dokusu()
	malzeme.albedo_color = Color.WHITE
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
		var yon_radyan := deg_to_rad(float(oyuncu["yon_derece"]))
		var ileri := Vector3(sin(yon_radyan), 0.0, cos(yon_radyan))
		var hiz: float = oyuncu["hiz"] * float(oyuncu["yon_carpani"])
		var hareket_suresi := minf(an, 6.15)
		kok.position = bas + ileri * hiz * hareket_suresi
		DONATICI.guncelle(oyuncu["model"])

		if an >= float(oyuncu["atak_zamani"]) and not oyuncu["atak"]:
			_animasyon_degistir(oyuncu, "Sword_Attack", false)
			oyuncu["atak"] = true
		if an >= 8.15 and not oyuncu["son"]:
			_animasyon_degistir(oyuncu, "Idle_Loop", true)
			oyuncu["son"] = true

	var hp: Vector3 = _kahraman["kok"].global_position
	if an < 3.0:
		# PLAN 1 — iki tarihî hattı aynı karede tutan yüksek, çapraz establishing shot.
		var u := smoothstep(0.0, 1.0, an / 3.0)
		_kamera.position = Vector3(0.0, 8.8 - 0.3 * u, 16.5 - 0.6 * u)
		_kamera.fov = lerpf(64.0, 61.0, u)
		_kamera.look_at(Vector3(0.0, 1.0, -12.0), Vector3.UP)
		_film_odak = 28.0
	elif an < 5.8:
		# PLAN 2 — yan takip; iki tarafı ve yaklaşan çarpışma hattını kaybetme.
		var u := smoothstep(0.0, 1.0, (an - 3.0) / 2.8)
		_kamera.position = hp + Vector3(0.0, 3.0 - 0.2 * u, 9.2 - 0.4 * u)
		_kamera.fov = lerpf(50.0, 47.0, u)
		_kamera.look_at(hp + Vector3(0.0, 1.15, 0.0), Vector3.UP)
		_film_odak = 11.0
	elif an < 8.15:
		# PLAN 3 — kontrollü orta plan; aksiyonu gösterirken rakip hattı kadrajda tut.
		var u := smoothstep(0.0, 1.0, (an - 5.8) / 2.35)
		var rakip_pos: Vector3 = _rakip["kok"].global_position if not _rakip.is_empty() else hp
		var catisma_merkezi := hp.lerp(rakip_pos, 0.5)
		_kamera.position = catisma_merkezi + Vector3(0.0, 3.6 - 0.2 * u, 12.0 - 0.5 * u)
		_kamera.fov = lerpf(60.0, 57.0, u)
		_kamera.look_at(catisma_merkezi + Vector3(0.0, 1.0, 0.0), Vector3.UP)
		_film_odak = 12.0
	else:
		# PLAN 4 — kahraman ve karşı hat aynı kompozisyonda; başlık alt güvenli alanda.
		var u := smoothstep(0.0, 1.0, (an - 8.15) / 1.85)
		_kamera.position = hp + Vector3(0.0, 2.6, 8.2 - 0.3 * u)
		_kamera.fov = lerpf(42.0, 40.0, u)
		_kamera.look_at(hp + Vector3(0.0, 1.45, 0.0), Vector3.UP)
		_film_odak = 8.0

	if _toz:
		_toz.global_position = hp + Vector3(0.0, 0.25, -2.0)
	if _ates_isigi:
		_ates_isigi.light_energy = 1.1 + 0.32 * sin(an * 13.0) + 0.13 * sin(an * 23.0)
	for sancak in _sancaklar:
		var bayrak: Node3D = sancak["dugum"]
		bayrak.rotation.z = float(sancak["temel"]) + 0.055 * sin(an * 2.1 + float(sancak["faz"]))
	if _film:
		var gunes_yonu := Vector3(0.22, 0.68, 0.70).normalized()
		FILM.guncelle(_film, gunes_yonu, _film_odak, _kamera.fov)
	if _sinema:
		_sinema.set_shader_parameter("kare", roundf(an * 24.0))

	var uzak_ordu_gorunur := an < 3.0
	if _uzak_osmanli:
		_uzak_osmanli.visible = uzak_ordu_gorunur
	if _uzak_akkoyunlu:
		_uzak_akkoyunlu.visible = uzak_ordu_gorunur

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
