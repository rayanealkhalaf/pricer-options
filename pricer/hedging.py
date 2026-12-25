"""Couverture en delta d'une option vendue : ce que coûte la vraie vie.

Black-Scholes suppose une couverture continue, gratuite, à volatilité connue.
Ici on vend l'option au prix ``σ`` implicite, puis on la couvre à dates
discrètes alors que le cours suit une autre volatilité, avec des frais. Le
P&L final n'est plus nul : il a une distribution.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from scipy.special import ndtr

from pricer.bsm import prix_bsm
from pricer.greeks import grecques_bsm
from pricer.monte_carlo import simuler_trajectoires
from pricer.rng import Methode
from pricer.validation import valider_entier, valider_marche, valider_nombre, valider_option


@dataclass(frozen=True)
class ResultatCouverture:
    """P&L final (à l'échéance) du vendeur couvert, un par trajectoire."""

    pnl: np.ndarray
    prime: float
    frais_moyens: float
    ecart_type_theorique: float  # approximation de Derman-Kamal, sans frais
    spots: np.ndarray  # spot final de chaque trajectoire

    @property
    def moyenne(self) -> float:
        return float(self.pnl.mean())

    @property
    def ecart_type(self) -> float:
        return float(self.pnl.std(ddof=1))

    def var(self, niveau: float = 0.95) -> float:
        """Value-at-Risk : perte dépassée dans ``1 − niveau`` des cas."""
        return float(-np.quantile(self.pnl, 1.0 - niveau))

    def es(self, niveau: float = 0.95) -> float:
        """Expected shortfall : perte moyenne au-delà de la VaR."""
        seuil = -self.var(niveau)
        return float(-self.pnl[self.pnl <= seuil].mean())


def simuler_couverture(
    S: float,
    K: float,
    r: float,
    q: float,
    vol: float,
    T: float,
    vol_realisee: float | None = None,
    n_reequilibrages: int = 52,
    frais: float = 0.0,
    option: str = "call",
    n_sim: int = 5_000,
    graine: int | None = None,
    generateur: Methode = "pcg64",
) -> ResultatCouverture:
    """Vend une option au prix BSM(σ) et la couvre en delta jusqu'à l'échéance.

    À chaque date, le portefeuille détient ``Δ(σ)`` titres et le reste en cash
    rémunéré à ``r`` ; les titres versent le dividende ``q``. À l'échéance :

    .. math:: P\\&L = \\text{cash}_T + Δ\\,S_T - \\text{payoff}(S_T)

    Deux résultats classiques se lisent directement :

    - couverture à la bonne volatilité : la moyenne est nulle et l'écart-type
      décroît en ``1/√n`` (Derman et Kamal, 1999)
      ``≈ \\sqrt{π/4} · 𝒱 · σ / \\sqrt{n}`` ;
    - volatilité réalisée ``σ_r`` différente : le P&L vaut environ
      ``∫ ½ Γ S² (σ² − σ_r²) dt``. Le vendeur gagne si le marché bouge moins
      que ce que l'option a été payée.

    Args:
        vol: volatilité implicite (prix de vente et deltas).
        vol_realisee: volatilité du cours simulé (``None`` : égale à ``vol``).
        n_reequilibrages: nombre d'ajustements du delta sur la vie de l'option.
        frais: coût proportionnel au montant échangé (0,001 = 10 pb).
    """
    valider_marche(S, K, r, q, vol, T)
    est_call = valider_option(option)
    vol_r = vol if vol_realisee is None else vol_realisee
    n = valider_entier(n_reequilibrages, 1, 2_000, "Le nombre de rééquilibrages")
    n_sim = valider_entier(n_sim, 100, 100_000, "Le nombre de simulations")
    frais = valider_nombre(frais, "Les frais")
    if not 0.0 <= frais <= 0.1:
        raise ValueError("Les frais doivent être entre 0 et 10 %.")

    temps = np.linspace(0.0, T, n + 1)
    dt = T / n
    # Transposé : une ligne par date, contiguë en mémoire.
    s = simuler_trajectoires(S, r, q, vol_r, temps, n_sim, graine, generateur).T
    reste = (T - temps[:-1])[:, None]
    v = vol * np.sqrt(reste)
    d1 = (np.log(s[:-1] / K) + (r - q + 0.5 * vol * vol) * reste) / v
    delta = np.exp(-q * reste) * (ndtr(d1) if est_call else -ndtr(-d1))

    prime = prix_bsm(S, K, r, q, vol, T, option)
    # Flux de chaque date, capitalisés jusqu'à T.
    capital = np.exp(r * reste)
    achats = np.diff(delta, axis=0, prepend=0.0)
    couts = frais * np.abs(achats) * s[:-1]
    dividendes = delta * s[:-1] * math.expm1(q * dt)  # détachés en fin de période
    couts_finaux = (capital * couts).sum(axis=0) + frais * np.abs(delta[-1]) * s[-1]
    cash = prime * math.exp(r * T) - (capital * achats * s[:-1]).sum(axis=0)
    # Le dividende d'une période se reçoit en titres : q s'applique au cours final.
    croissance = s[1:] / s[:-1]
    cash += (capital * math.exp(-r * dt) * dividendes * croissance).sum(axis=0)
    payoff = np.maximum(s[-1] - K, 0.0) if est_call else np.maximum(K - s[-1], 0.0)
    pnl = cash + delta[-1] * s[-1] - payoff - couts_finaux

    vega = grecques_bsm(S, K, r, q, vol, T, option).vega * 100.0
    theorique = math.sqrt(math.pi / 4.0) * vega * vol / math.sqrt(n) * math.exp(r * T)
    return ResultatCouverture(pnl, prime, float(couts_finaux.mean()), theorique, s[-1])
