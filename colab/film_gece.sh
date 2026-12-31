#!/bin/bash
# Colab'da arka planda: motorun ürettiği klipleri sesli, kurgulanmış filme çevirir
# (Real-ESRGAN 1080p + ara kare + renk, Edge/Gemini anlatım, ACE-Step 1.5 müzik, bilgi ekranları, -14 LUFS).
# Kullanım: cd /content; IS=malazgirt_v4 PLAN=malazgirt_acilis setsid nohup bash /tmp/film.sh > /dev/null 2>&1 < /dev/null &
K=/content/drive/MyDrive/ai_video_motoru
IS=${IS:-malazgirt_v4}; PLAN=${PLAN:-malazgirt_acilis}
C=$K/cikti/$IS
exec >> $K/cikti/film.log 2>&1
echo "FILM_BASLA $(date) $IS $PLAN"
cd /content && rm -rf /content/md_film && git clone -q --depth 1 -b kaggle-gpu-test https://github.com/camkertenberkay53-cyber/mini-dunya /content/md_film
cd /content/md_film && git log --oneline -1
if [ -n "$ISLER_KAYNAK" ]; then cp $ISLER_KAYNAK/is.json ai_motor/isler/$PLAN.json; mkdir -p ai_motor/isler/film; cp $ISLER_KAYNAK/film.json ai_motor/isler/film/$PLAN.json; cp $ISLER_KAYNAK/bilgi/*.json ai_motor/isler/bilgi/ 2>/dev/null; fi
export PYTHONUNBUFFERED=1
# Colab çekirdeğinden miras kalan inline matplotlib arka ucu ACE-Step venv'inde çöküyor
export MPLBACKEND=Agg
pip -q install spandrel edge-tts pycairo soundfile pyyaml google-genai 2>&1 | tail -1
apt-get -qq install -y libcairo2-dev > /dev/null 2>&1
python - <<'PY'
import sys; sys.path.insert(0, "ai_motor"); import bilgi_ekrani; bilgi_ekrani.yazitiplerini_kur()
PY
# Elle başlatılmış toplu efekt sesi sürüyorsa bitmesini bekle (aynı karta sığmazlar)
while pgrep -f "[f]oley_toplu.py" > /dev/null; do sleep 5; done
if [ "$PLAN" = "otlukbeli_savasi" ] && [ -f $C/fragman_muzik.wav ] && [ ! -f $K/cikti/prova/izle/fragman1_v3.mp4 ]; then   # tanıtım 1 (müziği hazır) filmden önce, birkaç dakika
  timeout 1200 python ai_motor/fragman.py colab/fragman1.json $C $K/cikti/prova/izle/fragman1_v3.mp4 $C/fragman_muzik.wav || echo "tanıtım çıkmadı"
fi
# Zaman güvencesi: makine 19 saatten uzun açıksa (24 sa oturum sınırı) efekt sesi ve ağır büyütme kapanır → film kesin çıkar
ACIK_SA=$(awk '{print int($1/3600)}' /proc/uptime)
if [ "$ACIK_SA" -ge "${HIZLI_ESIK_SA:-19}" ]; then export FOLEY=0 IYILESTIR=0; echo "ZAMAN_GUVENCESI: ${ACIK_SA} sa açık → hızlı kurgu"; fi
# Ara dosyalar (4-8 GB) Drive'ı doldurmasın: kurgu yerel diskte, Drive'a yalnız biten film
L=/content/film_$IS; mkdir -p $L; export SES_ONBELLEK=$C/_ses
if [ ! -d $L/_kurgu_$PLAN ] && [ -d $C/_kurgu_$PLAN ]; then cp -r $C/_kurgu_$PLAN $L/ && echo "YEREL_KOPYA $(du -sh $L | cut -f1)"; fi
# Devam işareti: içinde korunacak (elle düzeltilmiş) bölüm numaraları
if [ -f $L/_kurgu_$PLAN/DEVAM ]; then export DEVAM=1 KORU=$(cat $L/_kurgu_$PLAN/DEVAM); echo "DEVAM koru=$KORU"; fi
[ -f $C/57_s061.mp4 ] && export RENK_HEDEF_KLIP=${RENK_HEDEF_KLIP:-$C/57_s061.mp4} RENK_GUC=${RENK_GUC:-0.35}
python ai_motor/film_kurgu.py ai_motor/isler/film/$PLAN.json $C $L/${PLAN}.mp4
# Uzun filmden dikey Shorts (günde 1 Shorts: haftada 2 filmden ~7)
SHORTS_BASLIK=${SHORTS_BASLIK:-$(python -c "import json;print(json.load(open('ai_motor/isler/film/$PLAN.json')).get('shorts_baslik',''))")}
if [ "${DIKEY:-0}" = "1" ]; then
  TAM=1 python ai_motor/shorts_kes.py $L/${PLAN}.mp4 $L/_kurgu_${PLAN} $C/shorts 1 "${SHORTS_BASLIK:-}"   # dikey film = tek Shorts (altyazılı)
else
  python ai_motor/shorts_kes.py $L/${PLAN}.mp4 $L/_kurgu_${PLAN} $C/shorts 4 "${SHORTS_BASLIK:-}"
fi
# Kapak görseli + başlık önerileri, ardından yapay zekâ eleştirmen (filmi izler, bozuk çekimleri işaretler)
[ "${DIKEY:-0}" = "1" ] || python ai_motor/kapak.py ai_motor/isler/film/$PLAN.json $C $C/kapak
# Eski raporun yanlışlıkla tekrar kullanılmasını önle.
rm -f "$L/_kurgu_$PLAN/yeniden.json"
python ai_motor/elestirmen.py $L/${PLAN}.mp4 $L/_kurgu_${PLAN} || echo "eleştirmen çalışmadı"

# Eleştirmenin işaretlediği klipleri motorun yerleşik YENIDEN_LISTE desteğiyle
# yalnızca bir tur yeniden üret. Drive kaynaklarına dokunmamak için önce yerel
# çalışma kopyası oluşturulur; tamir ve yeniden kurgu yalnızca bu kopyada yapılır.
TAMIR_C="$L/_tamir_klipleri"
TAMIR_LISTE="$L/_kurgu_$PLAN/yeniden.json"
if python - "$TAMIR_LISTE" <<'PY'
import json, sys
try:
    x = json.load(open(sys.argv[1], encoding="utf-8"))
    raise SystemExit(0 if isinstance(x, list) and len(x) > 0 else 1)
except (OSError, ValueError):
    raise SystemExit(1)
PY
then
  echo "OTOMATIK_TAMIR: eleştirmen $(python -c 'import json,sys; print(len(json.load(open(sys.argv[1]))))' "$TAMIR_LISTE") klip işaretledi"
  mkdir -p "$TAMIR_C"
  cp -a "$C/." "$TAMIR_C/"
  export LTX_PY=${LTX_PY:-/content/ltx_env/bin/python}
  export WAN14_PY=${WAN14_PY:-/content/lx_env/bin/python}
  if YENIDEN_LISTE="$TAMIR_LISTE" python ai_motor/motor.py ai_motor/isler/$PLAN.json /content/Wan2.2 /content/Wan2.2-TI2V-5B "$TAMIR_C"; then
    echo "OTOMATIK_TAMIR: yerel klip kopyası yenilendi, film yeniden kurgulanıyor"
    if python ai_motor/film_kurgu.py ai_motor/isler/film/$PLAN.json "$TAMIR_C" $L/${PLAN}.mp4; then
      if [ "${DIKEY:-0}" = "1" ]; then
        TAM=1 python ai_motor/shorts_kes.py $L/${PLAN}.mp4 $L/_kurgu_${PLAN} $L/shorts_tamir 1 "${SHORTS_BASLIK:-}"
      else
        python ai_motor/shorts_kes.py $L/${PLAN}.mp4 $L/_kurgu_${PLAN} $L/shorts_tamir 4 "${SHORTS_BASLIK:-}"
      fi
      rm -f "$TAMIR_LISTE"
      python ai_motor/elestirmen.py $L/${PLAN}.mp4 $L/_kurgu_${PLAN} || echo "ikinci eleştiri çalışmadı"
    else
      echo "OTOMATIK_TAMIR_UYARI: yeniden kurgu başarısız; önceki film dosyası korunmalı"
    fi
  else
    echo "OTOMATIK_TAMIR_UYARI: klip yeniden üretimi başarısız; mevcut film korunuyor"
  fi
else
  echo "OTOMATIK_TAMIR: yeniden üretilecek klip yok"
fi
cp $L/${PLAN}*.srt $L/*bolumler* $C/ 2>/dev/null
ffmpeg -nostdin -v error -y -i $L/${PLAN}.mp4 -vf scale=1280:-2 -c:v h264_nvenc -preset p4 -b:v 3500k -c:a aac -b:a 192k -movflags +faststart $L/onizleme.mp4 && cp $L/onizleme.mp4 $K/cikti/prova/izle/${PLAN}_onizleme_$(date +%H%M).mp4
echo "FILM_BITTI $(date)"; ls -la $L/${PLAN}*
