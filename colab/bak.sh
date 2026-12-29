#!/bin/bash
# Durum + kare sayfasını yatay hale getirme. bak.sh [SAYFA]
I=/content/drive/MyDrive/BILGI_TOPU/motor/cikti/prova/izle; K=/content/drive/MyDrive/BILGI_TOPU/motor/isler/ankara_1402/drone; clear
[ -n "$1" ] && python3 - "$I/$1.jpg" "$I/$1_Y.jpg" <<'P'
import sys; from PIL import Image
a=Image.open(sys.argv[1]); w,h=a.size; n=h//360; k=max(1,(n+1)//2) if n>4 else n; b=Image.new("RGB",(w*(2 if n>4 else 1),360*k)); b.paste(a.crop((0,0,w,360*k)),(0,0)); n>4 and b.paste(a.crop((0,360*k,w,h)),(w,0)); b.save(sys.argv[2],quality=92)
P
ls /content/DUR 2>/dev/null; echo "SIRA: $(tr '\n' ' ' < /content/secim.txt)"; ls -t $I/drone_*.mp4 | head -6 | xargs -n1 basename | tr '\n' ' '; echo; ls $K | grep '^[qfc]' | tr '\n' ' '; echo; grep -v '\^' /content/drone.log | tail -3 | cut -c1-150; pgrep -af 'ana_kare|wan14_u|seedvr_u|rife|sira4' | cut -c1-110; date
