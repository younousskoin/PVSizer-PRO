"""Gestionnaire de lecture/écriture des bases techniques Excel (.xlsx)."""

from typing import Any, Dict, List
import os
import openpyxl


def lire_feuille_excel(filepath: str) -> List[Dict[str, Any]]:
    if not filepath or not os.path.exists(filepath):
        return []

    wb = openpyxl.load_workbook(filepath, data_only=True, read_only=True)
    try:
        ws = wb.active
        if ws is None:
            return []
        rows = list(ws.iter_rows(values_only=True))
        if len(rows) < 2:
            return []

        raw_headers = rows[0]
        headers: List[str] = []
        for idx, h in enumerate(raw_headers):
            nom = str(h).strip() if h is not None and str(h).strip() else f"Colonne_{idx + 1}"
            if nom in headers:
                nom = f"{nom}_{idx + 1}"
            headers.append(nom)

        nb_cols = len(headers)
        result: List[Dict[str, Any]] = []
        for row in rows[1:]:
            if row is None or all(cell is None for cell in row):
                continue
            valeurs = list(row[:nb_cols])
            if len(valeurs) < nb_cols:
                valeurs.extend([None] * (nb_cols - len(valeurs)))
            result.append(dict(zip(headers, valeurs)))
        return result
    finally:
        wb.close()


def ajouter_ligne_excel(filepath: str, row_values: List[Any]) -> bool:
    if not filepath or not os.path.exists(filepath):
        return False

    wb = openpyxl.load_workbook(filepath)
    try:
        ws = wb.active
        if ws is None:
            return False
        ws.append(list(row_values))
        wb.save(filepath)
        return True
    finally:
        wb.close()