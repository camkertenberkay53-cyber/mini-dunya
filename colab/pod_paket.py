"""Colab'da: filmde eksik kliplerin karelerini tek pakete koyar, listesini yazar. python3 colab/pod_paket.py [ek klip…] → /content/pod_kare.tar, /content/pod_liste.txt"""
import json, os, re, subprocess, sys
A = "/content/drive/MyDrive/BILGI_TOPU/motor"; I = A + "/cikti/prova/izle"; K = A + "/isler/ankara_1402/drone"; Z = "/content/bt2/ai_motor/kutuphane/duzenler/"; L = []
for v in json.load(open(Z + "ankara_kurgu2.json")).values():
    for m in v.split():
        if m[:2] == "H:": continue
        for q in (m.split(":")[3].split(",") if m[:2] == "K:" else [re.split(r"[+:]", m)[0]]): q in L or L.append(q)
for h in json.load(open(Z + "ankara_haritalar.json")).values(): [L.append(k) for k in h.get("klip", []) if k not in L]
E = [k for k in L if not os.path.exists(f"{I}/drone_{k}.mp4")]; V = [k for k in sys.argv[1:] + E if os.path.exists(f"{K}/{k}.jpg")]; B = [k for k in E if k not in V and k.endswith("u_0") and k.replace("u_0", "_0") in E]; Y = [k for k in E if k not in V and k not in B]
for k in list(Y):                                        # devam klibinin aslı hazır, karesi yok → son kareden çıkar
    a = f"{I}/drone_{k.replace('u_0', '_0')}.mp4"
    if k.endswith("u_0") and os.path.exists(a): subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-sseof", "-0.12", "-i", a, "-update", "1", "-q:v", "1", f"{K}/{k}.jpg"]); V.append(k); Y.remove(k)
subprocess.run(["tar", "cf", "/content/pod_kare.tar", "-C", K] + [k + ".jpg" for k in dict.fromkeys(V)]); open("/content/pod_liste.txt", "w").write(" ".join(dict.fromkeys(V + B)))
print("EKSİK", len(E), "· karesi hazır", len(V), "· aslı bitince çıkacak", len(B), "· KARESİ YOK", *Y); print(os.path.getsize("/content/pod_kare.tar") // 2**20, "MB"); print(open("/content/pod_liste.txt").read())
