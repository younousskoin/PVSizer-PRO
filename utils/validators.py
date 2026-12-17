
"""Validateurs d'entrées utilisateur et contrôles électriques."""

import math
from typing import Any, Optional, Tuple


def valider_float(
    valeur: Any,
    nom_champ: str,
    min_val: Optional[float] = None,
    max_val: Optional[float] = None,
) -> Tuple[bool, float, str]:
    if isinstance(valeur, bool) or valeur is None:
        return False, 0.0, f"{nom_champ} doit être un nombre valide."
    try:
        v = float(str(valeur).replace(",", ".").strip())
    except (TypeError, ValueError):
        return False, 0.0, f"{nom_champ} doit être un nombre valide."

    if not math.isfinite(v):
        return False, 0.0, f"{nom_champ} doit être un nombre fini valide."
    if min_val is not None and v < min_val:
        return False, 0.0, f"{nom_champ} doit être >= {min_val}."
    if max_val is not None and v > max_val:
        return False, 0.0, f"{nom_champ} doit être <= {max_val}."
    return True, v, ""


def valider_int(
    valeur: Any,
    nom_champ: str,
    min_val: Optional[int] = 1,
    max_val: Optional[int] = None,
    autoriser_decimal_tronque: bool = False,
) -> Tuple[bool, int, str]:
    if isinstance(valeur, bool) or valeur is None:
        return False, 0, f"{nom_champ} doit être un entier valide."
    texte = str(valeur).replace(",", ".").strip()
    try:
        f_val = float(texte)
    except (TypeError, ValueError):
        return False, 0, f"{nom_champ} doit être un entier valide."

    if not math.isfinite(f_val):
        return False, 0, f"{nom_champ} doit être un entier valide."
    if not autoriser_decimal_tronque and not f_val.is_integer():
        return False, 0, f"{nom_champ} doit être un entier valide."

    v = int(f_val)
    if min_val is not None and v < min_val:
        return False, 0, f"{nom_champ} doit être >= {min_val}."
    if max_val is not None and v > max_val:
        return False, 0, f"{nom_champ} doit être <= {max_val}."
    return True, v, ""