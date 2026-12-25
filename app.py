"""Interface Streamlit du pricer d'options.

Lancement : ``streamlit run app.py``

Un onglet par produit, dans ``interface/onglets``. Seul l'onglet affiché est
calculé, avec ses propres paramètres dans la barre latérale. Chaque réglage est
dans l'URL : copier le lien partage le scénario.
"""

from __future__ import annotations

import streamlit as st

from interface.commun import lie, nombre, reinitialiser
from interface.design import (
    LOGO_ICONE,
    entete,
    injecter_styles,
    pied_de_page,
    titre_sidebar,
)
from interface.onglets import (
    americaines,
    asiatiques,
    barrieres,
    couverture,
    europeennes,
    smile,
    strategies,
)

st.set_page_config(page_title="Pricer d'options", page_icon=str(LOGO_ICONE), layout="wide")
injecter_styles()

ONGLETS = {
    "europeennes": (":material/show_chart: Européennes", europeennes),
    "americaines": (":material/account_tree: Américaines", americaines),
    "asiatiques": (":material/functions: Asiatiques", asiatiques),
    "barrieres": (":material/vertical_align_bottom: Barrières", barrieres),
    "strategies": (":material/stacked_line_chart: Stratégies", strategies),
    "couverture": (":material/shield: Couverture", couverture),
    "smile": (":material/sentiment_satisfied: Smile", smile),
}
LIBELLES = {libelle: cle for cle, (libelle, _) in ONGLETS.items()}


# L'onglet actif est connu avant de dessiner la barre latérale : par la session, sinon par l'URL.
if "onglet_actif" not in st.session_state:
    demande = st.query_params.get("onglet", "europeennes")
    st.session_state["onglet_actif"] = ONGLETS.get(demande, ONGLETS["europeennes"])[0]
actif = LIBELLES[st.session_state["onglet_actif"]]
if st.query_params.get("onglet", "europeennes") != actif:
    st.query_params["onglet"] = actif
module = ONGLETS[actif][1]

with st.sidebar:
    titre_sidebar(ONGLETS[actif][0].split(": ")[1])
    parametres = module.parametres()
    simulation = {}
    if actif not in ("strategies", "smile"):
        with st.expander("Simulation", icon=":material/casino:"):
            simulation["graine"] = (
                int(nombre("Graine (0 = aléatoire)", "sim_graine", 0, 0, 2_147_483_646, 1)) or None
            )
            simulation["generateur"] = st.selectbox(
                "Générateur aléatoire",
                ["pcg64", "mrg32k3a"],
                format_func={"pcg64": "NumPy PCG64", "mrg32k3a": "MRG32k3a (VBA)"}.get,
                **lie("sim_generateur", "pcg64"),
            )
    st.button(
        "Réinitialiser",
        icon=":material/restart_alt:",
        width="stretch",
        on_click=reinitialiser,
        key="reinitialiser",
    )

marche = parametres["marche"]
entete(
    {
        "S": marche["S"],
        "K": marche.get("K", parametres.get("k0", marche["S"])),
        "r": marche["r"],
        "q": marche["q"],
        "vol": marche.get("vol", 0.2),
        "T": marche.get("T") or marche["jours"] / 365,
    }
)

for (_, page), conteneur in zip(
    ONGLETS.values(), st.tabs(list(LIBELLES), key="onglet_actif", on_change="rerun"), strict=True
):
    if page is module:
        with conteneur:
            try:
                module.afficher_onglet(**parametres, **simulation)
            except ValueError as e:
                st.error(f"Paramètres invalides : {e}", icon=":material/error:")

pied_de_page()
