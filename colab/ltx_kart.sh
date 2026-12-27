#!/bin/bash
# LTX-2.5'i kiralık kartta dener (anahtar gerekmez: açık kopya comfyicu/LTX-2.5; safetensors, boyutlar resmîyle aynı). FlashVSR denemesi bitince ekran kartını alır.
# bash colab/ltx_kart.sh KLIP…   sonuç: /content/ltx/<klip>_{704,1088}.mp4 + FlashVSR'dan geçmiş /content/fvsr/ltx_<klip>.mp4
D=/content/ltx25; M=$D/models; C=/content/ltx; mkdir -p $C; export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True HF_HUB_ENABLE_HF_TRANSFER=0; unset PYTHONPATH
until [ -d $D/packages ]; do rm -rf $D; timeout 60 git clone -q --depth 1 https://github.com/Lightricks/LTX-2.git $D; done; cd $D || exit 1
[ -x .venv/bin/python ] || { uv venv -q --python 3.12 .venv      # uv sync çalışmıyor: whl.natten.org kapalı (26 Ara)
  yd() { for d in 1 2 3 4 5; do timeout 150 "$@" && return 0; echo "takıldı, tekrar $d: $1 $2"; done; }      # 27 Aralık: kart ağı asılı kaldı, 9 dk boşa gitti
  yd uv pip install -q --python .venv/bin/python --torch-backend=auto torch torchvision torchaudio einops numpy colour-science 'transformers>=5.8.0,<5.15' safetensors accelerate 'scipy>=1.14' av tqdm pillow openimageio 'cloudpickle>=3.1'
  for p in core pipelines; do uv pip install -q --python .venv/bin/python --no-deps -e packages/ltx-$p; done; echo "KURULUM $(date +%T)"; }
T=diffusion_models/ltx-2.5-22b-distilled-transformer-bf16.safetensors; G=text_encoders/gemma4-12b-with-proj-ltx-2.5-bf16.safetensors; V=vae/ltx-2.5-video-vae-bf16.safetensors; A=vae/ltx-2.5-audio-vae-bf16.safetensors; U=latent_upscale_models/ltx-2.5-latent-spatial-upscaler-x2-bf16-1.0.safetensors; H=model_patches/ltx-2.5-duration-head-bf16.safetensors
for f in $T $G $V $A $U $H; do (mkdir -p $M/$(dirname $f); [ -s $M/$f.tamam ] || { if command -v aria2c > /dev/null; then rm -f $M/$f; aria2c -q -x16 -s16 -k8M --file-allocation=none -d $M -o $f "https://huggingface.co/comfyicu/LTX-2.5/resolve/main/$f"; else curl -sL --retry 5 -C - -o $M/$f "https://huggingface.co/comfyicu/LTX-2.5/resolve/main/$f"; fi && date > $M/$f.tamam; }; echo "INDI $f $(du -h $M/$f | cut -f1) $(date +%T)") & done; wait
echo "31eb3cad89b9e54e99dd3baf286f70825ac4f6c660a70d9184d895be76d7bff4  $M/$T" | sha256sum -c 2>&1 | tail -1
# ekran kartı sırası: /content/ekran.kilit (FlashVSR denemesi de aynı kilidi bekler)
istem() { python3 - "$1" <<'P'
import glob, json, sys
for f in glob.glob("/content/md2/ai_motor/kutuphane/duzenler/ankara_ana*.json"):
    for x in json.load(open(f)):
        if x["id"] == sys.argv[1]: print(x["k"].replace("devam: ", "") + ". " + x["h"] + " Real footage, live-action historical epic film. Sound: horses, wind, distant army, no music, no speech."); sys.exit()
P
}
uret() { # klip G H ek
  ffmpeg -nostdin -v error -y -i /content/dv/$1.mp4 -frames:v 1 -q:v 1 $C/$1.jpg
  flock /content/ekran.kilit true; t=$(date +%s)
  flock /content/ekran.kilit .venv/bin/python -m ltx_pipelines.distilled --transformer-path $M/$T --text-encoder-path $M/$G --video-vae-path $M/$V --audio-vae-path $M/$A --duration-head-path $M/$H --spatial-upsampler-path $M/$U \
    --image $C/$1.jpg 0 1.0 --prompt "$(istem ${1%_*})" --width $2 --height $3 --num-frames 121 --frame-rate 24 --seed 42 --quantization fp8-cast $4 --output-path $C/$1_$3.mp4 > $C/$1_$3.log 2>&1
  [ -s $C/$1_$3.mp4 ] && echo "LTX $1 $2x$3 $(( $(date +%s) - t )) sn (yükleme dahil) $4" || { echo "OLMADI $1 $3 $4"; tail -3 $C/$1_$3.log | cut -c1-300; return 1; }; }
O=""; for k in "$@"; do uret $k 1280 704 "$O" || { O="--offload cpu"; uret $k 1280 704 "$O"; }; done
for k in "$@"; do [ -s $C/${k}_704.mp4 ] && cp $C/${k}_704.mp4 /content/dv/ltx_$k.mp4; done
for k in "$@"; do uret $k 1920 1088 "$O" || uret $k 1920 1088 "--offload cpu"; done
/content/fvsr_env/bin/python /content/md2/colab/flashvsr_dene.py $(for k in "$@"; do echo ltx_$k; done) > /content/fvsr_ltx.log 2>&1; grep -E "FLASHVSR|OLMADI" /content/fvsr_ltx.log | cut -c1-250
echo "LTX_HEPSI_BITTI $(date +%T)"
