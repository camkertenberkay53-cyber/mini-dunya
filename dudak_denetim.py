"""ORTAK MOTOR · Dudak denetimi: konuşan kişinin ağzı oynuyor mu, dinleyeninki kapalı mı, ağız sesle aynı anda mı açılıyor?
python3 dudak_denetim.py KLIP.mp4 PLAN.json ID [elif=0,kemal=1]   (yüzlerin soldan sağa sırası)
Her replik için hareket oranı ve ses-dudak uyumu yazılır. KALDI yazan klip filme girmez; ölçü yalnız eler, son karar gözle verilir."""
import json, os, subprocess, sys, urllib.request
import cv2, numpy as np
MODEL = "/tmp/yuz.task"


def ag():
    import mediapipe as mp
    from mediapipe.tasks.python import vision, BaseOptions
    if not os.path.exists(MODEL): urllib.request.urlretrieve("https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task", MODEL)
    return mp, vision.FaceLandmarker.create_from_options(vision.FaceLandmarkerOptions(base_options=BaseOptions(model_asset_path=MODEL), num_faces=3, min_face_detection_confidence=.3, min_face_presence_confidence=.3))


def agizlar(klip):
    """Kare başına, soldan sağa yüzlerin ağız açıklığı (dudak arası / yüz boyu)."""
    mp, f = ag(); v = cv2.VideoCapture(klip); o = []
    while True:
        ok, k = v.read()
        if not ok: break
        h, w = k.shape[:2]; satir = []
        for a in (0, 1):      # yüz küçükse iki yarı ayrı ayrı bakılır
            x0 = 0 if a == 0 else w // 2 - w // 10; p = k[:, x0: w // 2 + w // 10 if a == 0 else w]
            r = f.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=cv2.cvtColor(p, cv2.COLOR_BGR2RGB).copy()))
            for l in r.face_landmarks:
                q = lambda i: np.array([l[i].x * p.shape[1] + x0, l[i].y * h]); satir.append((q(1)[0], np.linalg.norm(q(13) - q(14)) / (np.linalg.norm(q(10) - q(152)) + 1e-6)))
        satir.sort(); t = []
        for s in satir:
            if not t or s[0] - t[-1][0] > w * .06: t.append(s)
        o.append(t)
    return o, v.get(cv2.CAP_PROP_FRAME_WIDTH)


def denetle(klip, x, yer):
    A, w = agizlar(klip); n = len(A); kisi = sorted(yer, key=yer.get); K = {k: np.full(n, np.nan) for k in kisi}
    ort = [np.median([t[j][0] for t in A if len(t) == len(kisi)] or [w * (j + .5) / len(kisi)]) for j in range(len(kisi))]
    for i, t in enumerate(A):
        for px, m in t: K[kisi[int(np.argmin([abs(px - o) for o in ort]))]][i] = m
    y = np.frombuffer(subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", klip, "-ac", "1", "-ar", "24000", "-f", "f32le", "-"], capture_output=True).stdout, np.float32); z = np.zeros(n)
    for i in range(min(n, len(y) // 1000)): z[i] = np.sqrt((y[i * 1000:(i + 1) * 1000] ** 2).mean() + 1e-12)
    kotu = 0; yum = lambda q: np.convolve(q, np.ones(3) / 3, "same")
    for r, kim, a, b in x["cizelge"]:
        s = slice(int(a * 24), min(int(b * 24) + 2, n)); m = {k: float(np.nanstd(K[k][s])) if np.isfinite(K[k][s]).sum() > 4 else -1 for k in kisi}; e = K[kim][s]; g = np.isfinite(e); u = -1.
        if g.sum() > 8: u = max(np.corrcoef(yum(e[g]), yum(np.roll(z, d)[s][g]))[0, 1] for d in (-2, -1, 0, 1, 2))
        dg = max([m[k] for k in kisi if k != kim] or [0]); d = "YUZ YOK" if m[kim] < 0 else "GECTI" if m[kim] > .012 and m[kim] > 1.5 * dg else "KALDI"; kotu += d == "KALDI"
        print(f"{d:8s} {r} {kim} {a:.1f}-{b:.1f} konuşan {m[kim]:.3f} dinleyen {dg:.3f} ses uyumu {u:.2f}")
    print("SONUC", "TEMIZ" if not kotu else f"{kotu} replik kaldı"); return kotu


if __name__ == "__main__":
    x = next(c for c in json.load(open(sys.argv[2]))["cekim"] if c["id"] == sys.argv[3])
    yer = dict((a.split("=")[0], int(a.split("=")[1])) for a in sys.argv[4].split(",")) if len(sys.argv) > 4 else {k: i for i, k in enumerate(sorted({c[1] for c in x["cizelge"]}))}
    sys.exit(1 if denetle(sys.argv[1], x, yer) else 0)
