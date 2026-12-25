"""Composants visuels de l'interface : styles, en-tête, cartes d'indicateurs.

Tout le HTML passe par ``st.html`` ; les textes dynamiques sont échappés.
"""

from __future__ import annotations

import math
from functools import lru_cache
from html import escape
from pathlib import Path

import streamlit as st

ASSETS = Path(__file__).resolve().parent.parent / "assets"
LOGO = ASSETS / "logo.svg"
LOGO_ICONE = ASSETS / "logo-mark.svg"
DEPOT = "https://github.com/rayanealkhalaf/pricer-options"


def injecter_styles() -> None:
    """Charge la feuille de style globale et le logo de la barre latérale."""
    st.html(f"<style>{(ASSETS / 'style.css').read_text(encoding='utf-8')}</style>")
    st.logo(str(LOGO), icon_image=str(LOGO_ICONE), size="large", link=DEPOT)


@lru_cache(maxsize=1)
def _fichiers_surface() -> dict[str, str]:
    """Surface interactive du prix et des grecques, calculée dans le navigateur."""
    return {
        ext: (ASSETS / f"surface.{ext}").read_text(encoding="utf-8")
        for ext in ("html", "css", "js")
    }


def entete(marche: dict[str, float]) -> None:
    """Bandeau d'accueil : titre et surface 3D des paramètres de l'onglet affiché."""
    titre, surface = st.columns([1, 1.25], vertical_alignment="center", gap="large")
    titre.html(
        '<div class="hero"><h1>Pricer d\'options<span>.</span></h1>'
        "<p>Formules fermées, arbres et Monte-Carlo, validés contre la théorie.</p></div>"
    )
    # Enregistré à chaque exécution, comme le prévoit Streamlit (le registre suit la session).
    composant = st.components.v2.component("surface_bsm", **_fichiers_surface())
    with surface:
        composant(data=marche, key="surface")


def titre_sidebar(texte: str) -> None:
    st.html(f'<div class="sidebar-titre">{escape(texte)}</div>')


def section(numero: str, titre: str) -> None:
    """Titre de section numéroté (« 01  Grecques »)."""
    st.html(
        f'<div class="section"><span class="section-numero">{escape(numero)}</span>'
        f"<h3>{escape(titre)}</h3></div>"
    )


def titre_graphique(titre: str) -> None:
    st.html(f'<div class="titre-graphique">{escape(titre)}</div>')


def badge_z(z: float) -> str:
    """Pastille colorée selon |z| : < 2 citron, < 3 ambre, sinon corail."""
    if math.isnan(z):
        return ""
    classe = "ok" if abs(z) < 2 else "alerte" if abs(z) < 3 else "echec"
    return f'<span class="badge badge--{classe}">z = {z:+.2f}</span>'


def kpis(cartes: list[tuple[str, str] | tuple[str, str, str] | tuple[str, str, str, bool]]) -> None:
    """Grille de cartes animées.

    Chaque carte : ``(libellé, valeur[, aide[, mise_en_avant]])``. L'aide peut
    contenir du HTML produit par :func:`badge_z` ; le libellé et la valeur
    sont échappés.
    """
    html = []
    for i, carte in enumerate(cartes):
        libelle, valeur = carte[0], carte[1]
        aide = carte[2] if len(carte) > 2 else ""
        accent = len(carte) > 3 and carte[3]
        html.append(
            f'<div class="kpi{" kpi--accent" if accent else ""}" style="--i:{i}">'
            f'<div class="kpi-libelle">{escape(libelle)}</div>'
            f'<div class="kpi-valeur{" kpi-valeur--long" if len(valeur) > 12 else ""}" '
            f'title="{escape(valeur)}">{escape(valeur)}</div>'
            + (f'<div class="kpi-aide">{aide}</div>' if aide else "")
            + "</div>"
        )
    st.html(f'<div class="kpis" style="--n:{len(cartes)}">{"".join(html)}</div>')


def pied_de_page() -> None:
    st.html(
        '<div class="pied"><span>Rayane ALKHALAF</span>'
        f'<a href="{DEPOT}" target="_blank">GitHub ↗</a></div>'
    )
