"""Couverture en delta : moyenne nulle, loi en 1/√n, effet de la volatilité et des frais."""

import math

import pytest

from pricer import prix_bsm, simuler_couverture

MARCHE = (100, 105, 0.05, 0.03, 0.2, 1.0)


@pytest.mark.parametrize("n", [12, 52])
def test_moyenne_nulle_et_ecart_type_theorique(n):
    res = simuler_couverture(*MARCHE, n_reequilibrages=n, n_sim=20_000, graine=1)
    assert abs(res.moyenne) < 4 * res.ecart_type / math.sqrt(20_000)
    assert res.ecart_type == pytest.approx(res.ecart_type_theorique, rel=0.06)


def test_call_et_put_ont_le_meme_risque():
    """Parité call-put : les deux portefeuilles couverts sont identiques."""
    call, put = (
        simuler_couverture(*MARCHE, option=o, n_sim=1_000, graine=3) for o in ("call", "put")
    )
    assert call.pnl == pytest.approx(put.pnl, abs=1e-9)


def test_vendre_la_volatilite_trop_chere_rapporte():
    marche = (100, 100, 0.0, 0.0, 0.25, 1.0)
    res = simuler_couverture(*marche, vol_realisee=0.20, n_reequilibrages=252, graine=1)
    attendu = prix_bsm(*marche) - prix_bsm(100, 100, 0.0, 0.0, 0.20, 1.0)
    assert res.moyenne == pytest.approx(attendu, abs=0.05)


def test_frais_reduisent_le_pnl_du_montant_des_frais():
    sans = simuler_couverture(*MARCHE, n_sim=1_000, graine=2)
    avec = simuler_couverture(*MARCHE, frais=0.001, n_sim=1_000, graine=2)
    assert avec.frais_moyens > 0
    assert sans.moyenne - avec.moyenne == pytest.approx(avec.frais_moyens)


def test_es_au_moins_egal_a_la_var():
    res = simuler_couverture(*MARCHE, n_sim=2_000, graine=2)
    assert res.es() >= res.var() > 0


def test_frais_hors_bornes():
    with pytest.raises(ValueError, match="frais"):
        simuler_couverture(*MARCHE, frais=0.5)
