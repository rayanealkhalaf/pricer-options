"""Onglet « Stratégies » : position, scénario, carte de risque, comparatif."""

from __future__ import annotations

import math

import numpy as np
import streamlit as st

from interface.commun import AIDE, FORMAT_4, cle_tableau, euros, lie, nombre
from interface.design import kpis, section, titre_graphique
from interface.graphiques import (
    AMBRE,
    DISCRET,
    PRIMAIRE,
    TEXTE,
    afficher,
    carte_risque,
    contributions,
    courbes,
    regle_h,
    regles_v,
)
from pricer.strategies import (
    PERSONNALISEE,
    STRATEGIES,
    Jambe,
    analyser_position,
    carte_pnl,
    jambes_strategie,
    lecture_grecques,
    profils,
    scenario_pnl,
    tableau_comparatif,
)

JAMBES_DEFAUT = [
    {"Option": "Put", "Sens": "Achat", "Quantité": 1.0, "Strike": 90.0},
    {"Option": "Put", "Sens": "Vente", "Quantité": 1.0, "Strike": 95.0},
    {"Option": "Call", "Sens": "Vente", "Quantité": 1.0, "Strike": 105.0},
    {"Option": "Call", "Sens": "Achat", "Quantité": 1.0, "Strike": 110.0},
]


def parametres() -> dict:
    noms = [*STRATEGIES, PERSONNALISEE]
    nom = st.selectbox("Stratégie", noms, index=8, **lie("st_nom", noms[8]))
    g, d = st.columns(2)
    with g:
        S = nombre("Spot S", "st_S", 100.0, 0.01, 1e6, 1.0, AIDE["S"])
        r = nombre("Taux r (%)", "st_r", 5.0, -20.0, 50.0, 0.25, AIDE["r"])
        vol = nombre("Volatilité σ (%)", "st_v", 20.0, 1.0, 300.0, 1.0, AIDE["vol"])
        k0 = nombre("Strike central K0", "st_k0", 100.0, 0.01, 1e6, 1.0)
    with d:
        jours = nombre("Maturité (jours)", "st_j", 100, 1, 18_250, 1)
        q = nombre("Dividende q (%)", "st_q", 0.0, -20.0, 50.0, 0.25, AIDE["q"])
        dk = nombre("Écart ΔK", "st_dk", 10.0, 0.0, 1e6, 1.0)
    return {
        "nom": nom,
        "marche": {"S": S, "r": r / 100, "q": q / 100, "vol": vol / 100, "jours": jours},
        "k0": k0,
        "delta_k": dk,
    }


def saisie_jambes() -> list[Jambe]:
    lignes = st.data_editor(
        JAMBES_DEFAUT,
        column_config={
            "Option": st.column_config.SelectboxColumn(options=["Call", "Put"], required=True),
            "Sens": st.column_config.SelectboxColumn(options=["Achat", "Vente"], required=True),
            "Quantité": st.column_config.NumberColumn(min_value=0.0, step=1.0, required=True),
            "Strike": st.column_config.NumberColumn(min_value=0.01, required=True),
        },
        num_rows="fixed",
        hide_index=True,
        key=cle_tableau("jambes_perso"),
    )
    return [
        Jambe(
            li["Option"].lower(),
            1 if li["Sens"] == "Achat" else -1,
            float(li["Quantité"]),
            float(li["Strike"]),
        )
        for li in lignes
    ]


def afficher_onglet(nom: str, marche: dict, k0: float, delta_k: float, **_simulation) -> None:
    jambes = saisie_jambes() if nom == PERSONNALISEE else jambes_strategie(nom, k0, delta_k)
    pos = analyser_position(jambes, **marche)
    sens = "payé" if pos.cout_net >= 0 else "encaissé"
    kpis(
        [
            (f"Coût net · {sens}", euros(abs(pos.cout_net)), "", True),
            ("Points morts", " / ".join(f"{x:.2f}" for x in pos.points_morts) or "aucun"),
            ("Gain maximum", euros(pos.gain_max)),
            (
                "Perte maximum",
                "Illimitée" if math.isinf(pos.perte_max) else euros(pos.perte_max),
            ),
        ]
    )

    section("01", "Scénario")
    scenario(jambes, marche, pos)

    section("02", "Position")
    tableau_position(pos)
    with st.expander("Lecture des grecques", icon=":material/translate:"):
        for phrase in lecture_grecques(pos, **marche):
            st.markdown(f"- {phrase}")

    section("03", "Comparatif")
    comparatif = tableau_comparatif(**marche, K0=k0, delta_k=delta_k)
    st.dataframe(
        [
            {
                "Stratégie": ("▶ " if li["stratégie"] == nom else "") + str(li["stratégie"]),
                "Coût net (€)": li["coût net"],
                "Delta": li["delta"],
                "Gamma": li["gamma"],
                "Vega (+1 pt)": li["vega"],
                "Theta (/jour)": li["theta"],
                "Vue de marché": li["vue"],
            }
            for li in comparatif
        ],
        hide_index=True,
        column_config=dict.fromkeys(
            ("Coût net (€)", "Delta", "Gamma", "Vega (+1 pt)", "Theta (/jour)"), FORMAT_4
        ),
    )


@st.fragment
def scenario(jambes: list[Jambe], marche: dict, pos) -> None:
    """Bloc autonome : les curseurs ne recalculent que le scénario."""
    S, vol, jours = marche["S"], marche["vol"], int(marche["jours"])
    c1, c2, c3 = st.columns(3)
    choc = c1.slider("Variation du spot (%)", -40, 40, 0, **lie("st_choc", 0))
    d_vol = c2.slider("Variation de la volatilité (pts)", -30, 30, 0, **lie("st_dvol", 0))
    part = c3.slider("Temps écoulé (% de la maturité)", 0, 100, 30, **lie("st_temps", 30))
    ecoules = round(jours * part / 100)
    vol_sc = max(vol + d_vol / 100, 0.01)
    cas = {"jours_ecoules": ecoules, "vol_scenario": vol_sc}
    sc = scenario_pnl(jambes, **marche, **cas, spot_scenario=S * (1 + choc / 100))

    grecques = ["gamma", "delta", "vega", "theta"]
    amplitude = 0.30 if abs(choc) <= 25 else 0.45
    libelle = f"Scénario J+{ecoules}, σ = {vol_sc:.0%}"
    g1, g2 = st.columns(2)
    with g1:
        titre_graphique("P&L selon le cours")
        pr = profils(jambes, **marche, **cas, amplitude=amplitude)
        spots = pr["spots"]
        visibles = [x for x in pos.points_morts if spots[0] <= x <= spots[-1]]
        afficher(
            courbes(
                {
                    "À l'échéance": (spots, pr["pnl_echeance"]),
                    "Aujourd'hui": (spots, pr["pnl_j0"]),
                    libelle: (spots, pr["pnl_scenario"]),
                },
                titre_x="Cours du sous-jacent",
                titre_y="P&L (€)",
                couleurs=[TEXTE, PRIMAIRE, AMBRE],
                couches=[
                    regle_h(0.0, DISCRET, (1, 0)),
                    regles_v(visibles),
                    regles_v([S * (1 + choc / 100)], AMBRE),
                ],
            )
        )
    with g2:
        titre_graphique(f"P&L expliqué : {sc.pnl_reel:+.2f} €")
        afficher(
            contributions(
                [
                    ("Delta", sc.contribution_delta),
                    ("Gamma", sc.contribution_gamma),
                    ("Vega", sc.contribution_vega),
                    ("Theta", sc.contribution_theta),
                    ("Effets croisés", sc.ecart),
                    ("P&L total", sc.pnl_reel),
                ]
            )
        )
    g3, g4 = st.columns(2)
    with g3:
        titre_graphique(f"Carte de risque à J+{ecoules} (P&L, €)")
        grille = S * (1 + np.linspace(-0.2, 0.2, 9))
        vols = np.unique(np.maximum(vol + np.array([-10, -5, 0, 5, 10, 20]) / 100, 0.01))
        afficher(
            carte_risque(
                grille,
                vols,
                carte_pnl(jambes, **marche, spots=grille, vols=vols, jours_ecoules=ecoules),
            )
        )
    with g4:
        grecque = st.segmented_control(
            "Grecque",
            grecques,
            default="gamma",
            format_func=str.capitalize,
            required=True,
            label_visibility="collapsed",
            **lie("st_grecque", "gamma"),
        )
        pr = profils(jambes, **marche, **cas, grecque=grecque, amplitude=amplitude)
        afficher(
            courbes(
                {
                    "Aujourd'hui": (spots, pr["grecque_j0"]),
                    libelle: (spots, pr["grecque_scenario"]),
                },
                titre_x="Cours du sous-jacent",
                titre_y=grecque.capitalize(),
                couleurs=[PRIMAIRE, AMBRE],
                couches=[regle_h(0.0, DISCRET, (1, 0))],
            )
        )


def tableau_position(pos) -> None:
    colonnes = (
        "Prime",
        "Montant",
        "Delta",
        "Gamma",
        "Vega (+1 pt)",
        "Theta (/jour)",
        "Rho (+1 pt)",
    )
    lignes = [
        {
            "Jambe": f"{'Achat' if li.jambe.sens > 0 else 'Vente'} {li.jambe.quantite:g} "
            f"{li.jambe.option.capitalize()} {li.jambe.strike:g}",
            **dict(
                zip(
                    colonnes,
                    (li.prime, li.montant, li.delta, li.gamma, li.vega, li.theta, li.rho),
                    strict=True,
                )
            ),
        }
        for li in pos.lignes
        if li.jambe.quantite > 0
    ]
    totaux = (None, pos.cout_net, pos.delta, pos.gamma, pos.vega, pos.theta, pos.rho)
    lignes.append({"Jambe": "Total", **dict(zip(colonnes, totaux, strict=True))})
    st.dataframe(lignes, hide_index=True, column_config=dict.fromkeys(colonnes, FORMAT_4))
