"""Onglet « Couverture » : P&L d'une option vendue et couverte en delta."""

from __future__ import annotations

import math

import numpy as np
import streamlit as st

from interface.commun import calcul_couverture, lie, nombre, saisie_marche
from interface.design import kpis, titre_graphique
from interface.graphiques import AMBRE, CYAN, PRIMAIRE, TEXTE, afficher, courbes, histogramme
from pricer.bsm import prix_bsm

FREQUENCES = {
    "Trimestrielle": 4,
    "Mensuelle": 12,
    "Hebdomadaire": 52,
    "Quotidienne": 252,
}


def parametres() -> dict:
    marche = saisie_marche("cv", q=0.0)
    option = st.segmented_control(
        "Option vendue", ["Call", "Put"], default="Call", required=True, **lie("cv_option", "Call")
    )
    n_sim = nombre("Trajectoires", "cv_n", 5_000, 1_000, 20_000, 1_000)
    return {"marche": marche, "option": option.lower(), "n_sim": int(n_sim)}


@st.fragment
def afficher_onglet(
    marche: dict, option: str, n_sim: int, graine: int | None, generateur: str
) -> None:
    c1, c2, c3 = st.columns(3)
    ecart = c1.slider(
        "Volatilité réalisée − implicite (pts)",
        -15,
        15,
        0,
        help="Le vendeur gagne si le marché bouge moins que la volatilité vendue.",
        **lie("cv_ecart", 0),
    )
    frequence = c2.select_slider(
        "Rééquilibrage du delta", list(FREQUENCES), "Hebdomadaire", **lie("cv_freq", "Hebdomadaire")
    )
    frais = c3.slider("Frais de transaction (pb)", 0, 50, 0, **lie("cv_frais", 0))

    vol_r = max(marche["vol"] + ecart / 100, 0.01)
    n = nombre_dates(FREQUENCES[frequence], marche["T"])
    commun = {
        **marche,
        "vol_realisee": vol_r,
        "option": option,
        "graine": graine or 42,
        "generateur": generateur,
    }
    res = calcul_couverture(**commun, n_reequilibrages=n, frais=frais / 1e4, n_sim=n_sim)
    # Gain attendu : écart de prix entre volatilité vendue et réalisée, capitalisé, moins les frais.
    vendu = res.prime - prix_bsm(**{**marche, "vol": vol_r}, option=option)
    attendu = vendu * math.exp(marche["r"] * marche["T"]) - res.frais_moyens
    kpis(
        [
            ("P&L moyen", f"{res.moyenne:+.3f} €", f"théorie {attendu:+.3f} €", True),
            (
                "Écart-type",
                f"{res.ecart_type:.3f} €",
                f"{res.ecart_type / res.prime:.0%} de la prime",
            ),
            ("VaR 95 %", f"{res.var():.3f} €"),
            ("Expected shortfall 95 %", f"{res.es():.3f} €"),
        ]
    )

    g1, g2 = st.columns(2)
    with g1:
        titre_graphique("Distribution du P&L du vendeur")
        afficher(
            histogramme(
                res.pnl,
                titre_x="P&L à l'échéance (€)",
                reperes=[(-res.var(), "VaR 95 %", AMBRE), (res.moyenne, "Moyenne", TEXTE)],
            )
        )
    with g2:
        titre_graphique("Risque selon la fréquence de couverture")
        dates = sorted({nombre_dates(f, marche["T"]) for f in (2, 4, 12, 26, 52, 126, 252)})
        points = [
            calcul_couverture(**commun, n_reequilibrages=d, frais=frais / 1e4, n_sim=2_000)
            for d in dates
        ]
        afficher(
            courbes(
                {
                    "Simulé": (dates, [p.ecart_type for p in points]),
                    "Théorie en 1/√n": (dates, [p.ecart_type_theorique for p in points]),
                    "Frais moyens": (dates, [p.frais_moyens for p in points]),
                }
                if frais
                else {
                    "Simulé": (dates, [p.ecart_type for p in points]),
                    "Théorie en 1/√n": (dates, [p.ecart_type_theorique for p in points]),
                },
                titre_x="Nombre de rééquilibrages",
                titre_y="Écart-type du P&L (€)" if not frais else "€",
                couleurs=[PRIMAIRE, TEXTE, CYAN],
                pointilles=["Théorie en 1/√n"],
                log_x=True,
                log_y=True,
                points=True,
                format_y=".3f",
            )
        )


def nombre_dates(par_an: int, T: float) -> int:
    """Rééquilibrages sur la vie de l'option (au moins 1, plafonné pour rester rapide)."""
    return int(np.clip(round(par_an * T), 1, 1_000))
