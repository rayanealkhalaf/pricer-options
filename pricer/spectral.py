"""Option américaine par point fixe spectral (Andersen, Lake et Offengenden, 2016).

Au lieu de discrétiser le temps en milliers de pas, on cherche directement la
frontière d'exercice ``B(τ)`` (τ = temps restant), solution d'une équation
intégrale. Elle est lisse après changement de variable : une douzaine de nœuds
de Tchebychev suffisent, là où l'arbre demande des milliers de pas pour la
même précision.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from functools import lru_cache

import numpy as np
from scipy.special import ndtr

from pricer.bsm import prix_bsm
from pricer.validation import valider_marche, valider_option

N_NOEUDS = 12  # nœuds de Tchebychev de la frontière
N_QUAD = 24  # points de Gauss-Legendre des intégrales de la frontière
N_QUAD_PRIX = 64  # points de Gauss-Legendre de la prime
MAX_ITER = 200
TOLERANCE = 1e-7  # l'erreur finale est bien plus faible : le prix est stationnaire en B


class FrontiereNonConvergee(ValueError):
    """Le point fixe n'a pas convergé, ou le cas a deux frontières (q < r < 0)."""


@dataclass(frozen=True)
class ResultatSpectral:
    """Prix américain, prime d'exercice anticipé et frontière ``S*(t)``."""

    prix: float
    prime: float
    temps: np.ndarray  # dates t (0 = aujourd'hui)
    frontiere: np.ndarray  # spot critique à chaque date (NaN si jamais d'exercice)


@lru_cache(maxsize=4)
def _quadrature(n: int) -> tuple[np.ndarray, np.ndarray]:
    """Points ``sin²θ`` et poids pour ``∫₀¹ f(x) dx``, avec θ de Gauss-Legendre.

    L'intégrande varie comme une racine carrée aux deux bornes ; en
    ``x = sin²θ`` les deux racines deviennent lisses.
    """
    y, w = np.polynomial.legendre.leggauss(n)
    theta = 0.25 * math.pi * (1.0 + y)
    return np.sin(theta) ** 2, 0.25 * math.pi * w * np.sin(2.0 * theta)


def _matrice_interpolation(x: np.ndarray) -> np.ndarray:
    """Matrice d'interpolation barycentrique des nœuds de Tchebychev vers x ∈ [0, 1].

    Elle ne dépend pas des valeurs interpolées : elle est calculée une seule
    fois, puis chaque itération du point fixe n'est qu'un produit matriciel.
    """
    noeuds = -np.cos(np.arange(N_NOEUDS + 1) * math.pi / N_NOEUDS)
    poids = (-1.0) ** np.arange(N_NOEUDS + 1)
    poids[[0, -1]] *= 0.5
    ecart = np.clip(2.0 * x - 1.0, -1.0, 1.0)[..., None] - noeuds
    exact = np.abs(ecart) < 1e-14
    rapport = poids / np.where(exact, 1.0, ecart)
    rapport = np.where(exact.any(axis=-1, keepdims=True), exact, rapport)
    return rapport / rapport.sum(axis=-1, keepdims=True)


class _Put:
    """Frontière d'exercice d'un put américain (r > 0)."""

    def __init__(self, K: float, r: float, q: float, vol: float, T: float):
        self.K, self.r, self.q, self.vol, self.T = K, r, q, vol, T
        #: Frontière juste avant l'échéance : K·min(1, r/q).
        self.limite = K * min(1.0, r / q) if q > 0 else K
        self.h = self._resoudre()

    def _d(self, tau: np.ndarray, z: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        v = self.vol * np.sqrt(tau)
        d_plus = (np.log(z) + (self.r - self.q) * tau) / v + 0.5 * v
        return d_plus, d_plus - v

    def _depuis_h(self, matrice: np.ndarray, h: np.ndarray) -> np.ndarray:
        return self.limite * np.exp(-np.sqrt(np.maximum(matrice @ h, 0.0)))

    def frontiere(self, tau: np.ndarray) -> np.ndarray:
        """``B(τ)``, reconstruite depuis ``H = ln(B/limite)²`` interpolée en √τ."""
        return self._depuis_h(_matrice_interpolation(np.sqrt(tau / self.T)), self.h)

    def _depart(self, tau: np.ndarray) -> np.ndarray:
        """Point de départ : de la limite à l'échéance vers la frontière perpétuelle."""
        b = self.r - self.q - 0.5 * self.vol**2
        theta = (-b - math.sqrt(b * b + 2.0 * self.r * self.vol**2)) / self.vol**2
        perpetuelle = min(self.K * theta / (theta - 1.0), self.limite)
        return perpetuelle + (self.limite - perpetuelle) * np.exp(-2.0 * self.vol * np.sqrt(tau))

    def _resoudre(self) -> np.ndarray:
        """Point fixe « FP-B » de l'article, aux nœuds de Tchebychev en √τ."""
        K, r, q = self.K, self.r, self.q
        z = -np.cos(np.arange(N_NOEUDS + 1) * math.pi / N_NOEUDS)
        tau = self.T * (0.5 * (1.0 + z[1:])) ** 2  # τ = 0 exclu : la limite y est connue
        x, w = _quadrature(N_QUAD)
        reste = tau[:, None] * x  # τ − u
        u = tau[:, None] - reste
        poids = tau[:, None] * w
        exp_r, exp_q = np.exp(r * u) * poids, np.exp(q * u) * poids
        matrice = _matrice_interpolation(np.sqrt(u / self.T))
        b = self._depart(tau)
        for _ in range(MAX_ITER):
            h = np.concatenate([[0.0], np.log(b / self.limite) ** 2])
            d_plus, d_moins = self._d(reste, b[:, None] / self._depuis_h(matrice, h))
            dk_plus, dk_moins = self._d(tau, b / K)
            num = ndtr(dk_moins) + r * (exp_r * ndtr(d_moins)).sum(axis=1)
            den = ndtr(dk_plus) + q * (exp_q * ndtr(d_plus)).sum(axis=1)
            with np.errstate(all="ignore"):
                nouveau = K * np.exp(-(r - q) * tau) * num / den
            if not np.all(np.isfinite(nouveau) & (nouveau > 0)):
                break
            nouveau = np.minimum(nouveau, self.limite)
            ecart = np.max(np.abs(nouveau - b)) / K
            b = nouveau
            if ecart < TOLERANCE:
                return np.concatenate([[0.0], np.log(b / self.limite) ** 2])
        raise FrontiereNonConvergee("La frontière d'exercice n'a pas convergé.")

    def prime(self, S: float) -> float:
        """Prime d'exercice anticipé : intérêts gagnés sur K moins dividendes perdus."""
        x, w = _quadrature(N_QUAD_PRIX)
        reste = self.T * x
        d_plus, d_moins = self._d(reste, S / self.frontiere(self.T - reste))
        flux = self.r * self.K * np.exp(-self.r * reste) * ndtr(-d_moins) - self.q * S * np.exp(
            -self.q * reste
        ) * ndtr(-d_plus)
        return float(np.sum(self.T * w * flux))


def americaine_spectrale(
    S: float, K: float, r: float, q: float, vol: float, T: float, option: str = "put"
) -> ResultatSpectral:
    """Prix d'une option américaine (exercice continu), à environ 1e-6 près.

    La prime d'exercice anticipé du put est l'intégrale (Kim, 1990) :

    .. math::

        \\int_0^T rK e^{-r(T-u)} N(-d_-) - qS e^{-q(T-u)} N(-d_+) \\, du

    avec ``d±`` évalués en ``S/B(u)``. La frontière ``B`` est calculée une fois ;
    ensuite le prix ne coûte qu'une intégrale.

    Le call se ramène au put par la symétrie de McDonald-Schroder :
    ``C(S, K, r, q) = P(K, S, q, r)``, et sa frontière vaut ``S·K / B``.

    Raises:
        FrontiereNonConvergee: si le point fixe échoue ou s'il existe deux
            frontières (taux négatifs) ; utiliser alors l'arbre.
    """
    valider_marche(S, K, r, q, vol, T)
    est_call = valider_option(option)
    s, k, taux, div = (K, S, q, r) if est_call else (S, K, r, q)
    europeenne = prix_bsm(S, K, r, q, vol, T, option)
    temps = T * (1.0 - np.linspace(0.0, 1.0, 101) ** 2)[::-1]
    if taux <= 0.0:
        if div < taux:
            raise FrontiereNonConvergee("Deux frontières d'exercice : utiliser l'arbre.")
        # Attendre rapporte toujours au moins autant qu'exercer : pas de prime.
        return ResultatSpectral(europeenne, 0.0, temps, np.full(temps.size, np.nan))
    put = _Put(k, taux, div, vol, T)
    b = put.frontiere(T - temps)
    frontiere = K * k / b if est_call else b
    intrinseque = max(k - s, 0.0)
    prix = intrinseque if s <= b[0] else max(europeenne + put.prime(s), intrinseque)
    return ResultatSpectral(prix, prix - europeenne, temps, frontiere)
