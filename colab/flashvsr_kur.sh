# FlashVSR v1.1 kurulumu (ayrı ortam; üretim ortamına dokunmaz). bash colab/flashvsr_kur.sh
set -e; export CUDA_HOME=${CUDA_HOME:-/usr/local/cuda} MAX_JOBS=4; cd /content
[ -d FlashVSR ] || git clone -q --depth 1 https://github.com/OpenImagingLab/FlashVSR
[ -d Block-Sparse-Attention ] || git clone -q --depth 1 https://github.com/mit-han-lab/Block-Sparse-Attention
[ -d fvsr_env ] || python3 -m venv --system-site-packages fvsr_env
. fvsr_env/bin/activate; python -c "import torch;print('torch',torch.__version__,torch.version.cuda)"; which nvcc || ls $CUDA_HOME/bin/nvcc
grep -viE '^(torch|torchvision|torchaudio)([=<>~ ]|$)' FlashVSR/requirements.txt > fvsr_req.txt; pip install -q -r fvsr_req.txt packaging ninja huggingface_hub
echo /content/FlashVSR > $(python -c "import site;print(site.getsitepackages()[0])")/flashvsr.pth      # kurulum betiği ayrı derleme ortamında çöküyor; yol eklemek yeter
hf download JunhaoZhuang/FlashVSR-v1.1 --local-dir FlashVSR/examples/WanVSR/FlashVSR-v1.1 > /dev/null
echo AGIRLIK_TAMAM; du -sh FlashVSR/examples/WanVSR/FlashVSR-v1.1
(cd Block-Sparse-Attention && nice -n 15 python /content/md2/colab/bsa_derle.py > ../bsa.log 2>&1) && echo BSA_TAMAM || { tail -5 bsa.log; exit 1; }
ln -sf infer_flashvsr_v1.1_full.py /content/FlashVSR/examples/WanVSR/infer_flashvsr_v1_1_full.py; echo KURULUM_TAMAM
