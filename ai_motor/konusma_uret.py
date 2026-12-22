"""Konuşan karakter çekimi: başlangıç karesi + konuşma sesi → dudak senkronlu video (InfiniteTalk, it_env içinde).
Denenecek ayarlar sırayla (ilk çalışan /content/it_ayar.json'a yazılır, sonraki satırlar doğrudan onu kullanır):
  1) lightx2v LoRA 4 adım + FP8 InfiniteTalk (en hızlı)   2) LoRA 4 adım, bf16 (+ düşük VRAM offload)
  3) FP8, 12 adım (LoRA yoksa; yavaş ama çalışır)
Kullanım: python ai_motor/konusma_uret.py KARE.jpg SES.wav "istem" CIKTI.mp4"""
import glob, json, os, shlex, subprocess, sys, time

kare, ses, istem, hedef = sys.argv[1:5]
KOK = os.environ.get("KONUSMA_KOK", "/content")
# koruma: bir satırda bütün ayarlar başarısız olduysa motor bu makinede çalışmıyor demektir → kalan satırlar
# hiç denenmez (her deneme 14B modeli baştan yükler; boşa saatler gitmesin), kurgu kare + ses kullanır
if os.path.exists(f"{KOK}/it_calismiyor"):
    sys.exit("KONUSMA_ATLANDI: motor bu makinede çalışmıyor (önceki satırda tüm ayarlar başarısız)")
DEPO, AG = f"{KOK}/InfiniteTalk", f"{KOK}/it_agirlik"
PY = os.environ.get("KONUSMA_PY", f"{KOK}/it_env/bin/python")
AYAR = f"{KOK}/it_ayar.json"
BOYUT = os.environ.get("KONUSMA_BOYUT", "infinitetalk-480")
LORA = f"{AG}/lora/lightx2v_i2v_480p.safetensors"
QUANT = (glob.glob(f"{AG}/InfiniteTalk/quant_models/*single*fp8*.safetensors") or [None])[0]

TABAN = (f"{shlex.quote(PY)} generate_infinitetalk.py --ckpt_dir {AG}/Wan2.1-I2V-14B-480P "
         f"--wav2vec_dir {AG}/chinese-wav2vec2-base --infinitetalk_dir {AG}/InfiniteTalk/single/infinitetalk.safetensors "
         f"--size {BOYUT} --mode streaming --motion_frame 9 --num_persistent_param_in_dit 0")
AYARLAR = []
if os.path.exists(LORA):
    lora = (f" --lora_dir {LORA} --lora_scale 1.0 --sample_text_guide_scale 1.0 --sample_audio_guide_scale 2.0 "
            "--sample_steps 4 --sample_shift 2")
    if QUANT:
        AYARLAR.append(("lora4_fp8", lora + f" --quant fp8 --quant_dir {QUANT}"))
    AYARLAR.append(("lora4_bf16", lora))
if QUANT:
    AYARLAR.append(("fp8_12", f" --quant fp8 --quant_dir {QUANT} --sample_steps 12"))
if os.path.exists(AYAR):                          # daha önce çalışan ayar öne alınır
    iyi = json.load(open(AYAR)).get("ad")
    AYARLAR.sort(key=lambda a: a[0] != iyi)

girdi = hedef + ".giris.json"
json.dump({"prompt": istem, "cond_video": os.path.abspath(kare), "cond_audio": {"person1": os.path.abspath(ses)}},
          open(girdi, "w"), ensure_ascii=False)
taban_ad = os.path.splitext(os.path.abspath(hedef))[0] + "_it"
for ad, ek in AYARLAR:
    t0 = time.time()
    for f in glob.glob(taban_ad + "*.mp4"):
        os.remove(f)
    r = subprocess.run(f"cd {DEPO} && {TABAN}{ek} --input_json {shlex.quote(girdi)} --save_file {shlex.quote(taban_ad)}",
                       shell=True, capture_output=True, text=True)
    cik = sorted(glob.glob(taban_ad + "*.mp4"), key=os.path.getmtime)
    if r.returncode == 0 and cik:
        os.replace(cik[-1], hedef)
        json.dump({"ad": ad}, open(AYAR, "w"))
        print(f"KONUSMA_TAMAM {ad} {round(time.time() - t0)} sn", flush=True)
        sys.exit(0)
    print(f"ayar {ad} başarısız ({round(time.time() - t0)} sn):", (r.stderr or r.stdout or "")[-900:], flush=True)
if not os.path.exists(AYAR):                       # hiç başarılı ayar görülmediyse makineyi işaretle
    open(f"{KOK}/it_calismiyor", "w").write("tüm ayarlar başarısız")
sys.exit("KONUSMA_HATA: hiçbir ayar çalışmadı")
