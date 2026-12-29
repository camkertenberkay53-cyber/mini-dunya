#!/bin/bash
# TEK KOMUTLA FİLM: yönetmen (konu seçer/araştırır/yazar) → çekimler → sesli film → Shorts → kapak → eleştirmen.
# Kullanım (Colab, anahtar dosyası /root/.gemini_anahtar hazırken):
#   cd /content; KONU="Otlukbeli Savaşı" COZUNURLUK=832*480 OMNI=0 setsid nohup bash /tmp/otonom.sh > /dev/null 2>&1 < /dev/null &
# KONU boşsa konu havuzundan seçilir. COZUNURLUK=832*480 → hızlı üretim + Real-ESRGAN ile 1080p.
K=/content/drive/MyDrive/BILGI_TOPU/motor
exec >> $K/cikti/otonom.log 2>&1
# Kalite önceliği (kullanıcı kararı 21 Ara): 480p istenmişse bile tam 720p üret; hızlı mod yalnız HIZLI=1 ile.
[ "${HIZLI:-0}" != "1" ] && export COZUNURLUK="1280*704"
# Shorts modu (KISA=1): ~45 sn dikey 9:16 film → yönetmen kısa senaryo, motor 704x1280, kurgu 1080x1920, tek altyazılı Shorts
if [ "${KISA:-0}" = "1" ]; then export KISA=1 DIKEY=1 COZUNURLUK="704*1280"; fi
echo "OTONOM_BASLA $(date) konu=${KONU:-otomatik} cozunurluk=$COZUNURLUK"
cd /content && rm -rf /content/md && git clone -q --depth 1 -b kaggle-gpu-test https://github.com/camkertenberkay53-cyber/mini-dunya /content/md
cd /content/md && git log --oneline -1
pip -q install pyyaml google-genai 2>&1 | tail -1
python ai_motor/yonetmen.py "${KONU:-}" || { echo "YONETMEN_HATA"; exit 1; }
AD=$(ls -t ai_motor/isler/film/*.json | head -1 | xargs -n1 basename | sed 's/\.json$//')
# Belgesel katmanları (diyalog sahneleri, arşiv minyatürleri, kronik alıntıları, bölüm kartları, 3B gerçek arazi,
# vuruş anları) — Shorts'ta yok. Ses/arşiv dosyaları filmin Drive klasörüne yazılır. Hata filmi durdurmaz.
if [ "${KISA:-0}" != "1" ] && [ "${ZENGIN:-1}" = "1" ]; then
  mkdir -p $K/cikti/$AD
  python ai_motor/zenginlestir.py ai_motor/isler/$AD.json ai_motor/isler/film/$AD.json ai_motor/isler/arastirma/$AD.md $K/cikti/$AD \
    || echo "ZENGIN_HATA (film zenginleştirmesiz devam eder)"
fi
D=$K/isler/$AD; mkdir -p $D/bilgi && cp ai_motor/isler/$AD.json $D/is.json && cp ai_motor/isler/film/$AD.json $D/film.json \
  && cp ai_motor/isler/bilgi/${AD}_*.json $D/bilgi/ 2>/dev/null; cp ai_motor/isler/arastirma/$AD.md ai_motor/isler/arastirma/${AD}_kaynaklar.txt $D/ 2>/dev/null
echo "FILM_ADI $AD"
# v3_gece.sh aynı depoyu yeniden klonlar; yönetmenin ürettiği dosyalar Drive'dan geri kopyalansın diye ISLER_KAYNAK verilir
IS=$AD FILM=$AD ISLER_KAYNAK=$K/isler/$AD bash /content/md/colab/v3_gece.sh
echo "OTONOM_BITTI $(date)"
