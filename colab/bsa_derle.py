"""Block-Sparse-Attention derlemesi: makinedeki derleyici (CUDA 13) torch'un sürümünden (12.9) yeni; sürüm kapısını geçip yalnız RTX 50 serisi için derler."""
import os, runpy, sys
os.environ.setdefault("TORCH_CUDA_ARCH_LIST", "12.0"); os.environ.setdefault("NVCC_THREADS", "1"); os.chdir("/content/Block-Sparse-Attention"); sys.path.insert(0, os.getcwd())
import torch.utils.cpp_extension as c
c._check_cuda_version = lambda *a, **k: None; _E = c.CUDAExtension
def _ileri(*a, **k):      # geri geçiş (eğitim) çekirdekleri derlemede belleği taşırıyor ve netleştirmede kullanılmıyor; yükleyen taraf RTLD_LAZY kullanmalı
    k["sources"] = [x for x in k["sources"] if "bwd" not in os.path.basename(x) and ("fwd" not in os.path.basename(x) or "hdim128_bf16" in x)]; print("KAYNAK", len(k["sources"]), flush=True); return _E(*a, **k)
c.CUDAExtension = _ileri
sys.argv = ["setup.py", "install"]; runpy.run_path("setup.py", run_name="__main__")
