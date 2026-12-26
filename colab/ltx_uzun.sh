#!/bin/bash
# LTX uzun tek çekim: 10 sn 1080p ve 20 sn 720p. bash colab/ltx_uzun.sh KLIP
cd /content/ltx25; M=models; C=/content/ltx; k=$1; export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
P=$(python3 - "${k%_*}" <<'Q'
import glob, json, sys
for f in glob.glob("/content/md2/ai_motor/kutuphane/duzenler/ankara_ana*.json"):
    for x in json.load(open(f)):
        if x["id"] == sys.argv[1]: print(x["k"].replace("devam: ", "") + ". " + x["h"] + " Real footage, live-action historical epic film. Sound: horses, wind, distant army, no music, no speech."); sys.exit()
Q
)
for a in "1920 1088 241" "1280 704 481"; do set -- $a; t=$(date +%s); o=$C/uzun_${k}_$2_$3.mp4
  flock /content/ekran.kilit .venv/bin/python -m ltx_pipelines.distilled --transformer-path $M/diffusion_models/ltx-2.5-22b-distilled-transformer-bf16.safetensors --text-encoder-path $M/text_encoders/gemma4-12b-with-proj-ltx-2.5-bf16.safetensors --video-vae-path $M/vae/ltx-2.5-video-vae-bf16.safetensors --audio-vae-path $M/vae/ltx-2.5-audio-vae-bf16.safetensors --duration-head-path $M/model_patches/ltx-2.5-duration-head-bf16.safetensors --spatial-upsampler-path $M/latent_upscale_models/ltx-2.5-latent-spatial-upscaler-x2-bf16-1.0.safetensors \
    --image $C/$k.jpg 0 1.0 --prompt "$P" --width $1 --height $2 --num-frames $3 --frame-rate 24 --seed 42 --quantization fp8-cast --output-path $o > $o.log 2>&1
  [ -s $o ] && echo "UZUN $k $1x$2 $3 kare $(( $(date +%s) - t )) sn" || { echo "OLMADI $a"; tail -3 $o.log | cut -c1-300; }; done; echo UZUN_BITTI
