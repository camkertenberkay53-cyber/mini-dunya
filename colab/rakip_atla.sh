#!/bin/bash
# Çalışan zinciri bozmadan ön çekimin RAKIP aşamasını atlar: zincir (v3_gece) duraklatılır, on_kare RAKIP=0 ile yeniden
# çalıştırılır (bitmiş kareler Drive'da, atlanır), bitince ne olursa olsun zincir kaldığı yerden sürer.
# Kullanım: setsid nohup bash rakip_atla.sh > /content/rakip_atla.log 2>&1 < /dev/null &
Z=$(pgrep -of 'colab_is/v3_gece\.sh'); O=$(pgrep -of 'on_kare\.py ')
LOG=/content/drive/MyDrive/BILGI_TOPU/motor/cikti/v3.log
[ -n "$Z" ] && [ -n "$O" ] || { echo "zincir/on_kare yok: Z=$Z O=$O"; exit 1; }
mapfile -d '' -t KOMUT < /proc/$O/cmdline; mapfile -d '' -t ORT < /proc/$O/environ; YER=$(readlink /proc/$O/cwd)
echo "zincir=$Z on_kare=$O yer=$YER komut=${KOMUT[*]}"
trap 'kill -CONT $Z; echo "zincir sürüyor $(date)"' EXIT
trap 'exit 1' TERM INT HUP
kill -STOP $Z; kill -TERM $O
for _ in $(seq 60); do kill -0 $O 2>/dev/null && ! grep -q '^State:.Z' /proc/$O/status 2>/dev/null || break; sleep 1; done
if kill -0 $O 2>/dev/null && ! grep -q '^State:.Z' /proc/$O/status; then kill -KILL $O; sleep 3; fi
echo "RAKIP_ATLANDI $(date)" >> $LOG
cd "$YER" && env -i "${ORT[@]}" RAKIP=0 "${KOMUT[@]}" 2>&1 | grep --line-buffered -vE "Warning|warn|it/s\]" >> $LOG
echo "on_kare çıkış ${PIPESTATUS[0]}"
