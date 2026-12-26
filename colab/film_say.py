"""Bir filmin planını özetler (salt okur). python3 colab/film_say.py <film.json> [tip ...]  → seçilen türlerin tam içeriği"""
import collections, json, sys
d = json.load(open(sys.argv[1])); v = d["bolumler"]; print(len(v), dict(collections.Counter(x["tip"] for x in v)))
for n, x in enumerate(v):
    if x["tip"] in sys.argv[2:]: print(n, json.dumps(x, ensure_ascii=False)[:1500], "\n")
