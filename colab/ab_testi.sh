#!/bin/bash
# A/B KALİTE TESTİ (Otlukbeli bittikten sonra, aynı GPU'da): aynı başlangıç kareleri ve istemlerle 3 ayar karşılaştırılır
#   A = şu anki motor (eski 4 adımlı FP8)        B = 720p'ye özel yeni damıtma (260412)
#   C = B + hareket düzeltme LoRA'sı (ağır çekim etkisine karşı)
# Çıktı: Drive BILGI_TOPU/motor/cikti/ab_testi/karsilastirma.mp4 (yan yana, etiketli) + her klip ayrı + hakem puanları
# Kullanım: cd /content; IS=otlukbeli_savasi setsid nohup bash /tmp/ab.sh > /dev/null 2>&1 < /dev/null &
K=/content/drive/MyDrive/BILGI_TOPU/motor
IS=${IS:-otlukbeli_savasi}; KAYNAK=$K/cikti/$IS; C=$K/cikti/ab_testi; mkdir -p $C
exec >> $K/cikti/ab_testi.log 2>&1
echo "AB_BASLA $(date)"
cd /content && rm -rf /content/md_ab && git clone -q --depth 1 -b kaggle-gpu-test https://github.com/camkertenberkay53-cyber/mini-dunya /content/md_ab
cd /content/md_ab && git log --oneline -1
export USE_FLAX=0 USE_JAX=0 USE_TF=0 PYTHONUNBUFFERED=1
pip -q install 'huggingface-hub<1.0' google-genai 2>&1 | tail -1
WAN14_SURUM=720p_260412 HAREKET_LORA=1 python ai_motor/wan14_kur.py /content 2>&1 | tail -8
PY=/content/lx_env/bin/python
python - <<'PY' > /tmp/ab_secim.txt
import json, os
K = "/content/drive/MyDrive/BILGI_TOPU/motor"; IS = os.environ.get("IS", "otlukbeli_savasi")
j = json.load(open(f"{K}/isler/{IS}/is.json")); n = 0
for i, c in enumerate(j["cekimler"]):          # hareketli çatışma/orta planlardan ilk 3'ü (başlangıç karesi hazır olanlar)
    kare = f"{K}/cikti/{IS}/{i:02d}_kare.jpg"
    if not c.get("sadece_kare") and os.path.exists(kare) and c.get("plan") in ("orta", "genis", "yakin"):
        print(kare + "\t" + c["istem"].replace("\t", " ") + "\t" + str(c.get("tohum", 42))); n += 1
        if n == 3: break
PY
NEG="modern clothing, text, watermark, cartoon, video game render, plastic look, blurry, deformed hands, extra limbs, morphing, low quality, static image"
s=0
while IFS=$'\t' read -r KARE ISTEM TOHUM; do
  s=$((s+1))
  for AYAR in ${AYARLAR:-A B C D}; do
    case $AYAR in A) E="NAG=0";; B) E="NAG=0 WAN14_SURUM=720p_260412";; C) E="NAG=0 WAN14_SURUM=720p_260412 HAREKET_LORA=1";;
                  D) E="NAG=1 WAN14_SURUM=720p_260412 HAREKET_LORA=1";; E) E="NAG=1 WAN14_SURUM=720p_260412";; esac
    OUT=$C/s${s}_${AYAR}.mp4
    [ -f "$OUT" ] && continue
    T0=$(date +%s)
    env $E TOHUM=$TOHUM SVI=0 $PY ai_motor/wan14_uret.py "$KARE" "$OUT" "$ISTEM" "$NEG" 5 1280 704 < /dev/null 2>&1 | grep -E "ayar|LoRA|Hata|Error|rror" | tail -3
    echo "s$s $AYAR: $(( $(date +%s) - T0 )) sn  $(python ai_motor/hakem.py "$OUT" "$ISTEM" 2>/dev/null < /dev/null | tail -1)"
  done
done < /tmp/ab_secim.txt
# yan yana karşılaştırma: her sahne için A | B | C (etiketli), sahneler art arda
L=""; for x in $(seq 1 $s); do
  G=""; N=0; F=""
  for AYAR in A B C D; do [ -f $C/s${x}_$AYAR.mp4 ] || continue
    case $AYAR in A) T="A eski";; B) T="B yeni 720p";; C) T="C yeni + hareket";; D) T="D yeni + hareket + NAG";; E) T="E yeni + NAG";; esac
    G="$G -i $C/s${x}_$AYAR.mp4"; F="$F[$N]scale=640:-2,drawtext=text='$T':x=20:y=20:fontsize=26:fontcolor=white:box=1:boxcolor=black@0.5[v$N];"; N=$((N+1)); done
  Y=""; for i in $(seq 0 $((N-1))); do Y="$Y[v$i]"; done
  ffmpeg -v error -y $G -filter_complex "${F}${Y}hstack=$N" \
   -an -c:v libx264 -crf 18 /tmp/ab_$x.mp4 && L="${L}file '/tmp/ab_$x.mp4'\n"
done
printf "$L" > /tmp/ab_liste.txt; ffmpeg -v error -y -f concat -safe 0 -i /tmp/ab_liste.txt -c copy $C/karsilastirma.mp4
echo "AB_BITTI $(date)"; ls -la $C
