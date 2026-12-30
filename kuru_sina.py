"""Kart açmadan önce: konusma.py'nin LTX koduyla uyumu işlemcide sınanır (ağırlık indirilmez). Sahte modelle bütün akış yürür."""
import json, os, sys, wave
import torch, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import konusma as K
from types import SimpleNamespace as N
from PIL import Image
D = "/tmp/kuru"; os.makedirs(D, exist_ok=True); Image.new("RGB", (1920, 1088), (90, 60, 30)).save(D + "/k.jpg")
w = wave.open(D + "/s.wav", "wb"); w.setnchannels(2); w.setsampwidth(2); w.setframerate(48000); w.writeframes((np.random.randn(int(27.3 * 48000) * 2) * 300).astype(np.int16).tobytes()); w.close()
gor = {"istem": [], "pencere": []}


class Kodla:      # metin kodlayıcı yerine
    def __call__(self, l, **k): gor["istem"] = l; gor["secenek"] = sorted(k); return [N(video_encoding=torch.full((1, 4, 8), float(i)), audio_encoding=torch.full((1, 4, 8), float(i))) for i in range(len(l))]


class Asama:      # ekran kartındaki model yerine: pencerenin hangi istemle ve hangi sesle geldiğine bakar
    from ltx_core.types import VIDEO_SCALE_FACTORS as video_scale_factors
    def __call__(self, denoiser, sigmas, noiser, modalities, loop, max_batch_size):
        v, a = modalities.video, modalities.audio; gor["pencere"].append((tuple(v.latent.shape), tuple(a.latent.shape), float(v.context[0, 0, 0]), len(v.conditionings), a.frozen, len(sigmas)))
        return N(latent=v.latent, generated_keyframes=None), N(latent=a.latent)


p = K.A.A2VidPipelineTwoStage.__new__(K.A.A2VidPipelineTwoStage); p.device = torch.device("cpu"); p.dtype = torch.bfloat16; p._scheduler = None
p.prompt_encoder = Kodla(); p.stage_1 = p.stage_2 = Asama()
p.image_conditioner = type("I", (), {"load_conditionings": lambda s, i, c: K.A.__dict__["ImageConditioner"].load_conditionings(s, i, c) if False else i, "__call__": lambda s, f: []})()
p.audio_conditioner = lambda f: torch.zeros(1, 8, int(27.3 * 25) + 1, 16)
p.upsampler = lambda x, *a, **k: x.repeat_interleave(2, -1).repeat_interleave(2, -2)
p.video_decoder = N(checkpoint_path="", diffvae_optimization=None)
K.A.ensure_tiling_config = lambda *a, **k: None; K.A.images_for_chunk = lambda *a, **k: []; K.A.assert_image_frames_in_clip = lambda *a, **k: None
K.A.decode_chunks = lambda c, *a, **k: [(gor.setdefault("son", []).append(x.layout.pixel_frames)) for x in c]; K.A.replace_chunks_audio = lambda c, *a: c; K.encode_media_segments = lambda s, output_path, **k: open(output_path, "w").write("x")
x = {"id": "dene", "kaynak": "k", "ses": "s.wav", "istem": "SAHNE.", "an": [[0, 1, "SESSIZ"], [1, 4, "ADAM1"], [4.6, 5.7, "KADIN1"], [12, 14, "KADIN2"], [24, 26, "ADAM2"]], "ara": [["k", 14, .35]], "pencere": 241, "tasima": 49}
print("SONUC", K.cek(p, x, D, D, D)); [print("ISTEM", i, t[:90]) for i, t in enumerate(gor["istem"])]; [print("PENCERE", q) for q in gor["pencere"]]; print("KARE", gor.get("son")); print("KURU SINAMA TAMAM")
