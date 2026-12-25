"""Américaine spectrale : valeurs publiées, arbre, symétries et cas limites."""

import numpy as np
import pytest

from pricer import americaine_crr_controle, americaine_reference, americaine_spectrale, prix_bsm
from pricer.spectral import FrontiereNonConvergee

ATM = (100, 100, 0.05, 0.05, 0.25, 1.0)


def test_prime_publiee():
    """Andersen, Lake et Offengenden (2016) : prime du put = 0,106952702747."""
    assert americaine_spectrale(*ATM, "put").prime == pytest.approx(0.106952702747, abs=1e-7)


@pytest.mark.parametrize(
    "marche",
    [
        (40, 40, 0.06, 0.0, 0.2, 1.0),
        (100, 120, 0.05, 0.02, 0.3, 2.0),
        (100, 90, 0.02, 0.08, 0.4, 0.5),
        (100, 130, 0.08, -0.02, 0.25, 3.0),
    ],
)
def test_accord_avec_l_arbre(marche):
    arbre = americaine_crr_controle(*marche, n_pas=3_000)
    assert americaine_spectrale(*marche, "put").prix == pytest.approx(arbre.cv_put, abs=2e-3)
    assert americaine_spectrale(*marche, "call").prix == pytest.approx(arbre.cv_call, abs=2e-3)


def test_symetrie_call_put():
    call = americaine_spectrale(100, 110, 0.03, 0.07, 0.3, 1.5, "call").prix
    assert call == pytest.approx(americaine_spectrale(110, 100, 0.07, 0.03, 0.3, 1.5).prix)


def test_call_sans_dividende_vaut_l_europeenne():
    marche = (100, 95, 0.05, 0.0, 0.2, 1.0)
    res = americaine_spectrale(*marche, "call")
    assert res.prix == prix_bsm(*marche, "call")
    assert np.isnan(res.frontiere).all()


def test_exercice_immediat_sous_la_frontiere():
    assert americaine_spectrale(50, 100, 0.08, 0.0, 0.2, 1.0).prix == 50.0


def test_frontiere_croissante_jusqu_au_strike():
    res = americaine_spectrale(40, 40, 0.06, 0.0, 0.2, 1.0)
    assert np.all(np.diff(res.frontiere) > 0)
    assert res.frontiere[-1] == pytest.approx(40.0)


def test_robustesse():
    """Paramètres extrêmes : le prix reste entre l'européenne (ou l'intrinsèque) et K."""
    rng = np.random.default_rng(0)
    for _ in range(300):
        marche = (
            100.0,
            rng.uniform(20, 300),
            rng.uniform(0.0005, 0.3),
            rng.uniform(0.0, 0.3),
            rng.uniform(0.03, 2.0),
            rng.uniform(0.01, 30.0),
        )
        _, put, _ = americaine_reference(*marche)
        plancher = max(prix_bsm(*marche, "put"), marche[1] - 100.0)
        assert plancher - 1e-9 <= put <= marche[1]


def test_deux_frontieres_renvoie_a_l_arbre():
    marche = (100, 100, -0.01, -0.03, 0.2, 1.0)
    with pytest.raises(FrontiereNonConvergee):
        americaine_spectrale(*marche)
    assert americaine_reference(*marche)[2] is None


def test_bermudeenne_du_cas_longstaff_schwartz():
    """Référence de l'article (différences finies, 50 dates par an) : 4,478."""
    bermude = americaine_crr_controle(36, 40, 0.06, 0.0, 0.2, 1.0, n_dates=50)
    assert bermude.cv_put == pytest.approx(4.478, abs=5e-4)
    assert bermude.cv_put < americaine_spectrale(36, 40, 0.06, 0.0, 0.2, 1.0).prix
