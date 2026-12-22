"""NAG (Normalized Attention Guidance, Chen ve ark. 2025) — LightX2V Wan için çalışma anı yaması.
4 adımlı damıtılmış Wan'da CFG kapalı olduğundan negatif istem ("eriyen yüz, fazla parmak, oyun görüntüsü...") hiç
etki etmez. NAG, metin çapraz-dikkatinde olumlu ve olumsuz çıktıyı dikkat uzayında dışdeğerler, L1 normuyla sınırlar
ve olumlu çıktıyla karıştırır: negatif yönlendirme geri gelir, ek maliyet yalnız bir çapraz-dikkat geçişi.
Kullanım: import nag_yama; nag_yama.uygula(olcek=3.0, tau=2.0, alfa=0.2)   (LightX2VPipeline oluşturulmadan ÖNCE)
LightX2V sürümü uyuşmazsa sessizce devre dışı kalır (üretim eskisi gibi sürer)."""
import torch

DURUM = {"acik": False, "ctx": None, "olcek": 3.0, "tau": 2.0, "alfa": 0.2, "hata": None}


def _nag(z_pos, z_neg):
    z = z_pos + DURUM["olcek"] * (z_pos - z_neg)
    n_pos = z_pos.abs().sum(dim=-1, keepdim=True)
    n_z = z.abs().sum(dim=-1, keepdim=True)
    oran = n_z / (n_pos + 1e-6)
    z = torch.where(oran > DURUM["tau"], z * (DURUM["tau"] / (oran + 1e-6)), z)
    return DURUM["alfa"] * z + (1 - DURUM["alfa"]) * z_pos


def uygula(olcek=3.0, tau=2.0, alfa=0.2):
    try:
        from lightx2v.models.networks.wan.infer.pre_infer import WanPreInfer
        from lightx2v.models.networks.wan.infer.transformer_infer import WanTransformerInfer
        from lightx2v.models.runners.wan.wan_runner import WanRunner
    except Exception as e:
        DURUM["hata"] = f"içe aktarma: {e}"; print("NAG kapalı:", DURUM["hata"], flush=True); return False
    DURUM.update(olcek=olcek, tau=tau, alfa=alfa, acik=True)

    # 1) negatif istem CFG kapalıyken de kodlansın
    asil_metin = WanRunner.run_text_encoder_batch

    def metin(self, prompts, negative_prompts=None):
        out = asil_metin(self, prompts, negative_prompts)
        try:
            if DURUM["acik"] and negative_prompts and negative_prompts[0] and out.get("context_null") is None:
                out["nag_neg"] = self._encode_text_contexts(negative_prompts)
        except Exception as e:
            DURUM.update(acik=False, hata=f"metin: {e}")
        return out
    WanRunner.run_text_encoder_batch = metin

    # 2) ön çıkarımda negatif metni modelin metin gömmesinden geçir (olumlu bağlamla aynı yol)
    asil_on = WanPreInfer.infer

    def on(self, weights, inputs, *a, **k):
        out = asil_on(self, weights, inputs, *a, **k)
        DURUM["ctx"] = None
        try:
            neg = (inputs.get("text_encoder_output") or {}).get("nag_neg") if DURUM["acik"] else None
            if neg is not None:
                c = neg.squeeze(0)
                if self.sensitive_layer_dtype != self.infer_dtype:
                    c = c.to(self.sensitive_layer_dtype)
                o = torch.nn.functional.gelu(weights.text_embedding_0.apply(c), approximate="tanh")
                DURUM["ctx"] = weights.text_embedding_2.apply(o)
        except Exception as e:
            DURUM.update(acik=False, hata=f"ön çıkarım: {e}")
        return out
    WanPreInfer.infer = on

    # 3) metin çapraz-dikkatinde NAG (Wan2.2 I2V'de görüntü bağlamı yok → yalnız metin dikkati)
    asil_capraz = WanTransformerInfer.infer_cross_attn

    def capraz(self, phase, x, context, y_out, gate_msa):
        if not DURUM["acik"] or DURUM["ctx"] is None or getattr(self, "has_image_context", False):
            return asil_capraz(self, phase, x, context, y_out, gate_msa)
        try:
            if y_out is not None:
                if self.sensitive_layer_dtype != self.infer_dtype:
                    x = x.to(self.sensitive_layer_dtype) + y_out.to(self.sensitive_layer_dtype) * gate_msa.squeeze()
                else:
                    x.add_(y_out * gate_msa.squeeze())
            norm3_out = phase.norm3.apply(x)
            if self.sensitive_layer_dtype != self.infer_dtype:
                context = context.to(self.infer_dtype)
            n, d = self.num_heads, self.head_dim
            q = phase.cross_attn_norm_q.apply(phase.cross_attn_q.apply(norm3_out)).view(-1, n, d)

            def dikkat(ctx):
                kv = getattr(phase, "text_kv", None)
                k, v = kv.apply(ctx) if kv is not None else (phase.cross_attn_k.apply(ctx), phase.cross_attn_v.apply(ctx))
                k, v = phase.cross_attn_norm_k.apply(k).view(-1, n, d), v.view(-1, n, d)
                return phase.cross_attn_1.apply(q=q, k=k, v=v, cu_seqlens_q=self.cross_attn_cu_seqlens_q,
                                                cu_seqlens_kv=self.cross_attn_cu_seqlens_kv, max_seqlen_q=q.size(0),
                                                max_seqlen_kv=k.size(0))
            z_pos = dikkat(context)
            try:
                z_neg = dikkat(DURUM["ctx"].to(context.dtype).to(context.device))
                z = _nag(z_pos.float(), z_neg.float()).to(z_pos.dtype)
            except Exception as e:     # beklenmeyen sürüm farkı: NAG kapanır, bu adım normal dikkatle sürer
                DURUM.update(acik=False, hata=f"çapraz dikkat: {type(e).__name__}: {e}")
                print("NAG kapandı:", DURUM["hata"][:200], flush=True)
                z = z_pos
            return x, phase.cross_attn_o.apply(z)
        except Exception:
            raise
    WanTransformerInfer.infer_cross_attn = capraz
    print(f"NAG açık: ölçek={olcek} tau={tau} alfa={alfa}", flush=True)
    return True
