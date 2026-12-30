"""Bitmiş filmin sesini yazıya döker. python3 bilgi_topu/film_duy.py FILM"""
import subprocess, sys, numpy as np
from faster_whisper import WhisperModel
a = np.frombuffer(subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", sys.argv[1], "-ar", "16000", "-ac", "1", "-f", "f32le", "-"], capture_output=True).stdout, np.float32)
for s in WhisperModel("small", device="cpu", compute_type="int8").transcribe(a, language="tr", vad_filter=True, condition_on_previous_text=False)[0]: print(f"{int(s.start // 60)}:{s.start % 60:04.1f}{s.text}", flush=True)
