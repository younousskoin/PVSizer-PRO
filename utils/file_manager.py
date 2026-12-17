"""Sauvegarde et chargement des projets PV au format JSON."""

import json
import os
import re
import tempfile
from typing import List
from config.settings import PROJECTS_DIR
from models.projet import ProjetPV


def _sanitize_filename(name: str) -> str:
    clean = re.sub(r"[^a-zA-Z0-9_\-\s]", "", str(name or "")).strip()
    clean = re.sub(r"\s+", "_", clean)
    return clean if clean else "projet_pv"


def sauvegarder_projet(projet: ProjetPV) -> str:
    os.makedirs(PROJECTS_DIR, exist_ok=True)
    filename = f"{_sanitize_filename(projet.nom_projet)}.json"
    filepath = os.path.join(PROJECTS_DIR, filename)

    fd, tmp_path = tempfile.mkstemp(prefix=".tmp_", suffix=".json", dir=PROJECTS_DIR)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(projet.to_dict(), f, indent=4, ensure_ascii=False)
        os.replace(tmp_path, filepath)
    except Exception:
        if os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass
        raise
    return filepath


def charger_projet(filepath: str) -> ProjetPV:
    if not filepath or not os.path.exists(filepath):
        raise FileNotFoundError(f"Fichier projet introuvable : {filepath}")
    with open(filepath, "r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise ValueError("Le contenu du fichier projet JSON doit être un objet.")
    return ProjetPV.from_dict(data)


def lister_projets() -> List[str]:
    os.makedirs(PROJECTS_DIR, exist_ok=True)
    fichiers: List[str] = []
    for f in os.listdir(PROJECTS_DIR):
        chemin = os.path.join(PROJECTS_DIR, f)
        if f.lower().endswith(".json") and os.path.isfile(chemin):
            fichiers.append(chemin)
    return sorted(fichiers)