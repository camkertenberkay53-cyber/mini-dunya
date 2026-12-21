"""Film müziği (GPU): ACE-Step 1.5 (MIT lisanslı; çıktı ticari kullanılabilir) ile sözsüz, epik belgesel müziği üretir.
Kendi ortamında çalışır (uv; Python 3.11/3.12) → ana ortamın paketlerine dokunmaz. Kurulum ilk çağrıda yapılır (~5-10 dk).
Kullanım: python muzik_uret.py CIKTI.wav SURE_SN "İSTEM"
Başarısızsa çıkış kodu 1 (film_kurgu.py o zaman kodla üretilen yedek müzik yatağını kullanır)."""
import os, subprocess, sys, textwrap

CIKTI, SURE, ISTEM = sys.argv[1], float(sys.argv[2]), sys.argv[3]
KOK = os.environ.get("ACE_KOK", "/content/ACE-Step-1.5")


def kos(k):
    print("$", k[:150], flush=True)
    return subprocess.run(k, shell=True).returncode


def kur():
    if not os.path.exists(os.path.expanduser("~/.local/bin/uv")) and kos("which uv") != 0:
        kos("curl -LsSf https://astral.sh/uv/install.sh | sh")
    os.environ["PATH"] = os.path.expanduser("~/.local/bin") + ":" + os.environ["PATH"]
    if not os.path.exists(KOK):
        if kos(f"git clone -q --depth 1 https://github.com/ACE-Step/ACE-Step-1.5.git {KOK}"):
            return False
    return kos(f"cd {KOK} && uv sync -q") == 0


BETIK = textwrap.dedent(r'''
    import os, sys, shutil, glob
    from acestep.handler import AceStepHandler
    from acestep.llm_inference import LLMHandler
    from acestep.inference import GenerationParams, GenerationConfig, generate_music
    kok, cikti, sure, istem = sys.argv[1], sys.argv[2], float(sys.argv[3]), sys.argv[4]
    dit = AceStepHandler(); dit.initialize_service(project_root=kok, config_path="acestep-v15-turbo", device="cuda")
    llm = LLMHandler()
    try:
        llm.initialize(checkpoint_dir=os.path.join(kok, "checkpoints"), lm_model_path="acestep-5Hz-lm-0.6B", backend="pt", device="cuda")
    except Exception as e:
        print("LM yok, düşünmesiz devam:", e)
    p = GenerationParams(task_type="text2music", caption=istem, lyrics="[Instrumental]", instrumental=True,
                         duration=sure, thinking=False, use_cot_caption=False, use_cot_language=False, seed=1071)
    c = GenerationConfig(batch_size=1, audio_format="wav")
    r = generate_music(dit, llm, p, c, save_dir=os.path.dirname(cikti) or ".")
    if not r.success or not r.audios:
        print("HATA", r.error or r.status_message); sys.exit(1)
    shutil.move(r.audios[0]["path"], cikti); print("MUZIK_TAMAM", cikti)
''')


def main():
    if not kur():
        sys.exit(1)
    b = os.path.join(KOK, "_film_muzik.py"); open(b, "w").write(BETIK)
    hedef = os.path.abspath(CIKTI)
    r = subprocess.run(["uv", "run", "python", b, KOK, hedef, str(min(max(SURE, 20), 600)), ISTEM], cwd=KOK, env={**os.environ, "MPLBACKEND": "Agg"})
    sys.exit(0 if r.returncode == 0 and os.path.exists(hedef) else 1)


if __name__ == "__main__":
    main()
