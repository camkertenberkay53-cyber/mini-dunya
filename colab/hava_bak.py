"""Kuş bakışı kliplerin ızgaralı kareleri (etiket çapası seçmek için): python hava_bak.py CIKTI HEDEF.jpg ad ad ..."""
import glob, subprocess, sys
O, H, L = sys.argv[1], sys.argv[2], sys.argv[3:]; f = []; g = []
for n, ad in enumerate(L):
    y = glob.glob(f"{O}/[0-9]*_{ad}.mp4")[0]
    d = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", y], capture_output=True, text=True).stdout)
    for k, t in enumerate((0.3, d * 0.33, d * 0.62)):
        g += ["-ss", f"{t:.2f}", "-i", y]; i = len(f)
        f.append(f"[{i}:v]trim=end_frame=1,scale=960:528,drawgrid=w=96:h=52.8:t=1:c=white@0.45,drawgrid=w=480:h=264:t=2:c=yellow@0.6,drawtext=text='{ad} t{t:.1f}':x=8:y=8:fontsize=26:fontcolor=yellow:borderw=2[a{i}]")
m = len(f); fc = ";".join(f) + ";" + "".join(f"[a{i}]" for i in range(m)) + f"xstack=inputs={m}:layout=" + "|".join(f"{(i % 3) * 960}_{(i // 3) * 528}" for i in range(m)) + "[v]"
subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", *g, "-filter_complex", fc, "-map", "[v]", "-frames:v", "1", "-q:v", "3", H], check=True)
