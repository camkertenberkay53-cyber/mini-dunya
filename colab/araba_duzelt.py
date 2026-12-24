"""s097: arabanın içinden çıkan atlılar atılır (3.75 sn sonrası kalır); e_takip: üstten süvari taarruzu (u066 aynalı). python araba_duzelt.py CIKTI"""
import glob, os, shutil, subprocess, sys
O = sys.argv[1]; os.makedirs(O + "/_eski", exist_ok=True)
def kes(kay, hd, a, b, vf, ad):
    gec = "/content/_gec.mp4"; subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-ss", str(a), "-to", str(b), "-i", kay, *(["-vf", vf] if vf else []), "-c:v", "libx264", "-crf", "8", "-c:a", "aac", "-b:a", "256k", gec], check=True)
    shutil.copyfile(gec, hd); os.utime(hd); e = f"{O}/_iyi_film_{ad}.mp4"
    if os.path.exists(e): os.remove(e)
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", hd, "-vn", "-ac", "1", "-ar", "48000", f"{O}/_foley_{ad}.wav"], check=True); print("yerleşti", ad)
s = glob.glob(O + "/[0-9]*_s097.mp4")[0]; y = O + "/_eski/s097.araba_oncesi.mp4"
if not os.path.exists(y): shutil.copyfile(s, y)
kes(y, s, 3.72, 7.78, None, "s097"); kes(glob.glob(O + "/[0-9]*_u066.mp4")[0], O + "/232_e_takip.mp4", 0.0, 4.7, "hflip", "e_takip")
