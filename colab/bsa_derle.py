"""Block-Sparse-Attention derlemesi: makinedeki derleyici (CUDA 13) torch'un sürümünden (12.9) yeni; sürüm kapısını geçip yalnız RTX 50 serisi için derler."""
import os, runpy, sys
os.environ.setdefault("TORCH_CUDA_ARCH_LIST", "12.0"); os.chdir("/content/Block-Sparse-Attention"); sys.path.insert(0, os.getcwd())
import torch.utils.cpp_extension as c
c._check_cuda_version = lambda *a, **k: None
sys.argv = ["setup.py", "install"]; runpy.run_path("setup.py", run_name="__main__")
