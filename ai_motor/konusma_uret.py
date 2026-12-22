"""Konuşan karakter çekimi: başlangıç karesi + konuşma sesi → dudak senkronlu video (InfiniteTalk, it_env içinde).
Denenecek ayarlar sırayla (ilk çalışan /content/it_ayar.json'a yazılır, sonraki satırlar doğrudan onu kullanır):
  1) LoRA gömülü int8/fp8, 6 adım   2) LoRA'sız int8/fp8, 20 adım (yavaş ama çalışır)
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
# L4'te her adım ~4,5 dk (22 Ara ölçümü). 10 sn'lik replik 4 parça × 6 adım = ~110 dk → zaman aşımı. Bunun yerine ilk 2 parça
# (81 + 72 = 153 kare, 25 fps → 6,1 sn) konuşur; kalan sürede kurgu dinleyen karaktere keser, ses sürer.
KARE_SAYISI = int(os.environ.get("KONUSMA_KARE", "153"))
ADIM = int(os.environ.get("KONUSMA_ADIM", "4"))              # LoRA'lı model 4–8 adım için eğitildi
TABAN = (f"{shlex.quote(PY)} generate_infinitetalk.py --ckpt_dir {AG}/Wan2.1-I2V-14B-480P "
         f"--wav2vec_dir {AG}/chinese-wav2vec2-base --infinitetalk_dir {AG}/InfiniteTalk/single/infinitetalk.safetensors "
         f"--size {BOYUT} --mode streaming --motion_frame 9 --max_frame_num {KARE_SAYISI}")
AYARLAR = []
for q in ("int8", "fp8"):
    for ek in ("_lora", ""):
        f = f"{AG}/InfiniteTalk/quant_models/infinitetalk_single_{q}{ek}.safetensors"
        if os.path.exists(f):
            # LoRA'sız ağırlıkta 4 adım bozuk görüntü verir (depo, nicemlenmiş modele --lora_dir'i yok sayar) → 20 adım
            adim = f" --sample_steps {ADIM} --sample_shift 2 --sample_text_guide_scale 1.0 --sample_audio_guide_scale 2.0" if ek else " --sample_steps 20"
            # 24 GB kartta ağırlığın ~11 GB'ı kalıcı durur (her adımda RAM↔GPU taşıma beklemesi kalkar); sığmazsa 0 ile yavaş ama güvenli
            for hiz, kalici in (("_hizli", 11_000_000_000), ("", 0)):
                AYARLAR.append((q + ek + hiz, f" --quant {q} --quant_dir {f}{adim} --num_persistent_param_in_dit {kalici}"))
AYARLAR.sort(key=lambda a: "_lora" not in a[0])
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
    r = subprocess.run(f"cd {DEPO} && export PATH={shlex.quote(os.path.dirname(PY))}:$PATH && timeout 5400 {TABAN}{ek} --input_json {shlex.quote(girdi)} --save_file {shlex.quote(taban_ad)}",
                       shell=True, capture_output=True, text=True)
    open(f"{KOK}/it_son.log", "w").write((r.stdout or "") + (r.stderr or ""))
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
