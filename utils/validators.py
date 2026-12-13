"""Validateurs d'entrées utilisateur et contrôles électriques."""
from typing import Tuple

def valider_float(valeur: str, nom_champ: str, min_val: float = None, max_val: float = None) -> Tuple[bool, float, str]:
    try:
        v = float(str(valeur).replace(",", ".").strip())
        if min_val is not None and v < min_val:
            return False, 0.0, f"{nom_champ} doit être >= {min_val}."
        if max_val is not None and v > max_val:
            return False, 0.0, f"{nom_champ} doit être <= {max_val}."
        return True, v, ""
    except ValueError:
        return False, 0.0, f"{nom_champ} doit être un nombre valide."

def valider_int(valeur: str, nom_champ: str, min_val: int = 1, max_val: int = None) -> Tuple[bool, int, str]:
    try:
        v = int(float(str(valeur).strip()))
        if min_val is not None and v < min_val:
            return False, 0, f"{nom_champ} doit être >= {min_val}."
        if max_val is not None and v > max_val:
            return False, 0, f"{nom_champ} doit être <= {max_val}."
        return True, v, ""
    except ValueError:
        return False, 0, f"{nom_champ} doit être un entier valide."
