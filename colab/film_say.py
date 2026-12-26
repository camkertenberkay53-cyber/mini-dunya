"""Bir filmin planını özetler (salt okur): sahne sayısı, türleri, toplam süre. python3 colab/film_say.py <film.json>"""
import collections, json, sys
d = json.load(open(sys.argv[1])); print({k: (type(v).__name__, len(v) if hasattr(v, "__len__") else v) for k, v in d.items()})
for k, v in d.items():
    if isinstance(v, list) and v and isinstance(v[0], dict) and len(v) > 10:
        print(k, len(v), "alanlar", sorted({a for x in v for a in x})[:30])
        for a in ("tur", "tip", "kaynak", "gorsel"):
            c = collections.Counter(str(x.get(a))[:24] for x in v)
            if 1 < len(c) < 15: print(" ", a, dict(c))
        s = [float(x[a]) for x in v for a in ("sure", "sn") if isinstance(x.get(a), (int, float))]; print("  süre toplam", round(sum(s), 1), "ort", round(sum(s) / max(1, len(s)), 2)); print("  örnek", json.dumps(v[3], ensure_ascii=False)[:300])
