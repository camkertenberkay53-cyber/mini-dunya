"""FlashVSR v1.1 (full) denemesi: ham Wan klibi (1280x720) → 1.5x → 1920x1080'e yakın. python /content/md2/colab/flashvsr_dene.py KLIP…
girdi /content/dv/<klip>.mp4 · çıktı /content/fvsr/<klip>.mp4 (24 kareye çıkarma yok; yalnız netleştirme karşılaştırılır)"""
import fcntl, os, subprocess, sys, time
kilit = open('/content/ekran.kilit', 'w'); fcntl.flock(kilit, fcntl.LOCK_EX)      # LTX denemesiyle aynı anda çalışmasın
sys.setdlopenflags(os.RTLD_LAZY | os.RTLD_GLOBAL); os.chdir("/content/FlashVSR/examples/WanVSR"); sys.path.insert(0, os.getcwd())
import torch, infer_flashvsr_v1_1_full as M
EN, BOY = (1152, 2048) if os.environ.get("DIKEY") else (2048, 1152)      # ikisi de 128in katı; kenar kırpılmaz, sonra 1080pye iner
M.compute_scaled_and_target_dims = lambda w0, h0, scale=4, multiple=128: (EN, BOY, EN, BOY)
M.upscale_then_center_crop = lambda img, scale, tW, tH: img.resize((tW, tH), M.Image.BICUBIC)
C = "/content/fvsr"; os.makedirs(C, exist_ok=True); t = time.time(); pipe = M.init_pipeline(); print("YÜKLENDİ", round(time.time() - t), "sn", flush=True)
for k in sys.argv[1:]:
    torch.cuda.empty_cache(); torch.cuda.reset_peak_memory_stats(); t = time.time()
    try:
        LQ, th, tw, F, fps = M.prepare_input_tensor(f"/content/dv/{k}.mp4", scale=1.5, dtype=torch.bfloat16, device="cuda"); v = None
        for parca in (False, True):      # sığmazsa döşemeli dene
            try:
                v = pipe(prompt="", negative_prompt="", cfg_scale=1.0, num_inference_steps=1, seed=0, tiled=parca, LQ_video=LQ, num_frames=F, height=th, width=tw, is_full_block=False, if_buffer=True, topk_ratio=2.0 * 768 * 1280 / (th * tw), kv_ratio=3.0, local_range=11, color_fix=True); break
            except torch.OutOfMemoryError: print("sığmadı, döşemeli" if not parca else "döşemeli de sığmadı", flush=True); torch.cuda.empty_cache()
        if v is None: continue
        sn = round(time.time() - t, 1); M.save_video(M.tensor2video(v), f"{C}/{k}.ham.mp4", fps=fps, quality=10)
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", f"{C}/{k}.ham.mp4", "-vf", f"scale={1080 if EN < BOY else 1920}:{1920 if EN < BOY else 1080}:flags=lanczos", "-c:v", "libx264", "-crf", "12", "-pix_fmt", "yuv420p", f"{C}/{k}.mp4"]); print("FLASHVSR", k, f"{tw}x{th}", F, "kare", sn, "sn ·", round(torch.cuda.max_memory_allocated() / 2**30, 1), "GB", flush=True)
    except Exception as h: print("OLMADI", k, repr(h)[:400], flush=True)
print("DENEME_TAMAM", flush=True)
