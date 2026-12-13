"""Sauvegarde et chargement des projets PV au format JSON."""
import os
import json
import re
from typing import List
from config.settings import PROJECTS_DIR
from models.projet import ProjetPV

def _sanitize_filename(name: str) -> str:
    clean = re.sub(r"[^a-zA-Z0-9_\- ]", "", name).strip().replace(" ", "_")
    return clean if clean else "projet_pv"

def sauvegarder_projet(projet: ProjetPV) -> str:
    os.makedirs(PROJECTS_DIR, exist_ok=True)
    filename = f"{_sanitize_filename(projet.nom_projet)}.json"
    filepath = os.path.join(PROJECTS_DIR, filename)
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(projet.to_dict(), f, indent=4, ensure_ascii=False)
    return filepath

def charger_projet(filepath: str) -> ProjetPV:
    with open(filepath, "r", encoding="utf-8") as f:
        data = json.load(f)
    return ProjetPV.from_dict(data)

def lister_projets() -> List[str]:
    os.makedirs(PROJECTS_DIR, exist_ok=True)
    return sorted([
        os.path.join(PROJECTS_DIR, f)
        for f in os.listdir(PROJECTS_DIR)
        if f.endswith(".json")
    ])
