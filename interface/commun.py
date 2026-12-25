"""Éléments partagés par les onglets : saisie des paramètres, calculs en cache, tableaux."""

from __future__ import annotations

import math

import numpy as np
import streamlit as st

from interface.graphiques import AMBRE, CYAN, PRIMAIRE
from pricer.american import americaine_reference
from pricer.asian import mc_asiatique
from pricer.barrier import convergence_discrete, mc_barriere
from pricer.hedging import simuler_couverture
from pricer.lsm import prix_lsm
from pricer.monte_carlo import (
    ResultatsMC,
    convergence_europeenne,
    grille_journaliere,
    mc_europeenne,
    simuler_trajectoires,
)
from pricer.smile import calibrer_svi
from pricer.trees import americaine_crr_controle

NOMS_METHODES = {
    "standard": "MC standard",
    "antithetique": "Antithétique (Z, −Z)",
    "controle": "Variable de contrôle (β*)",
    "continue": "MC pont brownien",
    "discrete": "MC discret",
}
COULEURS_MC = {"standard": PRIMAIRE, "antithetique": CYAN, "controle": AMBRE}
FORMAT_6 = st.column_config.NumberColumn(format="%.6f")
FORMAT_4 = st.column_config.NumberColumn(format="%.4f")
FORMAT_2 = st.column_config.NumberColumn(format="%+.2f")

# ---------------------------------------------------------------------------
# Paramètres
# ---------------------------------------------------------------------------

AIDE = {
    "S": "Cours actuel du sous-jacent (action, indice…).",
    "K": "Prix d'exercice : le prix auquel l'option permet d'acheter (call) ou de vendre (put).",
    "r": "Taux sans risque continu, en % par an.",
    "q": "Rendement du dividende continu, en % par an (0 si aucun dividende).",
    "vol": "Volatilité annuelle du sous-jacent : l'amplitude moyenne de ses variations.",
    "T": "Durée de vie restante de l'option, en années (0,5 = six mois).",
}


#: Chaque réglage est lié à l'URL : il survit au changement d'onglet et se partage par lien.
def lie(cle: str, defaut) -> dict[str, str]:
    """Widget lié à l'URL ; sa valeur de départ est retenue pour « Réinitialiser »."""
    st.session_state.setdefault("_departs", {})[cle] = defaut
    return {"key": cle, "bind": "query-params"}


def reinitialiser() -> None:
    """Remet chaque réglage à sa valeur de départ.

    Vider la session ne suffit pas : Streamlit relirait les valeurs de l'URL d'arrivée.
    """
    for cle, defaut in st.session_state.get("_departs", {}).items():
        st.session_state[cle] = defaut
    st.session_state["_remises"] = st.session_state.get("_remises", 0) + 1


def cle_tableau(nom: str) -> str:
    """Clé d'un tableau modifiable : elle change à chaque remise à zéro, ce qui le vide."""
    return f"{nom}_{st.session_state.get('_remises', 0)}"


def nombre(libelle: str, cle: str, defaut, mini, maxi, pas, aide: str | None = None):
    """Champ numérique lié à l'URL."""
    return st.number_input(libelle, mini, maxi, defaut, step=pas, help=aide, **lie(cle, defaut))


def saisie_marche(
    cle: str,
    S: float = 100.0,
    K: float = 100.0,
    r: float = 5.0,
    q: float = 2.0,
    vol: float = 20.0,
    T: float = 1.0,
    vol_min: float = 0.01,
) -> dict[str, float]:
    """Champs S, K, r, q, σ, T (taux et volatilité en %)."""
    g, d = st.columns(2)
    with g:
        s = nombre("Spot S", f"{cle}_S", S, 0.01, 1e6, 1.0, AIDE["S"])
        taux = nombre("Taux r (%)", f"{cle}_r", r, -20.0, 50.0, 0.25, AIDE["r"])
        sigma = nombre("Volatilité σ (%)", f"{cle}_v", vol, vol_min, 300.0, 1.0, AIDE["vol"])
    with d:
        k = nombre("Strike K", f"{cle}_K", K, 0.01, 1e6, 1.0, AIDE["K"])
        div = nombre("Dividende q (%)", f"{cle}_q", q, -20.0, 50.0, 0.25, AIDE["q"])
        mat = nombre("Maturité (ans)", f"{cle}_T", T, 0.01, 50.0, 0.25, AIDE["T"])
    return {"S": s, "K": k, "r": taux / 100, "q": div / 100, "vol": sigma / 100, "T": mat}


# ---------------------------------------------------------------------------
# Calculs mis en cache (relancés seulement si les paramètres changent)
# ---------------------------------------------------------------------------

CACHE = 64  # combinaisons de paramètres gardées en mémoire par calcul
en_cache = st.cache_data(max_entries=CACHE, show_spinner=False)
calcul_mc_eu = en_cache(mc_europeenne)
calcul_convergence_eu = en_cache(convergence_europeenne)
calcul_reference_am = en_cache(americaine_reference)
calcul_arbre = en_cache(americaine_crr_controle)
calcul_lsm = en_cache(prix_lsm)
calcul_asiatique = en_cache(mc_asiatique)
calcul_barriere = en_cache(mc_barriere)
calcul_discrete = en_cache(convergence_discrete)
calcul_couverture = en_cache(simuler_couverture)
calcul_svi = en_cache(calibrer_svi)


@en_cache
def trajectoires(S, r, q, vol, T, n, graine, generateur):
    """Trajectoires illustratives (pas de 1/252, au plus 400 points tracés par courbe)."""
    temps = grille_journaliere(T)
    chemins = simuler_trajectoires(S, r, q, vol, temps, n, graine, generateur)
    pas = max(1, math.ceil(temps.size / 400))
    return temps[::pas], chemins[:, ::pas]


# ---------------------------------------------------------------------------
# Tableaux
# ---------------------------------------------------------------------------


def milliers(x: float) -> str:
    """Entier arrondi avec espace comme séparateur de milliers (100 000)."""
    return f"{x:,.0f}".replace(",", " ")


def euros(x: float, decimales: int = 4) -> str:
    if math.isinf(x):
        return "Illimité"
    return f"{x:,.{decimales}f} €".replace(",", " ").replace(".", ",")


def statut(z: float) -> str:
    """Verdict lisible d'un z-score (|z| < 2 attendu dans 95 % des cas)."""
    if math.isnan(z):
        return "—"
    return "✓ conforme" if abs(z) < 2 else "△ limite" if abs(z) < 3 else "✕ écart"


def tableau_mc(res: ResultatsMC, options: dict[str, str]) -> list[dict]:
    """Lignes « option / méthode / prix / SE / IC / z » pour l'affichage."""
    lignes = []
    for cle, libelle in options.items():
        ref = res.references.get(cle)
        for methode, est in res.estimations[cle].items():
            z = est.z_score(ref) if ref is not None else float("nan")
            lignes.append(
                {
                    "Option": libelle,
                    "Méthode": NOMS_METHODES.get(methode, methode),
                    "Prix MC": est.prix,
                    "SE": est.se,
                    "IC 95 % bas": est.ic_bas,
                    "IC 95 % haut": est.ic_haut,
                    "Formule fermée": ref if ref is not None else float("nan"),
                    "z-score": z,
                    "Test": statut(z),
                }
            )
    return lignes


def afficher_tableau(lignes: list[dict]) -> None:
    # Sans formule fermée (asiatique arithmétique), les colonnes de test sont retirées.
    if all(math.isnan(li["Formule fermée"]) for li in lignes if "Formule fermée" in li):
        lignes = [
            {k: v for k, v in li.items() if k not in ("Formule fermée", "z-score", "Test")}
            for li in lignes
        ]
    config = {
        k: FORMAT_6 for k in ("Prix MC", "SE", "IC 95 % bas", "IC 95 % haut", "Formule fermée")
    }
    config["z-score"] = FORMAT_2
    st.dataframe(lignes, column_config=config, hide_index=True)


def constante(x, valeur: float) -> tuple:
    """Série horizontale ``(x, valeur)`` pour les graphiques."""
    return x, np.full(len(x), valeur)
