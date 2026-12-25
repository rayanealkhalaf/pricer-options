"""Onglet « Asiatiques » : moyenne arithmétique, contrôle par la géométrique."""

from __future__ import annotations

import numpy as np
import streamlit as st

from interface.commun import (
    COULEURS_MC,
    NOMS_METHODES,
    afficher_tableau,
    calcul_asiatique,
    constante,
    milliers,
    nombre,
    saisie_marche,
    tableau_mc,
)
from interface.design import kpis, section, titre_graphique
from interface.graphiques import AMBRE, PRIMAIRE, TEXTE, afficher, courbes
from pricer.monte_carlo import simuler_trajectoires


def parametres() -> dict:
    return {
        "marche": saisie_marche("as"),
        "n_fixings": int(nombre("Fixings M", "as_m", 12, 1, 1_000, 1)),
        "n_sim": int(nombre("Simulations N", "as_n", 50_000, 1_000, 1_000_000, 10_000)),
    }


def afficher_onglet(
    marche: dict, n_fixings: int, n_sim: int, graine: int | None, generateur: str
) -> None:
    res = calcul_asiatique(
        **marche, n_fixings=n_fixings, n_sim=n_sim, graine=graine, generateur=generateur
    )
    d = res.diagnostics
    kpis(
        [
            (
                "Arithmétique · call",
                f"{res.estimations['call']['controle'].prix:.6f}",
                "",
                True,
            ),
            ("Arithmétique · put", f"{res.estimations['put']['controle'].prix:.6f}"),
            ("Géométrique exacte · call", f"{res.references['geo_call']:.6f}"),
            ("Géométrique exacte · put", f"{res.references['geo_put']:.6f}"),
        ]
    )

    section("01", "Moyenne arithmétique")
    afficher_tableau(tableau_mc(res, {"call": "Call", "put": "Put"}))
    section("02", "Contrôle : moyenne géométrique")
    afficher_tableau(
        tableau_mc(res, {"geo_call": "Call géométrique", "geo_put": "Put géométrique"})
    )
    kpis(
        [
            ("Corrélation arithm. / géom.", f"{d['corr_call']:.5f}"),
            ("Gain de variance · call", f"× {milliers(d['gain_cv_call'])}"),
            ("Gain de variance · put", f"× {milliers(d['gain_cv_put'])}"),
            ("BSM européen · call", f"{d['bsm_call']:.6f}"),
        ]
    )

    g1, g2 = st.columns(2)
    with g1:
        titre_graphique("Trajectoire et moyenne des fixings")
        par_fixing = max(1, min(round(marche["T"] / n_fixings * 252), 1_000 // n_fixings))
        temps = np.linspace(0, marche["T"], par_fixing * n_fixings + 1)
        chemin = simuler_trajectoires(
            *(marche[c] for c in ("S", "r", "q", "vol")), temps, 1, graine, generateur
        )[0]
        fixings = chemin[par_fixing::par_fixing]
        moyenne = np.cumsum(fixings) / np.arange(1, n_fixings + 1)
        afficher(
            courbes(
                {
                    "S(t)": (temps, chemin),
                    "Moyenne des fixings": (temps[par_fixing::par_fixing], moyenne),
                    "Strike K": constante(temps[[0, -1]], marche["K"]),
                },
                titre_x="Temps (années)",
                titre_y="Cours",
                couleurs=[PRIMAIRE, AMBRE, TEXTE],
                pointilles=["Strike K"],
                escalier=["Moyenne des fixings"],
                format_y=".2f",
            )
        )
    with g2:
        titre_graphique("Erreur standard selon N")
        tailles = [1_000, 2_000, 5_000, 10_000, 20_000]
        resultats = [
            calcul_asiatique(
                **marche, n_fixings=n_fixings, n_sim=n, graine=graine or 42, generateur=generateur
            ).estimations["call"]
            for n in tailles
        ]
        afficher(
            courbes(
                {NOMS_METHODES[m]: (tailles, [r[m].se for r in resultats]) for m in COULEURS_MC},
                titre_x="Nombre de simulations N",
                titre_y="SE du call",
                couleurs=list(COULEURS_MC.values()),
                log_x=True,
                log_y=True,
                points=True,
                format_y=".2e",
            )
        )
