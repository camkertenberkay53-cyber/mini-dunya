#!/bin/bash
# Harp Sineması adreslerine giden satır kalmış mı? Kalmışsa hata verir.   bash bilgi_topu/denetim.sh
cd "$(dirname "$0")/.."
if grep -rnIE '\bFILMLER\b|\bai_video_motoru\b(\/|"|$)|\bfilm2\b|\/content\/md[23]\b' colab ai_motor --include=*.py --include=*.sh --include=*.ipynb; then echo "AYRIM BOZUK"; exit 1; fi
echo "AYRIM TAMAM"
