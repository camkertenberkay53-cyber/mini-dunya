#!/bin/bash
# Flow'dan yeni inen kareleri bekler ve kliplerini sıranın başına koyar: bash colab/kare_bekle.sh "h1=Two_armies_facing_each_other" "h2=Steppe_cavalry" …   (yalnız başlatıldıktan sonra inen dosyaları alır)
cd /content/bt2; M=/content/drive/MyDrive; K=$M/BILGI_TOPU/motor/isler/ankara_1402/drone; R=$M/BILGI_TOPU/2_ANKARA_1402/4_GORSELLER/Flow_resimleri; REF=/content/kare_ref_$$; touch $REF
kalan=("$@"); while [ ${#kalan[@]} -gt 0 ]; do yeni=(); for e in "${kalan[@]}"; do i=${e%%=*}; y=${e#*=}; f=$(find $M $R -maxdepth 1 -type f -name "$y*" -newer $REF -size +100k 2>/dev/null | head -1)
    [ -z "$f" ] && { yeni+=("$e"); continue; }
    sleep 3; ffmpeg -nostdin -v error -y -i "$f" -vf "scale=1920:1088:force_original_aspect_ratio=increase:flags=lanczos,crop=1920:1088,eq=saturation=0.93:contrast=0.98" -q:v 1 $K/${i}_0.jpg || { yeni+=("$e"); continue; }
    grep -qx ${i}_0 /content/secim.txt || { (head -4 /content/secim.txt; echo ${i}_0; tail -n +5 /content/secim.txt) > /content/sk.txt && mv /content/sk.txt /content/secim.txt; cp /content/secim.txt $K/secim_yedek.txt; }; echo "GELDI $i $(date +%T)"; done; kalan=("${yeni[@]}"); sleep 10; done; echo "HEPSI GELDI"
