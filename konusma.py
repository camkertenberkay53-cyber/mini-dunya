"""ORTAK MOTOR · Dudak eşlemeli diyalog + 60 saniyeye kadar kesintisiz sahne (LTX-2.5 ses→video, damıtılmış model, model bellekte kalır).
/content/ltx25/.venv/bin/python konusma.py PLAN.json KARELER SESLER CIKTI
Plan: {"cekim":[{"id","kaynak":"kare adı","ses":"dosya.wav","istem":"sahne", "an":[[bas_sn, bitis_sn, "o anda olan"]], "ara":[["kare",sn,guc]], "pencere":241, "tasima":49, "tohum":42, "esleme":1.0, "en":1920,"boy":1088}]}
Ses modele DONMUŞ girer: dudak sese uyar, çıkışta sesin aslı kalır. Uzun sahne tek son kareyle değil, son 2 saniyenin hareketiyle (tasima) sürer; her pencereye o anda ne olduğu ayrı istemle söylenir."""
import json, os, sys, time, traceback, wave
from dataclasses import replace
os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")
import torch
import ltx_pipelines.a2vid_two_stage as A
from ltx_core.components.guiders import MultiModalGuiderParams
from ltx_core.types import VideoPixelShape
from ltx_pipelines.chunks import ChunkConfig
from ltx_pipelines.chunks.layout import uniform_chunk_layouts
from ltx_pipelines.utils.constants import DISTILLED_SIGMAS
from ltx_pipelines.utils.media_io import encode_media_segments
from ltx_pipelines.utils.model_paths import ModelPaths
from ltx_pipelines.utils.types import ImageConditioningInput
M = os.environ.get("LTX_MODEL", "/content/ltx25/models"); FPS = 24
TEMEL = "One continuous take, no cuts. Faces, clothes and background stay exactly the same from start to end. Hands rest still. Only the person who is speaking moves the lips; the listener's mouth stays closed. Natural small head movements, blinking, breathing, eye contact. Real speed, live action film, natural skin."
OLUMSUZ = "cut, scene change, morphing face, extra fingers, trembling hands, fast hands, both people talking at once, exaggerated mouth, cartoon, plastic skin, text, subtitles"
yol = lambda a: f"{M}/{a}.safetensors"


def kur():
    from ltx_core.loader.registry import ModelRegistry
    q = None
    if torch.cuda.get_device_properties(0).total_memory < 60e9:      # 48 GB ve altı kartta fp8
        from ltx_core.quantization.fp8_cast import build_policy; q = build_policy(yol("diffusion_models/ltx-2.5-22b-distilled-transformer-bf16"))
    p = A.A2VidPipelineTwoStage(ModelPaths.from_split(transformer_path=yol("diffusion_models/ltx-2.5-22b-distilled-transformer-bf16"), text_encoder_path=yol("text_encoders/gemma4-12b-with-proj-ltx-2.5-bf16"),
        video_vae_path=yol("vae/ltx-2.5-video-vae-bf16"), audio_vae_path=yol("vae/ltx-2.5-audio-vae-bf16"), duration_head_path=yol("model_patches/ltx-2.5-duration-head-bf16")),
        distilled_lora=[], spatial_upsampler_path=yol("latent_upscale_models/ltx-2.5-latent-spatial-upscaler-x2-bf16-1.0"), loras=[], quantization=q, registry=ModelRegistry())
    p.stage_2 = p.stage_1      # damıtılmış modelde iki aşama aynı ağırlık
    return p


def pencere_istemleri(x, kare):
    """Her pencere için: sahne + o pencereye düşen anlar (zaman sırasıyla) + sabit kurallar."""
    pen = x.get("pencere", 241); uzun = kare > pen
    c = ChunkConfig(chunk_pixel_frames=pen if uzun else kare, next_video_carry_frames=x.get("tasima", 49) if uzun else 0); o = []
    for l in uniform_chunk_layouts(target_pixel_shape=VideoPixelShape(batch=1, frames=kare, height=64, width=64, fps=FPS), config=c):
        a, b = l.start_pixel_frame / FPS, (l.start_pixel_frame + l.pixel_frames) / FPS
        o.append(" ".join([x["istem"], " Then ".join(t for s, e, t in x.get("an", []) if e > a + .3 and s < b - .3), TEMEL]))
    return c, o


def cek(p, x, KR, SS, C):
    ses = f"{SS}/{x['ses']}"; w = wave.open(ses); kare = int(w.getnframes() / w.getframerate() * FPS) // 8 * 8 + 1
    cfg, istem = pencere_istemleri(x, kare); kod = {}; asil, ilk = p.prompt_encoder, A.generate_uniform_chunks

    def kodla(_, **k):
        r = asil([*istem, OLUMSUZ], **k); kod["v"] = [a.video_encoding for a in r[:-1]]; kod["a"] = [a.audio_encoding for a in r[:-1]]; return r[0], r[-1]

    def parcala(**k):
        for i, c in enumerate(ilk(**k)): yield replace(c, video_context=kod["v"][i], audio_context=kod["a"][i])
    p.prompt_encoder, A.generate_uniform_chunks = kodla, parcala
    try:
        img = [ImageConditioningInput.at(f"{KR}/{x.get('kaynak', x['id'])}.jpg", 0, 1.0)] + [ImageConditioningInput.guide(f"{KR}/{a}.jpg", int(t * FPS), g) for a, t, g in x.get("ara", [])]
        g = MultiModalGuiderParams(cfg_scale=1.0, stg_scale=0.0, rescale_scale=0.0, modality_scale=x.get("esleme", 1.0), skip_step=0, stg_blocks=[])
        s, _, _ = p.stream_chunks(prompt=istem[0], negative_prompt=OLUMSUZ, seed=x.get("tohum", 42), height=x.get("boy", 1088), width=x.get("en", 1920), num_frames=kare, frame_rate=float(FPS), num_inference_steps=8,
            video_guider_params=g, images=img, audio_path=ses, audio_max_duration=kare / FPS, stage_1_sigmas=DISTILLED_SIGMAS, chunk_config=cfg)
        encode_media_segments(s, fps=float(FPS), output_path=f"{C}/.{x['id']}.mp4", video_chunks_number=None, crf=14); os.replace(f"{C}/.{x['id']}.mp4", f"{C}/{x['id']}_1.mp4"); return kare / FPS, len(istem)
    finally: p.prompt_encoder, A.generate_uniform_chunks = asil, ilk


if __name__ == "__main__":
    P, KR, SS, C = json.load(open(sys.argv[1])), *sys.argv[2:5]; os.makedirs(C, exist_ok=True); p = None; hata = 0
    for x in P["cekim"]:
        if os.path.exists(f"{C}/{x['id']}_1.mp4"): continue
        t = time.time()
        try:
            with torch.inference_mode():
                p = p or kur(); sn, n = cek(p, x, KR, SS, C)
            print("TAMAM", x["id"], f"{sn:.1f} sn sahne, {n} pencere,", round(time.time() - t), "sn sürdü, bellek", round(torch.cuda.max_memory_allocated() / 1e9), "GB", flush=True)
        except Exception: hata += 1; print("OLMADI", x["id"], traceback.format_exc()[-900:], flush=True); torch.cuda.empty_cache()
        if hata > 1: sys.exit(1)
    print("PARTI_BITTI", flush=True)
