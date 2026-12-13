"""Gestion de la session utilisateur, authentification locale et préférences de l'application."""
import hashlib
import json
import os
from datetime import datetime
from typing import Dict, Any, Tuple
from config.settings import BASE_DIR

SESSION_FILE = os.path.join(BASE_DIR, "config", "session_prefs.json")

DEFAULT_PREFS = {
    "theme": "Clair",
    "langue": "Français",
    "unite_systeme": "Métrique (SI)",
    "auto_sauvegarde": False,
    "derniere_mise_a_jour": None,
}


def _hash_password(password: str, salt: str = "PVSizer_PRO_Salt_v9") -> str:
    return hashlib.sha256(f"{salt}:{password}".encode("utf-8")).hexdigest()


def charger_etat_session() -> Dict[str, Any]:
    """Charge l'état de session et les préférences enregistrées."""
    etat = {
        "utilisateur_connecte": None,
        "comptes": {
            "ingenieur": {
                "nom_complet": "Ingénieur PV",
                "role": "Ingénieur Études Solaires",
                "organisation": "Bureau d'Études Énergétiques",
                "password_hash": _hash_password("pvsizer123"),
            }
        },
        "preferences": dict(DEFAULT_PREFS),
        "historique_connexions": [],
    }
    if os.path.exists(SESSION_FILE):
        try:
            with open(SESSION_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                etat["utilisateur_connecte"] = data.get("utilisateur_connecte")
                if isinstance(data.get("comptes"), dict) and data["comptes"]:
                    etat["comptes"].update(data["comptes"])
                if isinstance(data.get("preferences"), dict):
                    etat["preferences"].update(data["preferences"])
                if isinstance(data.get("historique_connexions"), list):
                    etat["historique_connexions"] = data["historique_connexions"][-20:]
        except Exception:
            pass
    return etat


def sauvegarder_etat_session(etat: Dict[str, Any]) -> str:
    """Enregistre l'état de session et les préférences dans un fichier JSON."""
    os.makedirs(os.path.dirname(SESSION_FILE), exist_ok=True)
    payload = {
        "utilisateur_connecte": etat.get("utilisateur_connecte"),
        "comptes": etat.get("comptes", {}),
        "preferences": etat.get("preferences", dict(DEFAULT_PREFS)),
        "historique_connexions": etat.get("historique_connexions", [])[-20:],
    }
    with open(SESSION_FILE, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=4, ensure_ascii=False)
    return SESSION_FILE


def connecter_utilisateur(
    etat: Dict[str, Any],
    identifiant: str,
    mot_de_passe: str,
    nom_complet: str = "",
    organisation: str = "",
    creer_si_absent: bool = True,
) -> Tuple[bool, str]:
    """Authentifie un utilisateur ou crée un profil local si demandé."""
    ident = identifiant.strip().lower()
    if not ident:
        return False, "Veuillez saisir un identifiant ou une adresse e-mail."
    if not mot_de_passe:
        return False, "Veuillez saisir un mot de passe."

    comptes = etat.setdefault("comptes", {})
    pwd_hash = _hash_password(mot_de_passe)

    if ident in comptes:
        if comptes[ident].get("password_hash") != pwd_hash:
            return False, "Mot de passe incorrect pour cet identifiant."
        if nom_complet.strip():
            comptes[ident]["nom_complet"] = nom_complet.strip()
        if organisation.strip():
            comptes[ident]["organisation"] = organisation.strip()
    else:
        if not creer_si_absent:
            return False, "Compte introuvable."
        comptes[ident] = {
            "nom_complet": nom_complet.strip() or identifiant.strip(),
            "role": "Utilisateur PVSizer PRO",
            "organisation": organisation.strip() or "Étude Photovoltaïque",
            "password_hash": pwd_hash,
        }

    profil = comptes[ident]
    session_active = {
        "identifiant": ident,
        "nom_complet": profil.get("nom_complet", identifiant.strip()),
        "role": profil.get("role", "Utilisateur PVSizer PRO"),
        "organisation": profil.get("organisation", ""),
        "connecte_le": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }
    etat["utilisateur_connecte"] = session_active
    etat.setdefault("historique_connexions", []).append({
        "identifiant": ident,
        "nom_complet": session_active["nom_complet"],
        "date": session_active["connecte_le"],
        "action": "connexion",
    })
    sauvegarder_etat_session(etat)
    return True, f"Connecté en tant que {session_active['nom_complet']}."


def deconnecter_utilisateur(etat: Dict[str, Any]) -> None:
    """Déconnecte l'utilisateur courant et enregistre l'événement."""
    courant = etat.get("utilisateur_connecte")
    if courant:
        etat.setdefault("historique_connexions", []).append({
            "identifiant": courant.get("identifiant", ""),
            "nom_complet": courant.get("nom_complet", ""),
            "date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "action": "déconnexion",
        })
    etat["utilisateur_connecte"] = None
    sauvegarder_etat_session(etat)


def mettre_a_jour_preferences(etat: Dict[str, Any], nouvelles_prefs: Dict[str, Any]) -> Dict[str, Any]:
    """Met à jour et sauvegarde les préférences de l'application."""
    prefs = etat.setdefault("preferences", dict(DEFAULT_PREFS))
    prefs.update(nouvelles_prefs)
    prefs["derniere_mise_a_jour"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    sauvegarder_etat_session(etat)
    return prefs
