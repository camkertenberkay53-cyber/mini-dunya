"""Görüntüye senkron ses efekti (foley): HunyuanVideo-Foley (Tencent Hunyuan Community License — AB/İngiltere/G.Kore
dışında ticari kullanım; kanal Türkiye'de). Her klip için kılıç, at nalı, top, ok, kalabalık sesi; 48 kHz.
Ayrı sanal ortamda kurulur (ana ortamın paketleri bozulmasın). XL model + offload (L4'e sığar).
Kullanım: python foley_uret.py IS_LISTESI.json      # [{"video": "...mp4", "istem": "...", "cikti": "...wav"}, ...]
Her çıktı: tek kanal wav (klip süresinde). Başarısız klipler atlanır (kurgu sessiz devam eder). Çıkış kodu 0 = en az biri."""
import glob, json, os, shutil, subprocess, sys

KOK = os.environ.get("FOLEY_KOK", "/content/hvfoley")
ENV = KOK + "_env"
MODEL = os.environ.get("FOLEY_MODEL", "/content/hvfoley_model")


def kos(k, **kw):
    print("$", k[:160], flush=True)
    return subprocess.run(k, shell=True, **kw).returncode


def kur():
    if not os.path.exists(KOK):
        if kos(f"git clone -q --depth 1 https://github.com/Tencent-Hunyuan/HunyuanVideo-Foley {KOK}"):
            return False
    if not os.path.exists(f"{ENV}/bin/python"):
        kos("pip -q install virtualenv")
        kos(f"python -m virtualenv -q --system-site-packages {ENV}")
        # torch ailesi Colab'dakiyle ortak kalır; geri kalan gereksinimler ayrı ortama
        kos(f"grep -viE '^(torch|torchvision|torchaudio)([=<> ]|$)' {KOK}/requirements.txt > /tmp/foley_req.txt; "
            f"{ENV}/bin/pip -q install -r /tmp/foley_req.txt 2>&1 | tail -2")
    # Colab'ın ortak flax/jax/tensorflow'u numpy 1.26 ile çöküyor → bu ortamda hiç yüklenmesinler (23 Aralık: 45 klip sessiz kalmıştı)
    for sp in glob.glob(f"{ENV}/lib/python3*/site-packages"):
        open(f"{sp}/aa_flaxsiz.pth", "w").write('import os; os.environ.update(USE_FLAX="0", USE_JAX="0", USE_TF="0")\n')
        if os.path.isdir(f"{sp}/tensorboard/compat"): open(f"{sp}/tensorboard/compat/notf.py", "w").close()
    if not os.path.exists(f"{ENV}/_mldtypes"):
        kos(f"{ENV}/bin/pip -q install --no-deps ml_dtypes==0.5.1 2>&1 | tail -1 && touch {ENV}/_mldtypes")
    if not glob.glob(f"{MODEL}/*xl*.pth"):
        kos(f"{ENV}/bin/python -c \"from huggingface_hub import snapshot_download; snapshot_download('tencent/HunyuanVideo-Foley', "
            f"local_dir='{MODEL}', allow_patterns=['*xl*', '*.json', '*.yaml', 'vae*', '*synchformer*', '*.txt', 'config*'])\"")
    return os.path.exists(f"{ENV}/bin/python")


def main():
    isler = json.load(open(sys.argv[1]))
    if not isler or not kur():
        sys.exit(1)
    tamam = 0
    if len(isler) > 3:                                 # tek yüklemeyle toplu yol; olmazsa aşağıdaki tek tek yol eksikleri tamamlar
        subprocess.run([f"{ENV}/bin/python", os.path.join(os.path.dirname(os.path.abspath(__file__)), "foley_toplu.py"), os.path.abspath(sys.argv[1]), MODEL], cwd=KOK, stderr=subprocess.DEVNULL)
    for k, it in enumerate(isler):
        if os.path.exists(it["cikti"]):
            tamam += 1; continue
        od = f"/tmp/foley_out_{k}"; shutil.rmtree(od, ignore_errors=True); os.makedirs(od)
        r = subprocess.run([f"{ENV}/bin/python", "infer.py", "--model_path", MODEL, "--model_size", "xl", "--enable_offload",
                            "--single_video", it["video"], "--single_prompt", it["istem"], "--output_dir", od],
                           cwd=KOK, capture_output=True, text=True)
        aday = sorted(glob.glob(f"{od}/**/*.wav", recursive=True)) + sorted(glob.glob(f"{od}/**/*.mp4", recursive=True))
        if r.returncode or not aday:
            print(f"foley atlandı [{k}]: {(r.stderr or r.stdout)[-400:]}", flush=True)
            continue
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", aday[0], "-vn", "-ac", "1", "-ar", "48000", it["cikti"]])
        if os.path.exists(it["cikti"]):
            tamam += 1
    print(f"FOLEY_TAMAM {tamam}/{len(isler)}", flush=True)
    sys.exit(0 if tamam else 1)


if __name__ == "__main__":
    main()
