"""Smile SVI : ajustement, densité, digitale et arbitrage."""

import math

import numpy as np
import pytest

from pricer import calibrer_svi, prix_bsm
from pricer.smile import SmileSVI

K = np.array([70, 80, 90, 95, 100, 105, 110, 120, 130.0])
VOLS = np.array([31.5, 27.2, 23.3, 21.5, 20.0, 18.8, 18.0, 17.5, 17.9]) / 100
MARCHE = {"S": 100, "r": 0.03, "q": 0.01, "T": 0.5}


@pytest.fixture(scope="module")
def smile():
    return calibrer_svi(K, VOLS, **MARCHE)


def test_ajuste_les_cotations(smile):
    assert smile.rmse < 5e-4


def test_retrouve_une_courbe_svi():
    vrai = SmileSVI(0.01, 0.1, -0.4, 0.05, 0.15, 100 * math.exp(0.01), 0.03, 0.5, 0.0)
    ajuste = calibrer_svi(K, vrai.vol(K), **MARCHE)
    assert ajuste.vol(K) == pytest.approx(vrai.vol(K), abs=1e-5)


def test_vol_plate():
    plat = calibrer_svi(K, np.full(K.size, 0.2), **MARCHE)
    assert plat.vol(K) == pytest.approx(0.2, abs=1e-5)
    avec, sans = plat.digitale_call(95)
    assert avec == pytest.approx(sans, abs=1e-4)


def test_densite_redonne_forward_et_prix(smile):
    x = np.linspace(5, 400, 20_001)
    d = smile.densite(x)
    assert np.trapezoid(d, x) == pytest.approx(1.0, abs=1e-5)
    assert np.trapezoid(d * x, x) == pytest.approx(smile.F, abs=1e-3)
    call = math.exp(-0.015) * np.trapezoid(d * np.maximum(x - 110, 0), x)
    assert call == pytest.approx(
        prix_bsm(100, 110, 0.03, 0.01, float(smile.vol(110)), 0.5), abs=1e-4
    )


def test_digitale_est_la_pente_du_call(smile):
    def call(k):
        return prix_bsm(100, k, 0.03, 0.01, float(smile.vol(k)), 0.5)

    assert smile.digitale_call(95)[0] == pytest.approx(
        -(call(95.01) - call(94.99)) / 0.02, abs=1e-6
    )


def test_arbitrage_detecte(smile):
    x = np.linspace(50, 170, 200)
    assert smile.g(x).min() > 0
    pointu = SmileSVI(0.001, 1.0, 0.0, 0.0, 0.001, 100.0, 0.0, 1.0, 0.0)
    assert pointu.g(x).min() < 0


@pytest.mark.parametrize(
    ("strikes", "vols"),
    [(K[:3], VOLS[:3]), (K, -VOLS), (np.full(9, 100.0), VOLS), (K, np.full(9, np.nan))],
)
def test_cotations_invalides(strikes, vols):
    with pytest.raises(ValueError):
        calibrer_svi(strikes, vols, **MARCHE)
