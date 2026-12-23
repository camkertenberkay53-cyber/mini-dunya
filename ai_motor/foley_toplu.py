"""foley_uret'in hızlı yolu: modeli BİR kez yükler (offload yok, ~20 GB ekran kartı belleği), bütün klipleri peş peşe işler.
/content/hvfoley_env/bin/python ile, cwd=/content/hvfoley çalıştırılır: foley_toplu.py IS_LISTESI.json MODEL_KLASORU
Bellek yetmezse çıkar; foley_uret.py eksik kalanları tek tek (offload ile) tamamlar."""
import glob, json, os, subprocess, sys, time
sys.path.insert(0, os.getcwd()); isler = json.load(open(sys.argv[1])); model = sys.argv[2]; od = "/tmp/foley_toplu"; os.makedirs(od, exist_ok=True)
sys.argv = ["infer.py", "--model_path", model, "--model_size", "xl", "--csv_path", sys.argv[1], "--output_dir", od]
import torch, infer
a = infer.parse_args(); a.save_video = False; infer.set_manual_seed(1); M, C = infer.load_model(a.model_path, a.config_path, infer.setup_device(a.device, a.gpu_id), enable_offload=False, model_size="xl"); tamam = 0
for k, it in enumerate(isler):
    if os.path.exists(it["cikti"]): continue
    t = time.time(); d = f"{od}/{k}"; os.makedirs(d, exist_ok=True)
    try:
        infer.process_single_video(it["video"], it["istem"], M, C, d, a); w = glob.glob(d + "/*.wav")[0]
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", w, "-vn", "-ac", "1", "-ar", "48000", it["cikti"] + ".tmp.wav"], check=True); os.replace(it["cikti"] + ".tmp.wav", it["cikti"]); tamam += 1
        print(f"FOLEY {k + 1}/{len(isler)} {time.time() - t:.0f} sn", flush=True)
    except torch.OutOfMemoryError: print("FOLEY_BELLEK_YETMEDI", flush=True); sys.exit(2)
    except Exception as e: print(f"foley atlandı [{k}] {type(e).__name__} {str(e)[:200]}", flush=True)
print(f"FOLEY_TOPLU_TAMAM {tamam}/{len(isler)}", flush=True)
