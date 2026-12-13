"""Gestionnaire de lecture/écriture des bases techniques Excel (.xlsx)."""
import os
import openpyxl
from typing import List, Dict, Any

def lire_feuille_excel(filepath: str) -> List[Dict[str, Any]]:
    if not os.path.exists(filepath):
        return []
    wb = openpyxl.load_workbook(filepath, data_only=True)
    ws = wb.active
    rows = list(ws.iter_rows(values_only=True))
    if len(rows) < 2:
        return []
    headers = [str(h).strip() for h in rows[0]]
    result = []
    for row in rows[1:]:
        if all(cell is None for cell in row):
            continue
        item = {}
        for h, val in zip(headers, row):
            item[h] = val
        result.append(item)
    return result

def ajouter_ligne_excel(filepath: str, row_values: List[Any]) -> bool:
    if not os.path.exists(filepath):
        return False
    wb = openpyxl.load_workbook(filepath)
    ws = wb.active
    ws.append(row_values)
    wb.save(filepath)
    return True
