"""Onglet « Américaines » : méthode spectrale, arbre CRR, Longstaff-Schwartz."""

from __future__ import annotations

import numpy as np
import streamlit as st

from interface.commun import (
    FORMAT_6,
    calcul_arbre,
    calcul_lsm,
    calcul_reference_am,
    constante,
    en_cache,
    nombre,
    saisie_marche,
)
from interface.design import badge_z, kpis, section, titre_graphique
from interface.graphiques import AMBRE, CYAN, PRIMAIRE, TEXTE, afficher, courbes
from pricer.trees import arbre_crr


def parametres() -> dict:
    return {
        "marche": saisie_marche("am", S=40.0, K=40.0, r=6.0, q=0.0),
        "n_arbre": int(nombre("Pas de l'arbre", "am_pas", 1_000, 50, 5_000, 50)),
        "n_lsm": int(nombre("Simulations LSM", "am_n", 20_000, 1_000, 200_000, 1_000)),
        "n_dates": int(nombre("Dates d'exercice LSM", "am_dates", 50, 10, 500, 5)),
    }


@en_cache
def convergence_arbre(S, K, r, q, vol, T, pas):
    """Put (américain, européen) pour chaque nombre de pas de l'arbre."""
    arbres = [arbre_crr(S, K, r, q, vol, T, n_pas=n) for n in pas]
    return np.array([a.amer_put for a in arbres]), np.array([a.euro_put for a in arbres])


def afficher_onglet(
    marche: dict, n_arbre: int, n_lsm: int, n_dates: int, graine: int | None, generateur: str
) -> None:
    call, put, spectral = calcul_reference_am(**marche)
    arbre = calcul_arbre(**marche, n_pas=n_arbre)
    # LSM n'exerce qu'à n_dates dates : sa référence est la bermudéenne, pas l'américaine.
    bermude = calcul_arbre(**marche, n_pas=1_000, n_dates=n_dates)
    reglages = {"n_sim": n_lsm, "n_dates": n_dates, "generateur": generateur}
    lsm_c = calcul_lsm(**marche, option="call", graine=graine, **reglages)
    # Même graine que le call : le put est évalué sur les mêmes chemins (comme le VBA).
    lsm_p = calcul_lsm(**marche, option="put", graine=lsm_c.graine, **reglages)
    nom_ref = "spectral" if spectral else "CRR + contrôle"
    kpis(
        [
            (f"Put américain · {nom_ref}", f"{put:.6f}", "", True),
            (f"Call américain · {nom_ref}", f"{call:.6f}"),
            ("Prime d'exercice anticipé · put", f"{put - arbre.bsm_put:.6f}"),
            (
                "Put · Longstaff-Schwartz",
                f"{lsm_p.prix:.6f}",
                badge_z(lsm_p.z_score(bermude.cv_put)),
            ),
        ]
    )

    section("01", "Prix")
    lignes = [
        ("Européenne · BSM", arbre.bsm_call, arbre.bsm_put),
        (f"Américaine · {nom_ref}", call, put),
        ("Américaine · arbre CRR", arbre.arbre.amer_call, arbre.arbre.amer_put),
        ("Américaine · CRR + variable de contrôle", arbre.cv_call, arbre.cv_put),
        (f"Bermudéenne · CRR, {n_dates} dates", bermude.cv_call, bermude.cv_put),
        (f"Bermudéenne · Longstaff-Schwartz, {n_dates} dates", lsm_c.prix, lsm_p.prix),
        ("  Erreur standard LSM", lsm_c.se, lsm_p.se),
    ]
    st.dataframe(
        [{"Méthode": m, "Call": c, "Put": p} for m, c, p in lignes],
        column_config={"Call": FORMAT_6, "Put": FORMAT_6},
        hide_index=True,
    )

    g1, g2 = st.columns(2)
    with g1:
        titre_graphique("Frontière d'exercice du put")
        series = {"Longstaff-Schwartz": (lsm_p.temps, lsm_p.frontiere)}
        couleurs = [CYAN]
        if spectral and np.isfinite(spectral.frontiere).all():
            series["Spectral"] = (spectral.temps, spectral.frontiere)
            couleurs.append(PRIMAIRE)
        series["Strike K"] = constante(np.array([0.0, marche["T"]]), marche["K"])
        afficher(
            courbes(
                series,
                titre_x="Temps (années)",
                titre_y="Exercer sous ce cours",
                couleurs=[*couleurs, TEXTE],
                pointilles=["Strike K"],
                format_y=".3f",
            )
        )
    with g2:
        titre_graphique("Convergence de l'arbre")
        pas = (50, 75, 100, 150, 200, 300, 400, 600, 800)
        amer, euro = convergence_arbre(**marche, pas=pas)
        afficher(
            courbes(
                {
                    "Arbre CRR": (pas, amer),
                    "CRR + contrôle": (pas, amer + arbre.bsm_put - euro),
                    nom_ref.capitalize(): constante(pas, put),
                },
                titre_x="Nombre de pas",
                titre_y="Prix du put",
                couleurs=[CYAN, AMBRE, PRIMAIRE],
                pointilles=[nom_ref.capitalize()],
                points=True,
            )
        )
