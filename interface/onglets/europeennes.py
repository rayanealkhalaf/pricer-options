"""Onglet « Européennes » : BSM, grecques, volatilité implicite, Monte-Carlo."""

from __future__ import annotations

import numpy as np
import streamlit as st

from interface.commun import (
    COULEURS_MC,
    FORMAT_6,
    NOMS_METHODES,
    afficher_tableau,
    calcul_convergence_eu,
    calcul_mc_eu,
    constante,
    nombre,
    saisie_marche,
    tableau_mc,
    trajectoires,
)
from interface.design import badge_z, kpis, section, titre_graphique
from interface.graphiques import AMBRE, PRIMAIRE, TEXTE, VERT, afficher, courbes, faisceau, regles_v
from pricer.bsm import parite_call_put, prix_bsm, volatilite_implicite
from pricer.greeks import grecques_bsm


def parametres() -> dict:
    marche = saisie_marche("eu", vol_min=0.0)
    n = nombre("Simulations N", "eu_n", 100_000, 1_000, 2_000_000, 10_000)
    return {"marche": marche, "n_sim": int(n)}


def afficher_onglet(marche: dict, n_sim: int, graine: int | None, generateur: str) -> None:
    bsm_c, bsm_p = prix_bsm(**marche, option="call"), prix_bsm(**marche, option="put")
    res = calcul_mc_eu(**marche, n_sim=n_sim, graine=graine, generateur=generateur)
    cv_c = res.estimations["call"]["controle"]
    kpis(
        [
            ("Call · Black-Scholes-Merton", f"{bsm_c:.6f}", "", True),
            ("Put · Black-Scholes-Merton", f"{bsm_p:.6f}"),
            ("Call · Monte-Carlo contrôlé", f"{cv_c.prix:.6f}", badge_z(cv_c.z_score(bsm_c))),
            ("Parité call-put", f"{parite_call_put(**marche):.1e}"),
        ]
    )

    section("01", "Grecques")
    if marche["vol"] > 0:
        gc, gp = (grecques_bsm(**marche, option=o).en_dict() for o in ("call", "put"))
        noms = {
            "delta": "Delta",
            "gamma": "Gamma",
            "vega": "Vega (+1 pt de vol)",
            "theta": "Theta (par jour)",
            "rho": "Rho (+1 pt de taux)",
        }
        st.dataframe(
            [{"Grecque": nom, "Call": gc[cle], "Put": gp[cle]} for cle, nom in noms.items()],
            column_config={"Call": FORMAT_6, "Put": FORMAT_6},
            hide_index=True,
        )
    else:
        st.info("Grecques non définies pour σ = 0.", icon=":material/info:")

    section("02", "Volatilité implicite")
    volatilite(marche, bsm_c, bsm_p)

    section("03", "Monte-Carlo")
    afficher_tableau(tableau_mc(res, {"call": "Call", "put": "Put"}))
    d = res.diagnostics
    kpis(
        [
            ("β* call / put", f"{d['beta_call']:.4f} / {d['beta_put']:.4f}"),
            ("Corrélation avec S_T", f"{d['corr_call']:.3f} / {d['corr_put']:.3f}"),
            ("Gain de variance · contrôle", f"× {d['gain_cv_call']:.2f}"),
            ("Efficacité · antithétique", f"× {d['efficacite_av_call']:.2f}"),
        ]
    )
    g1, g2 = st.columns(2)
    with g1:
        titre_graphique("Trajectoires simulées")
        temps, chemins = trajectoires(
            *(marche[c] for c in ("S", "r", "q", "vol", "T")), 25, graine, generateur
        )
        afficher(faisceau(temps, chemins, regles=[(marche["K"], "Strike K", TEXTE)]))
    with g2:
        titre_graphique("Convergence du call")
        convergence(marche, bsm_c, graine or 42, generateur)


@st.fragment
def volatilite(marche: dict, bsm_c: float, bsm_p: float) -> None:
    """Bloc autonome : changer le prix coté ne recalcule que ce bloc."""
    c_opt, c_prix = st.columns([1, 2])
    option = c_opt.segmented_control(
        "Option cotée", ["call", "put"], default="call", format_func=str.capitalize, key="iv_option"
    )
    option = option or "call"
    prix_marche = c_prix.number_input(
        "Prix de marché observé",
        0.0001,
        1e6,
        max(round((bsm_c if option == "call" else bsm_p) * 1.08, 2), 0.01),
        step=0.05,
        key=f"iv_prix_{option}",
        help="Par défaut : 8 % au-dessus du prix BSM.",
    )
    sans_vol = {k: v for k, v in marche.items() if k != "vol"}
    try:
        sigma = volatilite_implicite(prix_marche, **sans_vol, option=option)
    except ValueError as e:
        st.warning(str(e), icon=":material/warning:")
        return
    kpis(
        [
            ("Volatilité implicite", f"{sigma:.4%}", "", True),
            ("Écart avec σ saisie", f"{(sigma - marche['vol']) * 100:+.2f} pts"),
            (
                "Vega au σ implicite",
                f"{grecques_bsm(**sans_vol, vol=sigma, option=option).vega:.4f}",
            ),
            (
                "Contrôle",
                f"{prix_bsm(**sans_vol, vol=sigma, option=option) - prix_marche:.1e}",
            ),
        ]
    )
    grille = np.linspace(0.01, max(1.0, 1.5 * sigma), 120)
    afficher(
        courbes(
            {
                f"Prix BSM du {option}": (
                    grille * 100,
                    [prix_bsm(**sans_vol, vol=v, option=option) for v in grille],
                ),
                "Prix observé": constante(grille[[0, -1]] * 100, prix_marche),
            },
            titre_x="Volatilité σ (%)",
            titre_y="Prix",
            couleurs=[PRIMAIRE, AMBRE],
            pointilles=["Prix observé"],
            couches=[regles_v([sigma * 100], VERT)],
            hauteur=260,
        )
    )


def convergence(marche: dict, exact: float, graine: int, generateur: str) -> None:
    tailles = [1_000, 2_000, 5_000, 10_000, 20_000, 50_000, 100_000, 200_000]
    conv = calcul_convergence_eu(
        **marche, tailles=tailles, option="call", graine=graine, generateur=generateur
    )
    series, bandes = {}, {}
    for m in COULEURS_MC:
        prix, marge = conv[f"prix_{m}"], 1.96 * conv[f"se_{m}"]
        series[NOMS_METHODES[m]] = (conv["n"], prix)
        bandes[NOMS_METHODES[m]] = (conv["n"], prix - marge, prix + marge)
    series["BSM (exact)"] = constante(conv["n"], exact)
    afficher(
        courbes(
            series,
            titre_x="Nombre de simulations N",
            titre_y="Prix du call",
            couleurs=[*COULEURS_MC.values(), TEXTE],
            pointilles=["BSM (exact)"],
            log_x=True,
            points=True,
            bandes=bandes,
        )
    )
