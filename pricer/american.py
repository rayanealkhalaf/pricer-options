"""Prix américain de référence : méthode spectrale, ou arbre si elle ne s'applique pas."""

from __future__ import annotations

from pricer.spectral import FrontiereNonConvergee, ResultatSpectral, americaine_spectrale
from pricer.trees import americaine_crr_controle


def americaine_reference(
    S: float, K: float, r: float, q: float, vol: float, T: float
) -> tuple[float, float, ResultatSpectral | None]:
    """``(call, put, détail spectral du put)`` ; le détail vaut ``None`` si l'arbre a servi."""
    try:
        put = americaine_spectrale(S, K, r, q, vol, T, "put")
        return americaine_spectrale(S, K, r, q, vol, T, "call").prix, put.prix, put
    except FrontiereNonConvergee:
        arbre = americaine_crr_controle(S, K, r, q, vol, T, 2_000)
        return arbre.cv_call, arbre.cv_put, None
