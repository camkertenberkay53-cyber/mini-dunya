#!/bin/bash
# Kullanıcı düzeltmeleri (29 Aralık): temiz makineden v2 filmini, Shorts'ları ve İngilizce sesi tek seferde üretir. bash colab/hannibal_v2.sh
cd "$(dirname "$0")/.."; D=/content/drive/MyDrive/BILGI_TOPU/7_HANNIBAL; S=/content/drive/MyDrive/BILGI_TOPU/motor/isler/hannibal_cannae; mkdir -p /content/hdv /content/hs /content/muzik $D/v2
python3 -c "import cairo" 2>/dev/null || { apt-get -qq install -y libcairo2-dev pkg-config imagemagick >/dev/null 2>&1; pip -q install pycairo; }
cp -r $D/klipler/*.mp4 /content/hdv/; ls /content/hdv | wc -l
tar xf $D/muzik.tar -C /content/muzik; for n in 1 2 3 4 5; do ffmpeg -nostdin -v error -y -i /content/muzik/m$n.flac /content/muzik/m$n.wav; done; echo "HAZIRLIK $(date +%T)"
cp -n $S/ANLATIM.mp3 $S/ANLATIM_v1.mp3; cp -n $S/anlatim_sure.json $S/anlatim_sure_v1.json; HIZ=oto HEDEF=${HEDEF:-13.2} ARA=0.6 python3 colab/ses_film.py hannibal hannibal_cannae 2>&1 | tee $D/v2/ses.txt; cp $S/ANLATIM.mp3 $D/v2/
rm -rf /content/his; FILM=hannibal KLIP_DIR=/content/hdv python3 ai_motor/kurgu2.py say | tee $D/v2/plan.txt
cd /content/hdv; set -- lejyon_akar adimlar kalkan_yakin lejyon_toplanir lejyon_derin kocbasi afrikali_bekler lejyon_yurur hat_carpisma geri_cekilis roma_yuklenir cuval_kus afrikali_doner yan_hucum ova_dortnal arka_hucum cember_kapandi sikisan_lejyon hat_guler yem_yakin kavis_kus teke_atli roma_atli_kacar zama zama_atli trebia_nehir yeni_lejyon atli_nehir hasdrubal_atli roma_halk; n=1
while [ $# -gt 0 ]; do python3 /content/bt3/colab/sayfa.py $D/v2/hareket$n.jpg 5 $(printf '%s_1.mp4 ' "${@:1:6}"); n=$((n+1)); [ $# -gt 6 ] && shift 6 || shift $#; done; cd /content/bt3; echo "KONTROL_SAYFALARI $(date +%T)"
until git pull -q && [ -e colab/TASARIM_HAZIR ]; do sleep 15; done      # tasarım son hâlini bekler
[ "$1" = dur ] && exit; bash colab/film_hannibal.sh v2 2>&1 | tee /content/film.log
