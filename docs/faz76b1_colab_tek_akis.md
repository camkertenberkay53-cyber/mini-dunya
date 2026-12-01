# Faz-76B.1 — Colab tek akış

`colab/sahne3d_final.ipynb` üç kod hücresinden oluşur. Her hücre tekrar çalıştırılabilir.

1. **HAZIRLA**
   - Depoyu klonlar ya da günceller (`DAL`).
   - Eksik Python paketlerini kurar.
   - Blender 5.3'ü indirir (yalnız bir kez; eksik sistem kitaplığı varsa onları da kurar).
   - İsteğe bağlı olarak Drive önbelleğini bağlar.
   - `otomatik_varlik_indir.py` betiğini çalıştırır (var olanı tekrar indirmez).
   - Setin hazır olup olmadığını denetler.
   - `/content/render` klasörünü oluşturur.

   Bir aşama başarısız olursa `[aşama]` adı ve çıktının son satırları gösterilir.

2. **VİDEO ÜRET** — `python3 -m motor.sahne3d.final_cli --set SET` otomatik kipte çalışır:
   - **Hızlı video:** 4 sn, her kare gerçek render, 360x640. Motor sırası:
     - GPU varsa: Cycles GPU → EEVEE → Cycles CPU
     - GPU yoksa: EEVEE → Cycles CPU
   - **Final süre sondası:** GPU varsa 1080x1920'de 2 kare render edilip kare süresi ölçülür. 15 sn'lik final tahmini `BUTCE_DK` içinde kalıyorsa final render edilir.
   - **Yedek:** Final bütçeye sığmazsa, 15 sn'lik hızlı video bütçeye sığıyorsa o üretilir; o da sığmazsa 4 sn'lik video teslim edilir.

   Render sırasında her 30 sn'de bir ilerleme satırı yazılır. Video üretilemezse aşama adı ve `blender.log` dosyasının son 40 satırı gösterilir, hücre hata verir.

3. **İNDİR**
   - `files.download` ile videoyu indirir.
   - Dosya yoksa anlaşılır bir hata verir.
   - GitHub Release yüklemesi isteğe bağlıdır (`GITHUB_RELEASE = False`).

Komut satırı:
- Yalnız hızlı video: `final_cli --mod hizli`
- Eski doğrudan final davranışı: `final_cli --mod final [--cycles-gpu]`
