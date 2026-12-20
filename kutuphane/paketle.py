"""Grup klasörünü ~1,5 GB'lık zip parçalarına böler (Kaggle yüklemesi tek dev/çok sayıda dosyada zaman aşımına düşüyor).
Katalog/künye dosyaları açıkta kalır. Kullanım: python paketle.py KLASOR"""
import os, shutil, sys, zipfile

D = sys.argv[1]; SINIR = 1.5e9
alt = sorted(x for x in os.listdir(D) if os.path.isdir(os.path.join(D, x)))
no, boy, z = 0, 0, None
for a in alt:
    if z is None or boy > SINIR:
        if z: z.close()
        no += 1; boy = 0
        z = zipfile.ZipFile(os.path.join(D, f"parca_{no:02d}.zip"), "w", zipfile.ZIP_STORED, allowZip64=True)
    for k, _, ds in os.walk(os.path.join(D, a)):
        for d in ds:
            p = os.path.join(k, d); z.write(p, os.path.relpath(p, D)); boy += os.path.getsize(p)
    shutil.rmtree(os.path.join(D, a))
if z: z.close()
print("parça:", no)
