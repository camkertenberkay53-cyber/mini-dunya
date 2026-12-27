"""Shorts'un sonuna dikey kapanış kartını ekler (3,2 sn, çok hafif yaklaşma, tek derin vuruş). python3 colab/short_bitir.py GIRIS.mp4 CIKTI.mp4 [KART.png]"""
import subprocess, sys
g, c = sys.argv[1:3]; D = 3.2; K = sys.argv[3] if len(sys.argv) > 3 else "ai_motor/marka/son_kart_9x16.png"; S = "motor/studyo/sfx_kutuphanesi/impact_deep_down.wav"; n = round(D * 30)
sr = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries", "stream=sample_rate", "-of", "csv=p=0", g], capture_output=True, text=True, check=True).stdout.strip()
subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", g, "-i", K, "-i", S, "-filter_complex",
    f"[0:v]fps=30,setsar=1,format=yuv420p[v0];[1:v]scale=2160:3840,zoompan=z='1+0.035*on/{n}':x='iw/2-iw/zoom/2':y='ih*0.44-ih*0.44/zoom':d={n}:s=1080x1920:fps=30,setsar=1,format=yuv420p,fade=t=in:d=0.3,fade=t=out:st={D - .25}:d=0.25[v1];"
    f"[0:a]aresample=48000,aformat=channel_layouts=stereo[a0];[2:a]aresample=48000,aformat=channel_layouts=stereo,volume=0.55,apad,atrim=0:{D},afade=t=out:st={D - 1}:d=1[a1];[v0][a0][v1][a1]concat=n=2:v=1:a=1[v][a]",
    "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-crf", "15", "-preset", "veryfast", "-c:a", "aac", "-b:a", "256k", "-ar", sr or "48000", "-movflags", "+faststart", c], check=True)
print("SHORT_BITTI", c, flush=True)
