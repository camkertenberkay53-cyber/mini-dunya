#!/bin/bash
# LTX-2.5 (22B damıtılmış) denemesi: aynı ilk kareden Wan ile yan yana. Klip sırası BİTİNCE çalıştır (ekran kartının tamamını ister).
# Şart: Hugging Face'te Lightricks/LTX-2.5 koşullarını kullanıcı kabul etmiş ve HF_TOKEN Colab Secrets'ta olmalı (/root/.cache/huggingface/token dosyasını hücre yazar).
# bash colab/ltx25_dene.sh kur | uret [kare ...]
D=/content/ltx25; A=/content/drive/MyDrive/BILGI_TOPU/motor; K=$A/isler/ankara_1402/drone; I=$A/cikti/prova/izle; C=/content/drive/MyDrive/BILGI_TOPU/3_DENEMELER/LTX25; export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
if [ "$1" = kur ]; then
  [ -s /root/.cache/huggingface/token ] || { echo "HF_TOKEN YOK"; exit 1; }
  [ "$(df -BG --output=avail /content | tail -1 | tr -dc 0-9)" -ge 85 ] || { echo "DISK DAR: $(df -h /content | tail -1)"; exit 1; }
  [ -d $D ] || git clone -q --depth 1 https://github.com/Lightricks/LTX-2.git $D; cd $D && uv sync -q 2>&1 | tail -3
  uv run hf download Lightricks/LTX-2.5 diffusion_models/ltx-2.5-22b-distilled-transformer-bf16.safetensors text_encoders/gemma4-12b-with-proj-ltx-2.5-bf16.safetensors vae/ltx-2.5-video-vae-bf16.safetensors vae/ltx-2.5-audio-vae-bf16.safetensors model_patches/ltx-2.5-duration-head-bf16.safetensors --local-dir models/ltx-2.5 | tail -1
  uv run hf download Lightricks/LTX-2.3 ltx-2.3-spatial-upscaler-x2-1.1.safetensors --local-dir models/ltx-2.3 | tail -1; du -sh models; exit; fi
shift; mkdir -p $C; cd $D || exit 1; M=models/ltx-2.5; [ $# -gt 0 ] || set -- F17 F01 g3
for k in "$@"; do
  p=$(python3 - "$k" <<'P'
import glob, json, sys
for f in glob.glob("/content/bt2/ai_motor/kutuphane/duzenler/ankara_ana*.json"):
    for x in json.load(open(f)):
        if x["id"] == sys.argv[1]: print(x["k"] + ". " + x["h"] + " Real footage, live-action historical epic film. Sound: horses, wind, distant army, no music, no speech."); sys.exit()
P
); t=$(date +%s)
  uv run python -m ltx_pipelines.distilled --transformer-path $M/diffusion_models/ltx-2.5-22b-distilled-transformer-bf16.safetensors --text-encoder-path $M/text_encoders/gemma4-12b-with-proj-ltx-2.5-bf16.safetensors --video-vae-path $M/vae/ltx-2.5-video-vae-bf16.safetensors --audio-vae-path $M/vae/ltx-2.5-audio-vae-bf16.safetensors \
    --duration-head-path $M/model_patches/ltx-2.5-duration-head-bf16.safetensors --spatial-upsampler-path models/ltx-2.3/ltx-2.3-spatial-upscaler-x2-1.1.safetensors --image $K/${k}_0.jpg 0 1.0 --prompt "$p" --num-frames 121 --seed 42 --quantization fp8-cast --offload cpu --output-path $C/${k}_LTX.mp4 2>&1 | tail -4
  [ -s $C/${k}_LTX.mp4 ] || { echo "OLMADI $k"; continue; }; echo "LTX $k $(( $(date +%s) - t )) sn"
  ffmpeg -nostdin -v error -y -i $I/drone_${k}_0.mp4 -i $C/${k}_LTX.mp4 -filter_complex "[0:v]scale=960:540,setsar=1,fps=24,drawtext=text='WAN 2.2':fontsize=30:fontcolor=white:box=1:boxcolor=black@0.5:x=16:y=16[a];[1:v]scale=960:540,setsar=1,fps=24,drawtext=text='LTX 2.5':fontsize=30:fontcolor=white:box=1:boxcolor=black@0.5:x=16:y=16[b];[a][b]hstack=shortest=1[v]" -map "[v]" -map 1:a? -c:v libx264 -crf 17 -c:a aac $C/${k}_YAN_YANA.mp4
done
