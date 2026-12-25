"""Tests de l'interface Streamlit : chaque onglet se charge sans erreur."""

from pathlib import Path

import pytest

AppTest = pytest.importorskip("streamlit.testing.v1").AppTest
APP = str(Path(__file__).resolve().parents[1] / "app.py")
ONGLETS = [
    "europeennes",
    "americaines",
    "asiatiques",
    "barrieres",
    "strategies",
    "couverture",
    "smile",
]


def lancer(**url):
    app = AppTest.from_file(APP, default_timeout=60)
    for cle, valeur in url.items():
        app.query_params[cle] = valeur
    app.run()
    return app


def sans_erreur(app) -> bool:
    return not app.exception and not app.error


@pytest.mark.parametrize("onglet", ONGLETS)
def test_chaque_onglet_se_charge(onglet):
    app = lancer(onglet=onglet)
    assert sans_erreur(app)
    assert len(app.tabs) == len(ONGLETS)
    # Seul l'onglet affiché est calculé.
    assert sum(bool(t.children) for t in app.tabs) == 1


def test_onglet_inconnu_dans_l_url():
    assert sans_erreur(lancer(onglet="inexistant"))


def test_parametres_dans_l_url():
    app = lancer(onglet="americaines", am_S="36.0")
    assert app.number_input(key="am_S").value == 36.0


def test_option_tres_en_dehors_de_la_monnaie():
    """K = 200 et σ = 5 % : prix BSM ≈ 0, le champ « prix de marché » ne doit pas planter."""
    app = lancer()
    app.number_input(key="eu_K").set_value(200.0)
    app.number_input(key="eu_v").set_value(5.0)
    app.run()
    assert sans_erreur(app)


@pytest.mark.parametrize("mode", ["continue", "discrete"])
def test_barriere_haute(mode):
    assert sans_erreur(lancer(onglet="barrieres", ba_H="120.0", ba_mode=mode, ba_option="Put"))


def test_taux_nul_et_deux_frontieres():
    assert sans_erreur(lancer(onglet="americaines", am_r="0.0"))
    assert sans_erreur(lancer(onglet="americaines", am_r="-1.0", am_q="-3.0"))


def test_strategie_personnalisee():
    assert sans_erreur(lancer(onglet="strategies", st_nom="Personnalisée"))


@pytest.mark.parametrize("url", [{}, {"eu_K": "120.0"}])
def test_reinitialisation_des_parametres(url):
    """Même un réglage venu du lien revient à sa valeur de départ."""
    app = lancer(**url)
    app.number_input(key="eu_K").set_value(130.0)
    app.run()
    app.button(key="reinitialiser").click()
    app.run()
    assert app.number_input(key="eu_K").value == 100.0
    assert sans_erreur(app) and not app.warning


def test_reinitialisation_des_curseurs():
    app = lancer(onglet="couverture", cv_ecart="-4", cv_freq="Mensuelle", cv_option="Put")
    app.button(key="reinitialiser").click()
    app.run()
    assert app.slider(key="cv_ecart").value == 0
    assert app.select_slider(key="cv_freq").value == "Hebdomadaire"
    assert sans_erreur(app) and not app.warning
