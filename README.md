# Pricer d'options en Python

[![Live demo](https://img.shields.io/badge/d%C3%A9mo-en%20ligne-C8F135?logo=streamlit&logoColor=black)](https://pricer-options.streamlit.app)
[![Tests](https://github.com/rayanealkhalaf/pricer-options/actions/workflows/tests.yml/badge.svg)](https://github.com/rayanealkhalaf/pricer-options/actions/workflows/tests.yml)
![Python](https://img.shields.io/badge/python-3.11%2B-3776AB?logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/UI-Streamlit-FF4B4B?logo=streamlit&logoColor=white)
![Licence MIT](https://img.shields.io/badge/licence-MIT-C8F135)

**▶ Démo en ligne : [pricer-options.streamlit.app](https://pricer-options.streamlit.app)**

Ce projet valorise des options européennes, américaines, asiatiques et barrières avec des
formules fermées, un arbre binomial et des simulations de Monte-Carlo. Chaque méthode
numérique est comparée à une formule exacte ou à une valeur de référence publiée.

C'est la reconstruction en Python de mon pricer Excel/VBA (le classeur n'est pas inclus
dans ce dépôt), dont les méthodes, les paramètres par défaut et les contrôles de validation sont repris
fidèlement (voir [docs/ANALYSE_EXCEL.md](docs/ANALYSE_EXCEL.md)).

*English version below.*

---

## Points clés

- **Américaines en 0,4 ms** : méthode spectrale d'Andersen-Lake-Offengenden (2016), qui retrouve
  la prime publiée dans l'article à 1e-7 près. Un arbre de 5 000 pas prend 50 ms pour une
  erreur de l'ordre de 1e-5 à 1e-4.
- **Barrières continues 150 fois plus rapides** : le pont brownien est exact avec un seul pas,
  au lieu de 252 (1,6 ms contre 243 ms pour 50 000 paires).
- **Risque du vendeur** : P&L d'une couverture en delta discrète, avec volatilité réalisée,
  frais, VaR et expected shortfall.
- **Smile** : calibration SVI, test d'arbitrage, densité implicite et prix d'une digitale avec
  skew.
- **Validation** : chaque Monte-Carlo affiche son z-score. Sur le cas de Longstaff-Schwartz
  (2001), S=36, K=40, 50 dates d'exercice, l'arbre bermudéen donne 4,478, comme les
  différences finies de l'article.
- **Qualité** : plus de 230 tests (pytest) et ruff, lancés par la CI sur Python 3.11 et 3.12.

Temps mesurés sur un Mac, en médiane.

## Méthodes

| Produit | Formule fermée | Méthodes numériques |
|---|---|---|
| **Européennes** | Black-Scholes-Merton avec dividende continu q, les 5 grecques, parité call-put, volatilité implicite (méthode de Brent) | Monte-Carlo standard, antithétique, variable de contrôle `e^{-rT}S_T` (β* estimé) |
| **Américaines** | — (BSM sert de variable de contrôle) | Méthode spectrale (frontière d'exercice), arbre de Cox-Ross-Rubinstein, correction `Am_arbre + BSM − Eu_arbre`, bermudéennes, Longstaff-Schwartz (régression cubique) |
| **Asiatiques** (moyenne arithmétique discrète, strike fixe) | Asiatique géométrique exacte | Monte-Carlo standard, antithétique, contrôle par la géométrique |
| **Barrières** (8 types, sans rebate) | Reiner-Rubinstein (surveillance continue) | Monte-Carlo avec pont brownien, surveillance discrète, correction de Broadie-Glasserman-Kou |
| **Stratégies & grecques** | BSM par jambe, 16 stratégies + personnalisée | Points morts et gain/perte max exacts, scénario, P&L expliqué par les grecques, carte de risque spot × volatilité |
| **Couverture** | Écart-type en 1/√n (Derman-Kamal) | Couverture en delta simulée, frais, VaR et expected shortfall |
| **Smile** | Densité de Breeden-Litzenberger, digitale avec skew | Calibration SVI, condition d'arbitrage papillon de Durrleman |
| **Générateurs** | — | NumPy PCG64 (défaut), MRG32k3a + Box-Muller identique au VBA |

Chaque Monte-Carlo renvoie le prix, l'erreur standard, l'IC à 95 % et le z-score face à la
formule fermée. Les simulations sont entièrement vectorisées avec NumPy, sans boucle Python
sur les chemins. Les explications détaillées (intuition, formule, limites) sont dans
[docs/METHODES.md](docs/METHODES.md).

## Excel vs Python

| Produit | Paramètres | Grandeur | Excel | Python |
|---|---|---|---|---|
| Européenne | S=K=100, r=5 %, q=2 %, σ=20 %, T=1 | Call / Put BSM | 9,227006 / 6,330081 | 9,227006 / 6,330081 |
| | | Parité call-put | 0 | 0 (< 1e-10) |
| Américaine | S=K=40, r=6 %, q=0, σ=20 %, T=1 | Put CRR 1 000 pas + contrôle | 2,320083 | 2,320083 |
| | | Put Longstaff-Schwartz (20 000 chemins, 50 dates) | 2,3107 (SE 0,012) | 2,3258 (SE 0,012), à 0,9 SE de la bermudéenne CRR (2,3147) |
| | | Call américain − call européen (q = 0) | 0 | 0 |
| Asiatique | S=K=100, r=5 %, q=2 %, σ=20 %, T=1, 12 fixings | Géométrique exacte call / put | 5,327706 / 4,088834 | 5,327706 / 4,088834 |
| | | Arithmétique call, contrôle (N = 50 000) | 5,519595 (SE 0,00098) | 5,521452 (SE 0,00099) |
| Barrière | S=K=100, H=90, r=5 %, q=2 %, σ=25 %, T=1 | Down-and-Out / Down-and-In Call | 8,138811 / 2,984951 | 8,138811 / 2,984951 |
| | | Parités In + Out = vanille | 0 | 0 (< 1e-10) |
| Stratégies | S=100, r=5 %, q=0, σ=20 %, 100 jours, straddle K=100 | Coût net / Delta / Vega | 8,3628572 / 0,1453576 / 0,4106821 | identiques (< 1e-9) |
| | | Points morts | 91,6371 / 108,3629 | 91,6371 / 108,3629 |
| | | Scénario J+30 : P&L réel | −1,3685071 | −1,3685071 |

Les valeurs Monte-Carlo Python sont obtenues avec la graine 42 (PCG64). Un écart de l'ordre
de l'erreur standard avec l'Excel est donc normal, puisque les tirages diffèrent.

## Structure

```
pricer/
  validation.py   contrôles des entrées (repris du VBA), messages d'erreur en français
  rng.py          PCG64 et MRG32k3a + Box-Muller (vectorisé par saut en avant)
  bsm.py          Black-Scholes-Merton, parité call-put
  greeks.py       delta, gamma, vega (+1 pt), theta (par jour), rho (+1 pt)
  monte_carlo.py  estimateurs, Monte-Carlo européen, trajectoires, convergence
  trees.py        arbre CRR (européen, bermudéen, américain), variable de contrôle
  spectral.py     américaine par la méthode spectrale d'Andersen-Lake-Offengenden
  american.py     prix américain de référence : spectral, sinon arbre
  lsm.py          Longstaff-Schwartz
  asian.py        asiatique géométrique exacte, Monte-Carlo arithmétique
  barrier.py      Reiner-Rubinstein, Monte-Carlo pont brownien et discret, BGK
  strategies.py   stratégies optionnelles, grecques de position, scénario, carte de risque
  hedging.py      couverture en delta discrète : P&L, frais, VaR
  smile.py        calibration SVI, densité implicite, digitale
tests/            un fichier de tests par module (pytest)
notebooks/demo.ipynb   démonstration exécutée, avec graphiques de convergence
app.py            application Streamlit : barre latérale et onglet actif
interface/        un module par onglet, composants, graphiques (Altair)
assets/           logo, styles et surface 3D (JavaScript)
.streamlit/       thème de l'application
docs/             ANALYSE_EXCEL.md, METHODES.md
```

## Installation

Le projet nécessite Python 3.11 ou plus récent.

```bash
python3 -m venv .venv
```

```bash
source .venv/bin/activate
```

```bash
pip install -r requirements-dev.txt
```

`requirements.txt` ne contient que les dépendances de l'application (c'est lui que
Streamlit Community Cloud installe) ; `requirements-dev.txt` y ajoute pytest, ruff,
Jupyter et les outils de lecture du classeur.

## Commandes

Lancer les tests :

```bash
python -m pytest
```

Lancer l'interface :

```bash
streamlit run app.py
```

Ouvrir le notebook :

```bash
jupyter notebook notebooks/demo.ipynb
```

Vérifier le formatage et le lint :

```bash
ruff format --check . && ruff check .
```

Exemple d'utilisation de la bibliothèque :

```python
from pricer import (
    americaine_spectrale,
    mc_europeenne,
    prix_barriere,
    prix_bsm,
    volatilite_implicite,
)

prix_bsm(100, 100, 0.05, 0.02, 0.20, 1.0, "call")  # 9.227006
volatilite_implicite(9.227006, 100, 100, 0.05, 0.02, 1.0, "call")  # 0.20
mc_europeenne(100, 100, 0.05, 0.02, 0.20, 1.0, n_sim=100_000, graine=42).z_scores()
americaine_spectrale(40, 40, 0.06, 0.0, 0.20, 1.0, "put").prix  # 2.319574
prix_barriere(100, 100, 90, 0.05, 0.02, 0.25, 1.0, "DOC")  # 8.138811
```

## Captures d'écran

| | |
|---|---|
| ![Européennes](docs/img/europeennes.png) | ![Américaines](docs/img/americaines.png) |
| ![Barrières](docs/img/barrieres.png) | ![Stratégies](docs/img/strategies.png) |
| ![Couverture](docs/img/couverture.png) | ![Smile](docs/img/smile.png) |

## Limites

Hors onglet Smile, le modèle suppose une volatilité constante ; les taux sont constants et les
dividendes continus. Les cotations du smile sont un exemple modifiable, pas des données de marché. Les barrières sont sans rebate, et les asiatiques sont à strike fixe. Ce projet est
pédagogique et ne constitue pas un conseil en investissement.

## Auteur

Rayane ALKHALAF · [github.com/rayanealkhalaf](https://github.com/rayanealkhalaf)

## Licence

MIT, © 2026 Rayane ALKHALAF (voir [LICENSE](LICENSE)).

---

# English version

**▶ Live demo: [pricer-options.streamlit.app](https://pricer-options.streamlit.app)**

## Purpose

This project is an option pricer and risk tool for European, American, Asian and barrier options, built
in Python from my original Excel/VBA tool. It uses closed-form formulas, a binomial tree and
Monte Carlo simulation. Every numerical engine is checked against an exact formula or a
published reference value, with statistical tests (z-scores). The test suite (230+ tests)
runs in CI on Python 3.11 and 3.12.

## Methods

- **European options**: Black-Scholes-Merton with a continuous dividend yield, the five
  Greeks (vega and rho per 1 percentage point, theta per calendar day) and a put-call parity
  check. Implied volatility is recovered from a market price with Brent's method (bracketed,
  so it always converges, unlike Newton-Raphson far from the money). Monte Carlo comes in
  three versions: plain, antithetic, and with a control variate
  (discounted `S_T`, with an estimated β*).
- **American options**: the Andersen-Lake-Offengenden (2016) spectral method solves for the
  exercise boundary in about 0.4 ms and matches the premium published in the paper to 1e-7.
  It is compared with a Cox-Ross-Rubinstein tree (European and American prices from one
  backward induction, Bermudan exercise supported), a control-variate correction (American tree + BSM − European tree),
  and Longstaff-Schwartz (cubic regression on in-the-money paths, discrete exercise dates,
  standard error computed on antithetic pairs).
- **Asian options** (discrete arithmetic average, fixed strike): plain Monte Carlo,
  antithetic Monte Carlo, and the exact geometric Asian price as a control variate. The
  control variate reduces variance more than 1,000 times.
- **Barrier options** (all 8 Down/Up, In/Out, Call/Put types): Reiner-Rubinstein closed forms
  (continuous monitoring, no rebate), and Monte Carlo with a Brownian-bridge correction
  (unbiased for any time step, so one step is enough: about 150 times faster than 252 steps). Discrete monitoring is also available, with the
  Broadie-Glasserman-Kou continuity correction. In + Out = vanilla parity is checked.
- **Delta hedging**: simulated P&L of an option seller who rebalances at discrete dates, with
  realised volatility, transaction costs, VaR and expected shortfall.
- **Volatility smile**: SVI calibration, butterfly-arbitrage check, implied density
  (Breeden-Litzenberger) and skew-adjusted digital price.
- **Random numbers**: NumPy PCG64 by default, or MRG32k3a (L'Ecuyer, 1999) with Box-Muller,
  which reproduces the VBA sequence exactly (vectorised with jump-ahead).

The simulations are fully vectorised with NumPy, inputs are validated with clear error
messages, and the code is typed and documented with formulas in French docstrings.

## Excel vs Python

See the table in the French section. All closed-form values match the spreadsheet to 1e-6.
The Monte Carlo estimates fall within three standard errors of the closed-form prices.

## Getting started

```bash
python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements-dev.txt
```

```bash
python -m pytest
```

```bash
streamlit run app.py
```

```bash
jupyter notebook notebooks/demo.ipynb
```

Screenshots of the tabs are in the French section above
(`docs/img/`).

## Author

Rayane ALKHALAF · [github.com/rayanealkhalaf](https://github.com/rayanealkhalaf)

## License

MIT, © 2026 Rayane ALKHALAF.
