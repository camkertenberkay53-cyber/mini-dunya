"""LTX-2.5 taslak: tam boy çekimin YALNIZ birinci aşamasını (yarı boy) üretir ve açar. Tohum ve hedef boy aynı kaldığı için tam çekimin birinci aşamasıyla
aynı sahnedir (720p'de tohum denemek başka sahne verir, o yüzden kullanılmaz). Kullanım ltx_pipelines.distilled ile aynı: python ltx_taslak.py --prompt … --seed …
DENENMEDİ: ilk kart açılışında bir klipte taslak ile tam çekim yan yana karşılaştırılacak."""
import ltx_pipelines.distilled as d

if __name__ == "__main__":
    asil = d.denoise_chunks; sayac = [0]

    def denoise(chunks, stage, **k):
        sayac[0] += 1
        return asil(chunks, stage, **k) if sayac[0] == 1 else chunks       # ikinci aşama atlanır
    d.denoise_chunks = denoise; d.spatially_upsample_chunks = lambda c, u: c  # büyütme atlanır
    d.main()
