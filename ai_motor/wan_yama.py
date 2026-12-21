"""Wan 2.2'yi flash_attn olmadan çalıştırır: flash_attention → PyTorch SDPA yedeği (Colab'da flash_attn derlenmiyor)."""
import sys
p = (sys.argv[1] if len(sys.argv) > 1 else "/content/Wan2.2") + "/wan/modules/attention.py"
s = open(p).read()
if "_fa_orig" not in s:
    s += '''

# --- Colab yaması: flash_attn yoksa PyTorch SDPA'ya düş ---
_fa_orig = flash_attention
def flash_attention(q, k, v, q_lens=None, k_lens=None, dropout_p=0., softmax_scale=None, q_scale=None,
                    causal=False, window_size=(-1, -1), deterministic=False, dtype=torch.bfloat16, version=None):
    if FLASH_ATTN_2_AVAILABLE or globals().get("FLASH_ATTN_3_AVAILABLE", False):
        return _fa_orig(q, k, v, q_lens, k_lens, dropout_p, softmax_scale, q_scale, causal, window_size, deterministic, dtype, version)
    cikis = q.dtype
    qq, kk, vv = (x.to(dtype).transpose(1, 2) for x in (q, k, v))
    if q_scale is not None:
        qq = qq * q_scale
    maske = None
    if k_lens is not None:
        Lk = kk.shape[2]
        maske = (torch.arange(Lk, device=kk.device)[None, :] < k_lens.to(kk.device)[:, None]).view(kk.shape[0], 1, 1, Lk)
    o = torch.nn.functional.scaled_dot_product_attention(qq, kk, vv, attn_mask=maske, dropout_p=dropout_p, is_causal=causal, scale=softmax_scale)
    return o.transpose(1, 2).contiguous().to(cikis)
'''
    open(p, "w").write(s)
print("yama tamam")
