"""Onglet « Smile » : calibration SVI, densité implicite et digitale."""

from __future__ import annotations

import numpy as np
import pandas as pd
import streamlit as st

from interface.commun import AIDE, calcul_svi, cle_tableau, nombre
from interface.design import kpis, section, titre_graphique
from interface.graphiques import AMBRE, CYAN, PRIMAIRE, TEXTE, afficher, courbes, regles_v
from pricer.smile import SmileSVI

#: Cotations d'exemple, typiques d'un indice actions (pas des données de marché).
EXEMPLE = pd.DataFrame(
    {
        "Strike": [70.0, 80.0, 85.0, 90.0, 95.0, 100.0, 105.0, 110.0, 115.0, 120.0, 130.0],
        "Volatilité (%)": [31.5, 27.2, 25.2, 23.3, 21.5, 20.0, 18.8, 18.0, 17.6, 17.5, 17.9],
    }
)


def parametres() -> dict:
    g, d = st.columns(2)
    with g:
        S = nombre("Spot S", "sm_S", 100.0, 0.01, 1e6, 1.0, AIDE["S"])
        r = nombre("Taux r (%)", "sm_r", 3.0, -20.0, 50.0, 0.25, AIDE["r"])
        K = nombre("Strike digitale", "sm_K", 95.0, 0.01, 1e6, 1.0)
    with d:
        T = nombre("Maturité (ans)", "sm_T", 0.5, 0.01, 50.0, 0.25, AIDE["T"])
        q = nombre("Dividende q (%)", "sm_q", 1.0, -20.0, 50.0, 0.25, AIDE["q"])
    return {"marche": {"S": S, "r": r / 100, "q": q / 100, "T": T}, "K": K}


@st.fragment
def afficher_onglet(marche: dict, K: float, **_simulation) -> None:
    resultats = st.container()
    section("01", "Cotations (exemple modifiable)")
    cotations = st.data_editor(
        EXEMPLE,
        num_rows="dynamic",
        hide_index=True,
        key=cle_tableau("sm_cotations"),
        column_config={
            "Strike": st.column_config.NumberColumn(min_value=0.01, format="%.2f"),
            "Volatilité (%)": st.column_config.NumberColumn(
                min_value=0.1, max_value=500.0, format="%.2f"
            ),
        },
    ).dropna()
    cotations = cotations.sort_values("Strike")
    strikes = cotations["Strike"].to_numpy(float)
    vols = cotations["Volatilité (%)"].to_numpy(float) / 100
    with resultats:
        try:
            smile = calcul_svi(strikes, vols, **marche)
        except ValueError as e:
            st.warning(str(e), icon=":material/warning:")
            return
        afficher_smile(smile, strikes, vols, K)


def afficher_smile(smile: SmileSVI, strikes: np.ndarray, vols: np.ndarray, K: float) -> None:
    F = smile.F
    atm = float(smile.vol(F))
    v_call, v_put = (float(smile.vol(smile.strike_delta(d))) for d in (0.25, 0.75))
    # Six écarts-types de part et d'autre : toute la masse utile de la distribution.
    large = F * np.exp(np.linspace(-6, 6, 801) * atm * np.sqrt(smile.T))
    arbitrage = bool(np.any(smile.g(large) < 0))
    kpis(
        [
            (
                "Volatilité à la monnaie",
                f"{atm:.2%}",
                f"ajustement ± {smile.rmse * 1e4:.1f} pb",
                True,
            ),
            ("Skew 25Δ (call − put)", f"{(v_call - v_put) * 100:+.2f} pts"),
            ("Papillon 25Δ", f"{((v_call + v_put) / 2 - atm) * 100:+.2f} pts"),
            ("Arbitrage papillon", "Détecté" if arbitrage else "Aucun"),
        ]
    )
    avec, sans = smile.digitale_call(K)
    kpis(
        [
            (f"Digitale call {K:g} · avec smile", f"{avec:.4f}", "", True),
            ("À volatilité plate σ(K)", f"{sans:.4f}"),
            ("Effet du skew", f"{avec - sans:+.4f}"),
        ]
    )

    g1, g2 = st.columns(2)
    with g1:
        titre_graphique("Smile calibré (SVI)")
        x = np.linspace(min(strikes.min(), 0.8 * F), max(strikes.max(), 1.2 * F), 160)
        afficher(
            courbes(
                {
                    "Courbe SVI": (x, smile.vol(x) * 100),
                    "Cotations": (strikes, vols * 100),
                },
                titre_x="Strike",
                titre_y="Volatilité implicite (%)",
                couleurs=[PRIMAIRE, AMBRE],
                nuages=["Cotations"],
                couches=[regles_v([F])],
                format_y=".2f",
            )
        )
    with g2:
        titre_graphique("Distribution du cours vue par le marché")
        x = F * np.exp(np.linspace(-4.5, 3.5, 200) * atm * np.sqrt(smile.T))
        plate = SmileSVI(atm**2 * smile.T, 0.0, 0.0, 0.0, 1.0, F, smile.r, smile.T, 0.0)
        afficher(
            courbes(
                {
                    "Implicite (smile)": (x, smile.densite(x)),
                    "Log-normale (Black-Scholes)": (x, plate.densite(x)),
                },
                titre_x="Cours à l'échéance",
                titre_y="Densité",
                couleurs=[PRIMAIRE, TEXTE],
                pointilles=["Log-normale (Black-Scholes)"],
                couches=[regles_v([K], CYAN)],
            )
        )
