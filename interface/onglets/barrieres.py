"""Onglet « Barrières » : formules de Reiner-Rubinstein et Monte-Carlo."""

from __future__ import annotations

import numpy as np
import streamlit as st

from interface.commun import (
    afficher_tableau,
    calcul_barriere,
    calcul_discrete,
    constante,
    lie,
    nombre,
    saisie_marche,
    statut,
    trajectoires,
)
from interface.design import badge_z, kpis, section, titre_graphique
from interface.graphiques import AMBRE, PRIMAIRE, ROSE, TEXTE, afficher, courbes, faisceau
from pricer.barrier import (
    NOMS_BARRIERE,
    TYPES_BARRIERE,
    barriere_ajustee_bgk,
    parites_barriere,
    prix_barriere,
    prix_barrieres,
)

MODES = {"continue": "Continue", "discrete": "Discrète"}


def parametres() -> dict:
    marche = saisie_marche("ba", vol=25.0)
    H = nombre("Barrière H", "ba_H", 90.0, 0.01, 1e6, 1.0)
    option = st.segmented_control(
        "Option", ["Call", "Put"], default="Call", required=True, **lie("ba_option", "Call")
    )
    mode = st.segmented_control(
        "Surveillance",
        list(MODES),
        default="continue",
        format_func=MODES.get,
        required=True,
        **lie("ba_mode", "continue"),
    )
    # Pont brownien : exact quel que soit le nombre de pas, donc un seul suffit.
    n_pas = 1
    if mode == "discrete":
        n_pas = int(nombre("Dates de surveillance", "ba_pas", 252, 1, 10_000, 1))
    n_sim = int(nombre("Paires antithétiques N", "ba_n", 50_000, 1_000, 1_000_000, 10_000))
    return {
        "marche": marche,
        "H": H,
        "option": option,
        "mode": mode,
        "n_pas": n_pas,
        "n_sim": n_sim,
    }


def afficher_onglet(
    marche: dict,
    H: float,
    option: str,
    mode: str,
    n_pas: int,
    n_sim: int,
    graine: int | None,
    generateur: str,
) -> None:
    fermees = prix_barrieres(**marche, H=H)
    res = calcul_barriere(
        **marche,
        H=H,
        n_pas=n_pas,
        surveillance=mode,
        n_sim=n_sim,
        graine=graine,
        generateur=generateur,
    )
    sens = "D" if marche["S"] > H else "U"
    sortante, entrante = f"{sens}O{option[0]}", f"{sens}I{option[0]}"
    cartes = []
    for code in (sortante, entrante):
        est = res.estimations[code][mode]
        # La formule suppose une surveillance continue : pas de test en mode discret.
        z = badge_z(est.z_score(fermees[code])) if mode == "continue" else ""
        cartes.append(
            (f"{NOMS_BARRIERE[code]} · formule", f"{fermees[code]:.6f}", "", code == sortante)
        )
        cartes.append((f"{NOMS_BARRIERE[code]} · MC", f"{est.prix:.6f}", z))
    kpis(cartes)

    section("01", "Les huit barrières")
    lignes = []
    for code in TYPES_BARRIERE:
        est = res.estimations[code][mode]
        ligne = {
            "Type": NOMS_BARRIERE[code],
            "Formule fermée": fermees[code],
            "Prix MC": est.prix,
            "SE": est.se,
            "IC 95 % bas": est.ic_bas,
            "IC 95 % haut": est.ic_haut,
        }
        if mode == "continue":
            z = est.z_score(fermees[code])
            ligne |= {"z-score": z, "Test": statut(z)}
        else:
            ligne["Formule + BGK"] = res.diagnostics.get(f"bgk_{code}", fermees[code])
        lignes.append(ligne)
    afficher_tableau(lignes)

    section("02", "Parité In + Out − vanille")
    par_f = parites_barriere(fermees)
    par_mc = parites_barriere({c: res.estimations[c][mode].prix for c in fermees})
    exposant = st.column_config.NumberColumn(format="%.2e")
    st.dataframe(
        [{"Famille": f, "Formule fermée": par_f[f], "Monte-Carlo": par_mc[f]} for f in par_f],
        hide_index=True,
        column_config={"Formule fermée": exposant, "Monte-Carlo": exposant},
    )

    g1, g2 = st.columns(2)
    with g1:
        titre_graphique("Trajectoires et barrière")
        temps, chemins = trajectoires(
            *(marche[c] for c in ("S", "r", "q", "vol", "T")), 15, graine, generateur
        )
        afficher(
            faisceau(
                temps,
                chemins,
                touche=(chemins <= H) if sens == "D" else (chemins >= H),
                regles=[(H, f"Barrière H = {H:g}", ROSE), (marche["K"], "Strike K", TEXTE)],
            )
        )
    with g2:
        titre_graphique(f"{NOMS_BARRIERE[sortante]} selon la fréquence de surveillance")
        pas = (4, 12, 36, 84, 252)
        prix, se = calcul_discrete(
            **marche,
            H=H,
            type_barriere=sortante,
            pas=pas,
            graine=graine or 42,
            generateur=generateur,
        )
        bgk = [
            prix_barriere(
                **marche,
                H=barriere_ajustee_bgk(H, marche["S"], marche["vol"], marche["T"], m),
                type_barriere=sortante,
            )
            for m in pas
        ]
        afficher(
            courbes(
                {
                    "MC discret": (pas, prix),
                    "Formule + correction BGK": (pas, bgk),
                    "Formule (continue)": constante(np.array(pas), fermees[sortante]),
                },
                titre_x="Dates de surveillance",
                titre_y="Prix",
                couleurs=[PRIMAIRE, AMBRE, TEXTE],
                pointilles=["Formule + correction BGK", "Formule (continue)"],
                log_x=True,
                points=True,
                barres={"MC discret": (pas, prix - 1.96 * se, prix + 1.96 * se)},
            )
        )
