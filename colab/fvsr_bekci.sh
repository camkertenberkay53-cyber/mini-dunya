# gereken iki çekirdek derlenince gerisini atla, kur, denemeyi başlat
O=/content/Block-Sparse-Attention/build/temp*/csrc/block_sparse_attn/src; cd /content/md2
until [ -s "$(ls $O/flash_fwd_block_hdim128_bf16_sm80.o 2>/dev/null)" ] && [ -s "$(ls $O/flash_fwd_block_hdim128_bf16_causal_sm80.o 2>/dev/null)" ]; do sleep 2; done; sleep 3
pkill -f flashvsr_kur.sh; pkill -f bsa_derle; pkill ninja; pkill nvcc; pkill cicc; sleep 1
bash colab/flashvsr_kur.sh > /content/fvsr_kur.log 2>&1; /content/fvsr_env/bin/python colab/flashvsr_dene.py kv04_0 F20u_0 kle5_0 > /content/fvsr_dene.log 2>&1
