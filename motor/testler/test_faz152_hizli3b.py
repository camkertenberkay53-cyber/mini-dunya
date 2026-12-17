"""Faz-152: C rasterleyici — derinlik testi, gölge, yedek yol."""
import numpy as np
import pytest

from motor.anlatim import hizli3b, uc_boyut as ub


def _kam():
    return ub.Kamera(hedef=(0, 0, 0), yaw=0, pitch=35, uzaklik=200, odak=300, merkez=(100, 100))


def test_derleme():
    assert hizli3b.kutuphane() is not None


def test_derinlik_yakin_kazanir():
    S = ub.Sahne3B()
    S.yuzler += ub.kutu(0, 0, 0, 40, 40, 40, (1.0, 0.0, 0.0))     # önde kırmızı (kameraya yakın: güney)
    S.yuzler += ub.kutu(0, 60, 0, 80, 20, 80, (0.0, 0.0, 1.0))    # arkada mavi, daha yüksek
    img = hizli3b.ciz(S, _kam(), 200, 200, golge=False, ss=1, ssao=False)
    merkez = img[110, 100, :3].astype(int)                           # BGR
    assert merkez[2] > merkez[0]                                     # kırmızı önde görünür


def test_golge_yere_duser():
    S = ub.Sahne3B()
    S.yuzler += ub.kutu(0, 0, 0, 20, 20, 60, (0.8, 0.8, 0.8))
    maske = np.ones((100, 100), bool)
    zemin = dict(maske=maske, kutu=(-500, -500, 500, 500), kara=(0.6, 0.6, 0.6), deniz=(0, 0, 1),
                 gok_ust=(0.3, 0.4, 0.7), gok_ufuk=(0.8, 0.8, 0.8), pus=1e6)
    kam = ub.Kamera(hedef=(0, 0, 0), yaw=0, pitch=89, uzaklik=300, odak=300, merkez=(100, 100))   # tepeden
    img = hizli3b.ciz(S, kam, 200, 200, zemin=zemin, golge=True, ss=1, ssao=False, golge_yaricap=200)
    # gölge Güneş'in tersine (ISIK güneybatıda → gölge kuzeydoğuya): kulenin kuzeydoğusu koyu, güneybatısı açık
    dx, dy = -ub.ISIK[0] / ub.ISIK[2] * 30, -ub.ISIK[1] / ub.ISIK[2] * 30
    gx, gy = int(100 + dx), int(100 - dy)
    karsi = (int(100 - dx), int(100 + dy))
    assert img[gy, gx, :3].mean() < img[karsi[1], karsi[0], :3].mean() * 0.8


def test_yedek_yol(monkeypatch):
    monkeypatch.setattr(hizli3b, "kutuphane", lambda: None)
    assert hizli3b.ciz(ub.Sahne3B(), _kam(), 50, 50) is None
