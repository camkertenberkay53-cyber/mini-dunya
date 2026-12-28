"""Flow'dan inen kareleri plana göre adlandırıp paketler. python3 colab/kare_paket.py ESLEME.json KARE_KLASORU[,YEDEK] CIKTI_KLASORU   (aynı ada uyan en yeni dosya kazanır)"""
import glob, json, os, shutil, sys
E = json.load(open(sys.argv[1])); D = sys.argv[2].split(","); C = sys.argv[3]; os.makedirs(C, exist_ok=True); eks = []
for k, ad in E.items():
    U = [y for d in D for y in glob.glob(d + "/*.jp*g") if os.path.basename(y).lower().replace("_", " ").startswith(ad)]
    if U: y = max(U, key=os.path.getmtime); shutil.copy(y, f"{C}/{k}.jpg"); print(k, os.path.basename(y), f"({len(U)} aday)" if len(U) > 1 else "")
    else: eks.append((k, ad))
print("EKSIK", eks)
