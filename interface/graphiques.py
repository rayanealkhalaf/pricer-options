"""Graphiques interactifs (Altair / Vega-Lite) au thème de l'interface.

Les graphiques partagent un thème sombre, une palette commune, un réticule
qui suit la souris et des infobulles ; le zoom se fait à la molette.
"""

from __future__ import annotations

from collections.abc import Sequence

import altair as alt
import numpy as np
import pandas as pd
import streamlit as st
from altair.utils import schemapi

# Altair valide chaque objet dès sa création, puis le graphique entier : la seconde
# vérification suffit, et le premier affichage est presque deux fois plus rapide.
schemapi.disable_debug_mode()

PRIMAIRE = "#C8F135"
CYAN = "#7DD3FC"
VERT = "#5EEAD4"
AMBRE = "#FF8A65"
ROSE = "#FDA4AF"
ROUGE = "#F87171"
VIOLET = "#C4B5FD"
TEXTE = "#EDEDEF"
DISCRET = "#A1A1AA"
GRILLE = "#1B1D21"
PALETTE = [PRIMAIRE, AMBRE, CYAN, VIOLET, ROSE, ROUGE]
HAUTEUR = 290


@alt.theme.register("pricer", enable=True)
def _theme() -> alt.theme.ThemeConfig:
    axe = {
        "labelColor": DISCRET,
        "titleColor": DISCRET,
        "labelFont": "JetBrains Mono, ui-monospace, monospace",
        "labelFontSize": 11.5,
        "titleFont": "Space Grotesk, sans-serif",
        "titleFontSize": 12,
        "titleFontWeight": 500,
        "titlePadding": 10,
        "gridColor": GRILLE,
        "domainColor": "#2A2D33",
        "tickColor": "#2A2D33",
        "tickSize": 4,
        "labelPadding": 6,
    }
    return {
        "config": {
            "background": "transparent",
            "autosize": {"type": "fit", "contains": "padding"},
            "font": "Space Grotesk, sans-serif",
            "view": {"stroke": None},
            "axis": axe,
            "legend": {
                "orient": "top",
                "direction": "horizontal",
                "labelColor": "#D4D4D8",
                "labelFont": "Space Grotesk, sans-serif",
                "labelFontSize": 12,
                "symbolType": "stroke",
                "symbolStrokeWidth": 3,
                "symbolSize": 140,
                "columnPadding": 14,
                "padding": 0,
                "offset": 10,
                "title": None,
                "columns": 3,
                "labelLimit": 220,
            },
            "range": {"category": PALETTE},
            "line": {"strokeWidth": 2},
        }
    }


def afficher(graphique: alt.TopLevelMixin) -> None:
    # Streamlit ignore la marge du thème : elle doit être portée par le graphique.
    marges = {"left": 10, "right": 18, "top": 14, "bottom": 10}
    st.altair_chart(graphique.properties(padding=marges), width="stretch", theme=None)


def _echelle(log: bool) -> alt.Scale:
    return alt.Scale(type="log" if log else "linear", zero=False, nice=not log)


def _axe(log: bool, compact: bool = True) -> alt.Axis:
    """Axe log : 1k, 10k… (effectifs) ou 0.001 (petites valeurs), sans chevauchement."""
    if not log:
        return alt.Axis()
    return alt.Axis(format="~s" if compact else "~g", labelOverlap="greedy")


def regle_h(valeur: float, couleur: str = DISCRET, tirets: Sequence[int] = (4, 4)) -> alt.Chart:
    """Ligne horizontale sans légende (zéro, barrière…)."""
    return (
        alt.Chart(pd.DataFrame({"y": [valeur]}))
        .mark_rule(color=couleur, strokeDash=list(tirets), strokeWidth=1.2)
        .encode(y="y:Q")
    )


def regles_v(valeurs: Sequence[float], couleur: str = DISCRET) -> alt.Chart:
    """Lignes verticales pointillées (points morts…)."""
    return (
        alt.Chart(pd.DataFrame({"x": list(valeurs)}))
        .mark_rule(color=couleur, strokeDash=[2, 3], strokeWidth=1)
        .encode(x="x:Q")
    )


def courbes(
    series: dict[str, tuple[Sequence[float], Sequence[float]]],
    *,
    titre_x: str,
    titre_y: str,
    couleurs: Sequence[str] | None = None,
    pointilles: Sequence[str] = (),
    log_x: bool = False,
    log_y: bool = False,
    points: bool = False,
    escalier: Sequence[str] = (),
    nuages: Sequence[str] = (),
    bandes: dict[str, tuple[Sequence[float], Sequence[float], Sequence[float]]] | None = None,
    barres: dict[str, tuple[Sequence[float], Sequence[float], Sequence[float]]] | None = None,
    couches: Sequence[alt.Chart] = (),
    format_y: str = ".4f",
    hauteur: int = HAUTEUR,
) -> alt.LayerChart:
    """Plusieurs séries ``{nom: (x, y)}`` avec réticule et infobulles.

    ``bandes`` et ``barres`` : ``{nom: (x, bas, haut)}``, dessinées dans la
    couleur de la série du même nom (intervalle de confiance, barres d'erreur).
    ``nuages`` : séries dessinées en points, sans ligne.
    """
    noms = list(series)
    df = pd.concat(
        [
            pd.DataFrame({"x": np.asarray(x, float), "y": np.asarray(y, float), "serie": n})
            for n, (x, y) in series.items()
        ],
        ignore_index=True,
    )
    couleur = alt.Color(
        "serie:N",
        scale=alt.Scale(domain=noms, range=list(couleurs or PALETTE)[: len(noms)]),
        legend=alt.Legend(),
    )
    x = alt.X("x:Q", title=titre_x, scale=_echelle(log_x), axis=_axe(log_x))
    y = alt.Y("y:Q", title=titre_y, scale=_echelle(log_y), axis=_axe(log_y, compact=False))
    calques: list[alt.Chart] = []

    for donnees, marque in ((bandes, "aire"), (barres, "barre")):
        if not donnees:
            continue
        dfb = pd.concat(
            [
                pd.DataFrame(
                    {
                        "x": np.asarray(xb, float),
                        "bas": np.asarray(b, float),
                        "haut": np.asarray(h, float),
                        "serie": n,
                    }
                )
                for n, (xb, b, h) in donnees.items()
            ],
            ignore_index=True,
        )
        base = alt.Chart(dfb).encode(
            x=x,
            y=alt.Y("bas:Q", title=titre_y, scale=_echelle(log_y), axis=_axe(log_y, compact=False)),
            y2="haut:Q",
            color=couleur,
        )
        calques.append(
            base.mark_area(opacity=0.14, interpolate="monotone")
            if marque == "aire"
            else base.mark_errorbar(ticks=True, thickness=1.5)
        )

    tirets = alt.condition(
        alt.FieldOneOfPredicate(field="serie", oneOf=list(pointilles)),
        alt.value([5, 4]),
        alt.value([1, 0]),
    )
    # Vega-Lite n'accepte pas d'interpolation conditionnelle : un calque par type.
    en_nuage = df["serie"].isin(list(nuages))
    if en_nuage.any():
        calques.append(
            alt.Chart(df[en_nuage])
            .mark_point(size=46, filled=True, opacity=1)
            .encode(x=x, y=y, color=couleur)
        )
    en_escalier = df["serie"].isin(list(escalier))
    en_ligne = ~en_escalier & ~en_nuage
    for filtre, interp in ((en_escalier, "step-after"), (en_ligne, "monotone")):
        if not filtre.any():
            continue
        calques.append(
            alt.Chart(df[filtre])
            .mark_line(interpolate=interp, point=points, strokeCap="round")
            .encode(x=x, y=y, color=couleur, strokeDash=tirets, detail="serie:N")
        )
    # Zoom à la molette, porté par une marque simple (les marques composites
    # comme errorbar n'acceptent pas de sélection).
    i_ligne = next(i for i, c in enumerate(calques) if c.mark.type == "line")
    calques[i_ligne] = calques[i_ligne].add_params(
        alt.selection_interval(bind="scales", encodings=["x", "y"])
    )

    survol = alt.selection_point(
        fields=["x"], nearest=True, on="pointerover", clear="pointerout", empty=False
    )
    calques.append(
        alt.Chart(df)
        .mark_rule(color="#52525B", strokeWidth=1)
        .encode(x="x:Q")
        .transform_filter(survol)
    )
    calques.append(
        alt.Chart(df)
        .mark_circle(size=70, stroke="#08090A", strokeWidth=1.5)
        .encode(
            x=x,
            y=y,
            color=couleur,
            opacity=alt.condition(survol, alt.value(1), alt.value(0)),
            tooltip=[
                alt.Tooltip("serie:N", title="Série"),
                alt.Tooltip("x:Q", title=titre_x, format=",.4~f"),
                alt.Tooltip("y:Q", title=titre_y or "Valeur", format=format_y),
            ],
        )
        .add_params(survol)
    )
    return alt.layer(*calques, *couches).properties(height=hauteur)


def faisceau(
    temps: np.ndarray,
    chemins: np.ndarray,
    *,
    touche: np.ndarray | None = None,
    regles: Sequence[tuple[float, str, str]] = (),
    titre_y: str = "S(t)",
    hauteur: int = HAUTEUR,
) -> alt.LayerChart:
    """Faisceau de trajectoires ; ``touche`` colore les chemins ayant franchi une barrière.

    ``regles`` : ``(niveau, libellé, couleur)`` tracées en pointillé et légendées.
    """
    n, m = chemins.shape
    df = pd.DataFrame(
        {
            "t": np.tile(temps, n),
            "S": chemins.ravel(),
            "chemin": np.repeat(np.arange(n), m),
        }
    )
    x = alt.X("t:Q", title="Temps (années)", scale=alt.Scale(nice=False))
    y = alt.Y("S:Q", title=titre_y, scale=alt.Scale(zero=False))
    if touche is not None:
        df["etat"] = np.repeat(np.where(touche.any(axis=1), "Barrière touchée", "Intact"), m)
        couleur = alt.Color(
            "etat:N",
            scale=alt.Scale(domain=["Intact", "Barrière touchée"], range=[PRIMAIRE, ROSE]),
            legend=alt.Legend(),
        )
    else:
        teintes = [
            f"#{int(a):02x}{int(b):02x}{int(c):02x}"
            for a, b, c in np.linspace([0xC8, 0xF1, 0x35], [0x7D, 0xD3, 0xFC], n)
        ]
        couleur = alt.Color(
            "chemin:N", scale=alt.Scale(domain=list(range(n)), range=teintes), legend=None
        )
    calques: list[alt.Chart] = [
        alt.Chart(df)
        .mark_line(strokeWidth=1.1, opacity=0.75)
        .encode(x=x, y=y, color=couleur, detail="chemin:N")
        .add_params(alt.selection_interval(bind="scales", encodings=["x", "y"]))
    ]
    if touche is not None:
        idx = [(i, int(np.argmax(t))) for i, t in enumerate(touche) if t.any()]
        if idx:
            croix = pd.DataFrame(
                {"t": [temps[j] for _, j in idx], "S": [chemins[i, j] for i, j in idx]}
            )
            calques.append(
                alt.Chart(croix)
                .mark_point(shape="cross", size=60, color=TEXTE, filled=True, opacity=0.9)
                .encode(
                    x="t:Q",
                    y="S:Q",
                    tooltip=[
                        alt.Tooltip("t:Q", title="Premier franchissement", format=".3f"),
                        alt.Tooltip("S:Q", title="Spot", format=".2f"),
                    ],
                )
            )
    if regles:
        dfr = pd.DataFrame(regles, columns=["niveau", "libelle", "couleur"])
        calques.append(
            alt.Chart(dfr)
            .mark_rule(strokeDash=[5, 4], strokeWidth=1.4)
            .encode(
                y="niveau:Q",
                color=alt.Color("couleur:N", scale=None),
                tooltip=[alt.Tooltip("libelle:N", title="Niveau")],
            )
        )
        calques.append(
            alt.Chart(dfr)
            .mark_text(align="right", dx=-4, dy=-7, fontSize=11, fontWeight=500)
            .encode(
                x=alt.datum(float(temps[-1])),
                y="niveau:Q",
                text="libelle:N",
                color=alt.Color("couleur:N", scale=None),
            )
        )
    return alt.layer(*calques).properties(height=hauteur)


def histogramme(
    valeurs: np.ndarray, *, titre_x: str, reperes: Sequence[tuple[float, str, str]] = ()
) -> alt.LayerChart:
    """Distribution de ``valeurs`` ; pertes en corail, gains en citron.

    ``reperes`` : ``(valeur, libellé, couleur)`` en traits verticaux.
    """
    bas, haut = np.quantile(valeurs, [0.002, 0.998])
    comptes, bords = np.histogram(valeurs, bins=60, range=(bas, haut))
    df = pd.DataFrame(
        {
            "x0": bords[:-1],
            "x1": bords[1:],
            "part": comptes / valeurs.size,
            "zero": 0.0,
            "signe": np.where(bords[:-1] + bords[1:] < 0, "Perte", "Gain"),
        }
    )
    barres = (
        alt.Chart(df)
        .mark_bar(binSpacing=1)
        .encode(
            x=alt.X("x0:Q", title=titre_x, scale=alt.Scale(nice=False)),
            x2="x1:Q",
            y=alt.Y("part:Q", title="Fréquence", axis=alt.Axis(format=".0%")),
            y2="zero:Q",
            color=alt.Color(
                "signe:N",
                scale=alt.Scale(domain=["Perte", "Gain"], range=[AMBRE, PRIMAIRE]),
                legend=alt.Legend(symbolType="square"),
            ),
            tooltip=[
                alt.Tooltip("x0:Q", title="De", format=".2f"),
                alt.Tooltip("x1:Q", title="À", format=".2f"),
                alt.Tooltip("part:Q", title="Fréquence", format=".1%"),
            ],
        )
    )
    dfr = pd.DataFrame(reperes, columns=["x", "libelle", "couleur"])
    base = alt.Chart(dfr).encode(x="x:Q", color=alt.Color("couleur:N", scale=None))
    traits = base.mark_rule(strokeDash=[4, 3], strokeWidth=1.4)
    textes = base.mark_text(align="left", dx=5, fontSize=11, fontWeight=500).encode(
        y=alt.value(8), text="libelle:N"
    )
    return alt.layer(barres, traits, textes).properties(height=HAUTEUR)


def contributions(lignes: Sequence[tuple[str, float]]) -> alt.LayerChart:
    """Barres horizontales signées avec leur valeur (P&L expliqué)."""
    df = pd.DataFrame(lignes, columns=["source", "valeur"])
    y = alt.Y(
        "source:N", sort=None, title=None, axis=alt.Axis(labelLimit=170, domain=False, ticks=False)
    )
    x = alt.X("valeur:Q", title="P&L (€)", scale=alt.Scale(padding=46))
    barres = (
        alt.Chart(df)
        .mark_bar(cornerRadius=3, height=18)
        .encode(
            y=y,
            x=x,
            color=alt.condition("datum.valeur < 0", alt.value(AMBRE), alt.value(PRIMAIRE)),
            tooltip=[
                alt.Tooltip("source:N", title="Source"),
                alt.Tooltip("valeur:Q", title="P&L", format="+.6f"),
            ],
        )
    )
    texte = {"color": TEXTE, "font": "JetBrains Mono, monospace", "fontSize": 11}
    plus = alt.Chart(df).mark_text(align="left", dx=6, **texte).transform_filter("datum.valeur>=0")
    moins = (
        alt.Chart(df).mark_text(align="right", dx=-6, **texte).transform_filter("datum.valeur<0")
    )
    encodage = {"y": y, "x": x, "text": alt.Text("valeur:Q", format="+.2f")}
    return alt.layer(barres, plus.encode(**encodage), moins.encode(**encodage)).properties(
        height=HAUTEUR
    )


def carte_risque(spots: np.ndarray, vols: np.ndarray, pnl: np.ndarray) -> alt.LayerChart:
    """Carte de chaleur du P&L selon le spot (colonnes) et la volatilité (lignes)."""
    df = pd.DataFrame(
        {
            "spot": np.tile(spots, vols.size),
            "vol": np.repeat(vols * 100, spots.size),
            "pnl": pnl.ravel(),
        }
    )
    borne = float(np.abs(pnl).max()) or 1.0
    base = alt.Chart(df).encode(
        x=alt.X("spot:O", title="Spot", axis=alt.Axis(format=".4~g", labelAngle=0)),
        y=alt.Y("vol:O", title="Volatilité (%)", sort="descending", axis=alt.Axis(format=".3~g")),
        tooltip=[
            alt.Tooltip("spot:Q", title="Spot", format=".2f"),
            alt.Tooltip("vol:Q", title="Volatilité (%)", format=".1f"),
            alt.Tooltip("pnl:Q", title="P&L", format="+.4f"),
        ],
    )
    cases = base.mark_rect(cornerRadius=3, stroke="#101113", strokeWidth=2).encode(
        color=alt.Color(
            "pnl:Q",
            scale=alt.Scale(
                domain=[-borne, 0, borne], range=[AMBRE, "#1B1D21", PRIMAIRE], interpolate="rgb"
            ),
            legend=None,
        )
    )
    textes = base.mark_text(font="JetBrains Mono, monospace", fontSize=11).encode(
        text=alt.Text("pnl:Q", format="+.1f"),
        color=alt.condition(
            f"abs(datum.pnl) > {0.5 * borne}", alt.value("#08090A"), alt.value(TEXTE)
        ),
    )
    return alt.layer(cases, textes).properties(height=HAUTEUR)
