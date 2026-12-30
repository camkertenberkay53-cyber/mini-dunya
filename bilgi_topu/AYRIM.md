# Bilgi Topu ile Harp Sineması ayrımı

Bu dal (`bilgi-topu`) yalnız Bilgi Topu kanalı içindir. Harp Sineması `film2` dalında yürür. İki dal birbirine birleştirilmez.

| Yer | Bilgi Topu | Harp Sineması (dokunulmaz) |
|---|---|---|
| GitHub | `bilgi-topu` dalı | `film2` dalı |
| Drive | `BILGI_TOPU` | `HARP_SINEMASI` (içinde `FILMLER`, `ai_video_motoru`; kökte aynı adla kısayolları) |
| Ortak | GitHub `ortak-motor` dalı: dudak eşleme, uzun sahne, bilgi ekranı, `DERSLER.json` | aynı dal |
| Flow | adı "BILGI TOPU" ile başlayan projeler | diğer projeler |
| Colab | adı `BILGI_TOPU_` ile başlayan ayrı not defteri ve ayrı makine; klon `/content/bt2`, `/content/bt3` | `/content/md2`, `/content/md3` |
| RunPod | adı `bilgi-topu-` ile başlayan ayrı makine, iş bitince silinir | diğer makineler |
| YouTube anahtarı | adında `EN` geçen, kanal kodu `yo` | adında `EN` geçmeyen |

## Kurallar

- Flow'dan inen dosya Drive köküne konmaz. Harp Sineması'nın `drive_duzen.py` betiği kökteki Flow adlı dosyaları kendi klasörüne taşır.
- Dosya adı `BT_<konu>_<sıra>` ile başlar. Örnek: `BT_GUNES_01_gunduz.jpg`.
- `colab/` altında adında film geçen betikler (ankara, drakula, hannibal, otlukbeli) Harp Sineması'ndan kalan örnektir, bu kanalda çalıştırılmaz.
- Bu kanala ait yeni kod `bilgi_topu/` klasörüne yazılır.
