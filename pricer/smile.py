"""Smile de volatilité : calibration SVI, arbitrage et densité implicite.

Black-Scholes suppose une volatilité unique ; le marché en cote une par strike.
On ajuste une courbe SVI (Gatheral, 2004) aux volatilités cotées d'une même
échéance, on vérifie qu'elle n'autorise pas d'arbitrage, et on en tire la
distribution du cours que le marché a en tête.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from scipy.optimize import lsq_linear, minimize
from scipy.special import ndtr, ndtri

from pricer.validation import valider_marche

MIN_COTATIONS = 5


@dataclass(frozen=True)
class SmileSVI:
    """Courbe SVI calibrée pour une échéance.

    Variance totale ``w = σ²T`` en fonction de ``k = ln(K/F)`` :

    .. math:: w(k) = a + b\\,\\big(ρ(k - m) + \\sqrt{(k - m)^2 + s^2}\\big)
    """

    a: float
    b: float
    rho: float
    m: float
    s: float
    F: float
    r: float
    T: float
    rmse: float  # erreur d'ajustement, en volatilité

    def variance(self, k: np.ndarray | float) -> np.ndarray:
        y = np.asarray(k, dtype=float) - self.m
        return self.a + self.b * (self.rho * y + np.sqrt(y * y + self.s**2))

    def vol(self, K: np.ndarray | float) -> np.ndarray:
        """Volatilité implicite au strike K."""
        return np.sqrt(self.variance(np.log(np.asarray(K, dtype=float) / self.F)) / self.T)

    def _derivees(self, k: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        y = k - self.m
        racine = np.sqrt(y * y + self.s**2)
        return self.variance(k), self.b * (self.rho + y / racine), self.b * self.s**2 / racine**3

    def g(self, K: np.ndarray | float) -> np.ndarray:
        """Fonction de Durrleman : le smile est sans arbitrage papillon ssi ``g ≥ 0``."""
        k = np.log(np.asarray(K, dtype=float) / self.F)
        w, w1, w2 = self._derivees(k)
        return (1.0 - 0.5 * k * w1 / w) ** 2 - 0.25 * w1**2 * (1.0 / w + 0.25) + 0.5 * w2

    def densite(self, K: np.ndarray | float) -> np.ndarray:
        """Densité risque-neutre de ``S_T`` (Breeden-Litzenberger, forme fermée).

        C'est ``e^{rT}·∂²C/∂K²`` avec les prix du smile.
        """
        K = np.asarray(K, dtype=float)
        k = np.log(K / self.F)
        w = self.variance(k)
        d2 = -k / np.sqrt(w) - 0.5 * np.sqrt(w)
        return self.g(K) * np.exp(-0.5 * d2 * d2) / (K * np.sqrt(2.0 * math.pi * w))

    def digitale_call(self, K: float) -> tuple[float, float]:
        """Option qui paie 1 si ``S_T > K`` : (prix avec smile, prix à vol plate σ(K)).

        ``−∂C/∂K`` le long du smile ajoute ``−vega × pente`` au prix de
        Black-Scholes : la vol au strike ne suffit pas, il faut aussi le skew.
        """
        k = math.log(K / self.F)
        w, w1, _ = self._derivees(np.asarray(k))
        d2 = -k / math.sqrt(w) - 0.5 * math.sqrt(w)
        actu = math.exp(-self.r * self.T)
        plate = actu * float(ndtr(d2))
        # ∂σ√T/∂K = w'/(2√w K), et F·φ(d1) = K·φ(d2).
        phi = math.exp(-0.5 * d2 * d2) / math.sqrt(2.0 * math.pi)
        return plate - actu * phi * float(w1) / (2.0 * math.sqrt(w)), plate

    def strike_delta(self, delta: float) -> float:
        """Strike du call de delta forward donné (0,25 = call 25Δ, 0,75 = put 25Δ)."""
        k = 0.0
        for _ in range(100):  # point fixe : d₁ = N⁻¹(Δ) avec la vol du strike cherché
            v = math.sqrt(float(self.variance(k)))
            nouveau = 0.5 * v * v - v * float(ndtri(delta))
            if abs(nouveau - k) < 1e-12:
                break
            k = 0.5 * (k + nouveau)
        return self.F * math.exp(k)


def calibrer_svi(
    strikes: np.ndarray, vols: np.ndarray, S: float, r: float, q: float, T: float
) -> SmileSVI:
    """Ajuste une courbe SVI aux volatilités cotées (en décimal).

    Méthode quasi explicite (Zeliade, 2009) : à ``(m, s)`` fixés, ``w`` est
    linéaire en trois coefficients, trouvés par moindres carrés sous
    contraintes. Il ne reste que deux variables à optimiser.
    """
    K, v = np.asarray(strikes, dtype=float), np.asarray(vols, dtype=float)
    if K.shape != v.shape or not np.all(np.isfinite(K) & np.isfinite(v)):
        raise ValueError("Chaque strike doit avoir une volatilité.")
    if np.unique(K).size < MIN_COTATIONS:
        raise ValueError(f"Il faut au moins {MIN_COTATIONS} strikes différents.")
    if np.any(K <= 0) or np.any(v <= 0):
        raise ValueError("Les strikes et les volatilités doivent être positifs.")
    valider_marche(S, S, r, q, float(v.mean()), T)
    F = S * math.exp((r - q) * T)
    k, w = np.log(K / F), v * v * T
    # Poids 1/(2σT) : minimiser l'écart de variance revient à minimiser l'écart de vol.
    poids = 1.0 / (2.0 * v * T)
    etendue = float(np.ptp(k))

    def lineaire(m: float, s: float) -> tuple[float, np.ndarray]:
        """Meilleurs (a, b(1+ρ)/2, b(1−ρ)/2) ≥ 0 à (m, s) fixés."""
        y = k - m
        racine = np.sqrt(y * y + s * s)
        base = np.column_stack([np.ones_like(k), racine + y, racine - y])
        # Pentes des ailes ≤ 2 (Lee, 2004) : b(1±ρ) ≤ 2.
        sol = lsq_linear(base * poids[:, None], w * poids, bounds=([0, 0, 0], [np.inf, 1, 1]))
        return float(sol.cost), sol.x

    def cout(p: np.ndarray) -> float:
        return lineaire(p[0], math.exp(p[1]))[0]

    departs = [(m, math.log(s * etendue)) for m in (0.0, 0.5 * k.max()) for s in (0.1, 0.5)]
    bornes = [(k.min() - etendue, k.max() + etendue)]
    bornes += [(math.log(0.005 * etendue), math.log(5.0 * etendue))]
    options = {"xatol": 1e-6, "fatol": 1e-14, "maxiter": 200}
    essais = [
        minimize(cout, d, method="Nelder-Mead", bounds=bornes, options=options) for d in departs
    ]
    m, s = min(essais, key=lambda e: e.fun).x
    s = math.exp(s)
    a, plus, moins = lineaire(m, s)[1]
    b = plus + moins
    rho = (plus - moins) / b if b > 0 else 0.0
    smile = SmileSVI(float(a), float(b), float(rho), float(m), s, F, r, T, 0.0)
    rmse = float(np.sqrt(np.mean((smile.vol(K) - v) ** 2)))
    return SmileSVI(float(a), float(b), float(rho), float(m), s, F, r, T, rmse)
