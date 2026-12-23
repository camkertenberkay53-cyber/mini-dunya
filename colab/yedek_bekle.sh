#!/bin/bash
# Yedek kurguyu (film_gece_asil.sh) yeniden çekimler sürerken başlatmaz: betiğin başına bekleme ekler.
A=/content/md/colab/film_gece_asil.sh; [ -f $A.ilk ] || cp $A $A.ilk
{ echo '#!/bin/bash'; echo 'while [ ! -f /content/SIRALI_BITTI ] && pgrep -f yeniden_sirali.sh >/dev/null; do sleep 30; done'; cat $A.ilk; } > $A.yeni && mv $A.yeni $A; head -3 $A
