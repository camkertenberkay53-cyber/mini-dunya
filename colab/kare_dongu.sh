#!/bin/bash
# Film 2+: kareler → dönem denetimi (ret kapısı) → reddedilenler yeniden → insan onayı. Video üretiminden ÖNCE çalışır.
# Kullanım: IS=ad SAVAS=ankara C=/…/cikti/ad bash colab/kare_dongu.sh   (depo kökünden)
J=ai_motor/isler/$IS.json; PY=${LTX_PY:-python3}
for tur in 1 2 3; do
  $PY ai_motor/on_kare.py $J "$C"
  python3 ai_motor/manifesto.py kur $J "$C"
  python3 ai_motor/ret_kapisi.py $J "$C" "$SAVAS" 2 && break
done
python3 ai_motor/manifesto.py durum "$C"; echo "KARE_DONGU_TAMAM $(date)"
