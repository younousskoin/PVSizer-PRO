"""Gestion de la session utilisateur, authentification locale et préférences de l'application."""

from datetime import datetime, timedelta
from email.message import EmailMessage
import hashlib
import hmac
import json
import os
import re
import secrets
import smtplib
import ssl
import tempfile
from typing import Any, Dict, Optional, Tuple
import uuid

from config.settings import BASE_DIR

SESSION_FILE = os.path.join(BASE_DIR, "config", "session_prefs.json")
SESSION_TTL_MINUTES = 240
ACTIVITY_WRITE_INTERVAL_SECONDS = 60
VALIDATION_CODE_TTL_MINUTES = 15
VALIDATION_CODE_MAX_ATTEMPTS = 5
LEGACY_SALT = "PVSizer_PRO_Salt_v9"

DEFAULT_PREFS: Dict[str, Any] = {
    "theme": "Clair",
    "langue": "Français",
    "unite_systeme": "Métrique (SI)",
    "densite": "Confortable",
    "taille_police": "Standard",
    "auto_sauvegarde": False,
    "derniere_mise_a_jour": None,
}


def _now_str() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _parse_dt(val: Optional[str]) -> Optional[datetime]:
    if not val:
        return None
    try:
        return datetime.strptime(val, "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return None


def _hash_password(password: str) -> str:
    """Génère un hash PBKDF2 salé aléatoirement (format: pbkdf2$iterations$salt$hash)."""
    iterations = 120_000
    salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        iterations,
    ).hex()
    return f"pbkdf2${iterations}${salt}${dk}"


def _verify_password(password: str, stored_hash: str) -> bool:
    """Vérifie un mot de passe contre un hash PBKDF2 ou l'ancien format SHA-256."""
    if not isinstance(stored_hash, str) or not stored_hash:
        return False

    if stored_hash.startswith("pbkdf2$"):
        parts = stored_hash.split("$", 3)
        if len(parts) != 4:
            return False
        _, iter_str, salt, expected_hex = parts
        try:
            iterations = int(iter_str)
        except ValueError:
            return False
        computed_hex = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            salt.encode("utf-8"),
            iterations,
        ).hex()
        return hmac.compare_digest(computed_hex, expected_hex)

    legacy_hex = hashlib.sha256(f"{LEGACY_SALT}:{password}".encode("utf-8")).hexdigest()
    return hmac.compare_digest(legacy_hex, stored_hash)


def _hash_code(code: str) -> str:
    """Hache un code de validation à usage unique."""
    nettoye = (code or "").strip()
    return hashlib.sha256(f"{LEGACY_SALT}:code:{nettoye}".encode("utf-8")).hexdigest()


def _purger_sessions_expirees(sessions: Dict[str, Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    if not isinstance(sessions, dict):
        return {}
    limite = datetime.now() - timedelta(minutes=SESSION_TTL_MINUTES)
    propres: Dict[str, Dict[str, Any]] = {}
    for sid, info in sessions.items():
        if not isinstance(info, dict):
            continue
        last_dt = _parse_dt(info.get("derniere_activite") or info.get("connecte_le"))
        if last_dt is None or last_dt >= limite:
            propres[sid] = dict(info)
    return propres


def _purger_codes_expires(codes: Dict[str, Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    if not isinstance(codes, dict):
        return {}
    maintenant = datetime.now()
    propres: Dict[str, Dict[str, Any]] = {}
    for ident, info in codes.items():
        if not isinstance(ident, str) or not isinstance(info, dict):
            continue
        exp_dt = _parse_dt(info.get("expire_le"))
        if exp_dt is None or exp_dt > maintenant:
            propres[ident.strip().lower()] = dict(info)
    return propres


def _default_comptes() -> Dict[str, Dict[str, Any]]:
    return {
        "ingenieur": {
            "nom_complet": "Ingénieur PV",
            "role": "Ingénieur Études Solaires",
            "organisation": "Bureau d'Études Énergétiques",
            "password_hash": _hash_password("pvsizer123"),
        }
    }


def charger_etat_session() -> Dict[str, Any]:
    """Charge les comptes, préférences, historique, sessions actives et codes de validation."""
    etat: Dict[str, Any] = {
        "utilisateur_connecte": None,
        "session_id": None,
        "comptes": _default_comptes(),
        "preferences": dict(DEFAULT_PREFS),
        "historique_connexions": [],
        "sessions_actives": {},
        "codes_validation": {},
    }

    if os.path.exists(SESSION_FILE):
        try:
            with open(SESSION_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                if isinstance(data.get("comptes"), dict) and data["comptes"]:
                    for k, v in data["comptes"].items():
                        if isinstance(k, str) and isinstance(v, dict):
                            etat["comptes"][k.strip().lower()] = dict(v)
                if isinstance(data.get("preferences"), dict):
                    etat["preferences"].update(data["preferences"])
                if isinstance(data.get("historique_connexions"), list):
                    etat["historique_connexions"] = [
                        item for item in data["historique_connexions"] if isinstance(item, dict)
                    ][-50:]
                if isinstance(data.get("sessions_actives"), dict):
                    etat["sessions_actives"] = _purger_sessions_expirees(data["sessions_actives"])
                if isinstance(data.get("codes_validation"), dict):
                    etat["codes_validation"] = _purger_codes_expires(data["codes_validation"])
        except Exception:
            pass

    return etat


def sauvegarder_etat_session(etat: Optional[Dict[str, Any]] = None) -> str:
    """Enregistre les comptes, préférences, historique, sessions et codes sur disque de façon atomique."""
    courant_disque = charger_etat_session()
    source = etat if isinstance(etat, dict) else {}

    comptes = source.get("comptes") if isinstance(source.get("comptes"), dict) else courant_disque["comptes"]
    preferences = dict(DEFAULT_PREFS)
    if isinstance(courant_disque.get("preferences"), dict):
        preferences.update(courant_disque["preferences"])
    if isinstance(source.get("preferences"), dict):
        preferences.update(source["preferences"])

    historique = (
        source.get("historique_connexions")
        if isinstance(source.get("historique_connexions"), list)
        else courant_disque["historique_connexions"]
    )
    sessions_brutes = (
        source.get("sessions_actives")
        if isinstance(source.get("sessions_actives"), dict)
        else courant_disque["sessions_actives"]
    )
    codes_bruts = (
        source.get("codes_validation")
        if isinstance(source.get("codes_validation"), dict)
        else courant_disque["codes_validation"]
    )

    sessions = _purger_sessions_expirees(sessions_brutes)
    codes = _purger_codes_expires(codes_bruts)

    if isinstance(etat, dict):
        etat["sessions_actives"] = sessions
        etat["codes_validation"] = codes

    dossier = os.path.dirname(SESSION_FILE)
    os.makedirs(dossier, exist_ok=True)

    payload = {
        "comptes": comptes,
        "preferences": preferences,
        "historique_connexions": [x for x in historique if isinstance(x, dict)][-50:],
        "sessions_actives": sessions,
        "codes_validation": codes,
    }

    fd, tmp_path = tempfile.mkstemp(prefix=".tmp_session_", suffix=".json", dir=dossier)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=4, ensure_ascii=False)
        os.replace(tmp_path, SESSION_FILE)
    except Exception:
        if os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass
        raise

    return SESSION_FILE


def connecter_utilisateur(
    etat: Dict[str, Any],
    identifiant: str,
    mot_de_passe: str,
    nom_complet: str = "",
    organisation: str = "",
    creer_si_absent: bool = True,
    session_id: Optional[str] = None,
) -> Tuple[bool, str]:
    """Authentifie un utilisateur et crée/met à jour uniquement SA session."""
    if not isinstance(etat, dict):
        return False, "État de session invalide."

    ident = (identifiant or "").strip().lower()
    if not ident:
        return False, "Veuillez saisir un identifiant ou une adresse e-mail."
    if not mot_de_passe:
        return False, "Veuillez saisir un mot de passe."

    disque = charger_etat_session()
    comptes = dict(disque.get("comptes", {}))
    if isinstance(etat.get("comptes"), dict):
        for k, v in etat["comptes"].items():
            if isinstance(k, str) and isinstance(v, dict):
                comptes[k.strip().lower()] = dict(v)

    if ident in comptes:
        stored_hash = comptes[ident].get("password_hash", "")
        if not _verify_password(mot_de_passe, stored_hash):
            return False, "Mot de passe incorrect pour cet identifiant."
        if not str(stored_hash).startswith("pbkdf2$"):
            comptes[ident]["password_hash"] = _hash_password(mot_de_passe)
        if nom_complet and nom_complet.strip():
            comptes[ident]["nom_complet"] = nom_complet.strip()
        if organisation and organisation.strip():
            comptes[ident]["organisation"] = organisation.strip()
    else:
        if not creer_si_absent:
            return False, "Compte introuvable."
        comptes[ident] = {
            "nom_complet": (nom_complet or "").strip() or identifiant.strip(),
            "role": "Utilisateur PVSizer PRO",
            "organisation": (organisation or "").strip() or "Étude Photovoltaïque",
            "password_hash": _hash_password(mot_de_passe),
        }

    sid = session_id or etat.get("session_id") or uuid.uuid4().hex
    now = _now_str()
    profil = comptes[ident]

    session_active = {
        "session_id": sid,
        "identifiant": ident,
        "nom_complet": profil.get("nom_complet", identifiant.strip()),
        "role": profil.get("role", "Utilisateur PVSizer PRO"),
        "organisation": profil.get("organisation", ""),
        "connecte_le": now,
        "derniere_activite": now,
    }

    sessions = _purger_sessions_expirees(disque.get("sessions_actives", {}))
    if isinstance(etat.get("sessions_actives"), dict):
        sessions.update(_purger_sessions_expirees(etat["sessions_actives"]))
    sessions[sid] = dict(session_active)

    codes = _purger_codes_expires(disque.get("codes_validation", {}))
    if isinstance(etat.get("codes_validation"), dict):
        codes.update(_purger_codes_expires(etat["codes_validation"]))

    historique = list(disque.get("historique_connexions", []))
    historique.append({
        "session_id": sid[:8],
        "identifiant": ident,
        "nom_complet": session_active["nom_complet"],
        "date": now,
        "action": "connexion",
    })

    etat["comptes"] = comptes
    etat["preferences"] = disque.get("preferences", etat.get("preferences", dict(DEFAULT_PREFS)))
    etat["session_id"] = sid
    etat["utilisateur_connecte"] = dict(session_active)
    etat["sessions_actives"] = sessions
    etat["codes_validation"] = codes
    etat["historique_connexions"] = historique[-50:]

    sauvegarder_etat_session(etat)
    return True, f"Connecté en tant que {session_active['nom_complet']}."


def demander_code_validation(
    etat: Dict[str, Any],
    identifiant: str,
    ttl_minutes: int = VALIDATION_CODE_TTL_MINUTES,
) -> Tuple[bool, str, Optional[str]]:
    """Génère un code de validation à 6 chiffres valable `ttl_minutes` minutes."""
    if not isinstance(etat, dict):
        return False, "État de session invalide.", None

    ident = (identifiant or "").strip().lower()
    if not ident:
        return False, "Veuillez saisir l'adresse e-mail du compte.", None

    disque = charger_etat_session()
    comptes = dict(disque.get("comptes", {}))
    if isinstance(etat.get("comptes"), dict):
        for k, v in etat["comptes"].items():
            if isinstance(k, str) and isinstance(v, dict):
                comptes.setdefault(k.strip().lower(), dict(v))

    if ident not in comptes or not isinstance(comptes[ident], dict):
        return False, "Aucun compte trouvé pour cette adresse e-mail.", None

    duree = max(1, int(ttl_minutes))
    code_clair = f"{secrets.randbelow(1_000_000):06d}"
    now = _now_str()
    expire_le = (datetime.now() + timedelta(minutes=duree)).strftime("%Y-%m-%d %H:%M:%S")

    codes = _purger_codes_expires(disque.get("codes_validation", {}))
    if isinstance(etat.get("codes_validation"), dict):
        codes.update(_purger_codes_expires(etat["codes_validation"]))

    codes[ident] = {
        "code_hash": _hash_code(code_clair),
        "cree_le": now,
        "expire_le": expire_le,
        "tentatives": 0,
    }

    sessions = _purger_sessions_expirees(disque.get("sessions_actives", {}))
    if isinstance(etat.get("sessions_actives"), dict):
        sessions.update(_purger_sessions_expirees(etat["sessions_actives"]))

    etat["comptes"] = comptes
    etat["codes_validation"] = codes
    etat["sessions_actives"] = sessions
    etat["preferences"] = disque.get("preferences", etat.get("preferences", dict(DEFAULT_PREFS)))
    etat["historique_connexions"] = disque.get("historique_connexions", etat.get("historique_connexions", []))

    sauvegarder_etat_session(etat)
    return True, f"Code de validation généré (valable {duree} min).", code_clair


def _read_secret_value(keys: Tuple[str, ...], default: str = "") -> str:
    """Lit une valeur depuis os.environ puis st.secrets (racine ou section [smtp])."""
    for key in keys:
        val = os.getenv(key)
        if val is not None and str(val).strip() != "":
            return str(val).strip()

    try:
        import streamlit as st
        secrets_obj = getattr(st, "secrets", None)
        if secrets_obj is not None:
            for key in keys:
                if key in secrets_obj:
                    val = secrets_obj[key]
                    if val is not None and str(val).strip() != "":
                        return str(val).strip()

            smtp_section = secrets_obj.get("smtp") if hasattr(secrets_obj, "get") else None
            if isinstance(smtp_section, dict) or (smtp_section is not None and hasattr(smtp_section, "get")):
                for key in keys:
                    val = smtp_section.get(key)
                    if val is not None and str(val).strip() != "":
                        return str(val).strip()
    except Exception:
        pass

    return default


def _parse_bool_flag(raw: str, default: bool) -> bool:
    val = (raw or "").strip().lower()
    if not val:
        return default
    return val in ("1", "true", "yes", "oui", "on")


def _get_smtp_config() -> Dict[str, Any]:
    """Récupère la configuration SMTP depuis l'environnement ou st.secrets."""
    port_raw = _read_secret_value(("PVSIZER_SMTP_PORT", "port", "SMTP_PORT"), "587")
    try:
        port = int(port_raw)
    except ValueError:
        port = 587

    use_ssl = _parse_bool_flag(
        _read_secret_value(("PVSIZER_SMTP_SSL", "ssl", "SMTP_SSL"), ""),
        port == 465,
    )
    use_starttls = _parse_bool_flag(
        _read_secret_value(("PVSIZER_SMTP_STARTTLS", "PVSIZER_SMTP_TLS", "tls", "starttls"), ""),
        not use_ssl,
    )

    username = _read_secret_value(("PVSIZER_SMTP_USER", "utilisateur", "user", "SMTP_USER"), "")
    password = _read_secret_value(("PVSIZER_SMTP_PASSWORD", "mot_de_passe", "password", "SMTP_PASSWORD"), "")
    sender = (
        _read_secret_value(("PVSIZER_SMTP_FROM", "expediteur", "from", "SMTP_FROM"), "")
        or username
    )
    host = _read_secret_value(("PVSIZER_SMTP_HOST", "hote", "host", "SMTP_HOST"), "")

    return {
        "host": host,
        "port": port,
        "username": username,
        "password": password,
        "sender": sender,
        "use_ssl": use_ssl,
        "use_starttls": use_starttls,
    }


def envoyer_code_validation_par_email(
    destinataire: str,
    code_validation: str,
    ttl_minutes: int = VALIDATION_CODE_TTL_MINUTES,
) -> Tuple[bool, str]:
    """Envoie le code de validation par e-mail via SMTP sans l'exposer."""
    email_cible = (destinataire or "").strip()
    if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email_cible):
        return False, "Veuillez renseigner une adresse e-mail valide."

    cfg = _get_smtp_config()
    if not cfg["host"] or not cfg["sender"]:
        return (
            False,
            "Service e-mail non configuré (PVSIZER_SMTP_HOST et PVSIZER_SMTP_FROM requis).",
        )

    msg = EmailMessage()
    msg["Subject"] = "PVSizer PRO — Code de validation de réinitialisation"
    msg["From"] = cfg["sender"]
    msg["To"] = email_cible
    msg.set_content(
        f"Bonjour,\n\n"
        f"Voici votre code de validation à 6 chiffres pour réinitialiser votre mot de passe PVSizer PRO :\n\n"
        f"    {code_validation}\n\n"
        f"Ce code est valable {ttl_minutes} minutes et à usage unique.\n"
        f"Si vous n'êtes pas à l'origine de cette demande, ignorez ce message.\n"
    )

    try:
        context = ssl.create_default_context()
        if cfg["use_ssl"]:
            with smtplib.SMTP_SSL(cfg["host"], cfg["port"], timeout=15, context=context) as server:
                if cfg["username"]:
                    server.login(cfg["username"], cfg["password"])
                server.send_message(msg)
        else:
            with smtplib.SMTP(cfg["host"], cfg["port"], timeout=15) as server:
                server.ehlo()
                if cfg["use_starttls"] and server.has_extn("starttls"):
                    server.starttls(context=context)
                    server.ehlo()
                if cfg["username"]:
                    server.login(cfg["username"], cfg["password"])
                server.send_message(msg)
        return True, f"Un code de validation a été envoyé à {email_cible} (valable {ttl_minutes} min)."
    except Exception:
        return False, "Impossible d'envoyer l'e-mail pour le moment. Vérifiez la configuration SMTP."


def verifier_code_validation(
    etat: Dict[str, Any],
    identifiant: str,
    code_validation: str,
    consommer: bool = False,
) -> Tuple[bool, str]:
    """Vérifie la validité d'un code de validation (et le consomme si demandé)."""
    if not isinstance(etat, dict):
        return False, "État de session invalide."

    ident = (identifiant or "").strip().lower()
    if not ident:
        return False, "Veuillez saisir l'adresse e-mail du compte."

    code_saisi = (code_validation or "").strip()
    if not code_saisi:
        return False, "Veuillez saisir le code de validation reçu par e-mail."

    disque = charger_etat_session()
    codes = _purger_codes_expires(disque.get("codes_validation", {}))
    if isinstance(etat.get("codes_validation"), dict):
        codes.update(_purger_codes_expires(etat["codes_validation"]))

    entry = codes.get(ident)
    if not isinstance(entry, dict):
        etat["codes_validation"] = codes
        sauvegarder_etat_session(etat)
        return False, "Aucun code de validation actif ou code expiré. Demandez un nouveau code."

    exp_dt = _parse_dt(entry.get("expire_le"))
    if exp_dt is not None and datetime.now() > exp_dt:
        codes.pop(ident, None)
        etat["codes_validation"] = codes
        sauvegarder_etat_session(etat)
        return False, "Le code de validation a expiré. Veuillez en demander un nouveau."

    tentatives = int(entry.get("tentatives", 0))
    if tentatives >= VALIDATION_CODE_MAX_ATTEMPTS:
        codes.pop(ident, None)
        etat["codes_validation"] = codes
        sauvegarder_etat_session(etat)
        return False, "Nombre maximal de tentatives atteint. Demandez un nouveau code."

    if not hmac.compare_digest(_hash_code(code_saisi), str(entry.get("code_hash", ""))):
        entry["tentatives"] = tentatives + 1
        codes[ident] = entry
        etat["codes_validation"] = codes
        sauvegarder_etat_session(etat)
        restantes = max(0, VALIDATION_CODE_MAX_ATTEMPTS - entry["tentatives"])
        return False, f"Code de validation incorrect ({restantes} essai(s) restant(s))."

    if consommer:
        codes.pop(ident, None)
        etat["codes_validation"] = codes
        sauvegarder_etat_session(etat)
    else:
        etat["codes_validation"] = codes

    return True, "Code de validation vérifié."


def reinitialiser_mot_de_passe(
    etat: Dict[str, Any],
    identifiant: str,
    nouveau_mot_de_passe: str,
    confirmation_mot_de_passe: str,
    longueur_min: int = 6,
    code_validation: Optional[str] = None,
) -> Tuple[bool, str]:
    """Réinitialise le mot de passe d'un compte existant après vérification (et du code si fourni)."""
    if not isinstance(etat, dict):
        return False, "État de session invalide."

    ident = (identifiant or "").strip().lower()
    if not ident:
        return False, "Veuillez saisir l'adresse e-mail du compte."

    disque = charger_etat_session()
    comptes = dict(disque.get("comptes", {}))
    if isinstance(etat.get("comptes"), dict):
        for k, v in etat["comptes"].items():
            if isinstance(k, str) and isinstance(v, dict):
                comptes.setdefault(k.strip().lower(), dict(v))

    if ident not in comptes or not isinstance(comptes[ident], dict):
        return False, "Aucun compte trouvé pour cette adresse e-mail."

    if not nouveau_mot_de_passe or len(nouveau_mot_de_passe) < longueur_min:
        return False, f"Le nouveau mot de passe doit contenir au moins {longueur_min} caractères."

    if nouveau_mot_de_passe != confirmation_mot_de_passe:
        return False, "La confirmation ne correspond pas au nouveau mot de passe."

    if code_validation is not None:
        ok_code, msg_code = verifier_code_validation(
            etat=etat,
            identifiant=ident,
            code_validation=code_validation,
            consommer=False,
        )
        if not ok_code:
            return False, msg_code

    now = _now_str()
    comptes[ident]["password_hash"] = _hash_password(nouveau_mot_de_passe)
    comptes[ident]["mot_de_passe_reinitialise_le"] = now

    historique = list(disque.get("historique_connexions", []))
    historique.append({
        "session_id": str(etat.get("session_id") or "")[:8],
        "identifiant": ident,
        "nom_complet": comptes[ident].get("nom_complet", ident),
        "date": now,
        "action": "réinitialisation_mdp",
    })

    sessions = _purger_sessions_expirees(disque.get("sessions_actives", {}))
    if isinstance(etat.get("sessions_actives"), dict):
        sessions.update(_purger_sessions_expirees(etat["sessions_actives"]))

    codes = _purger_codes_expires(disque.get("codes_validation", {}))
    if isinstance(etat.get("codes_validation"), dict):
        codes.update(_purger_codes_expires(etat["codes_validation"]))
    if code_validation is not None:
        codes.pop(ident, None)

    etat["comptes"] = comptes
    etat["preferences"] = disque.get("preferences", etat.get("preferences", dict(DEFAULT_PREFS)))
    etat["sessions_actives"] = sessions
    etat["codes_validation"] = codes
    etat["historique_connexions"] = historique[-50:]

    sauvegarder_etat_session(etat)
    return True, "Mot de passe réinitialisé avec succès."


def rafraichir_session(etat: Dict[str, Any], session_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """Synchronise les données partagées sur disque et vérifie la session courante."""
    if not isinstance(etat, dict):
        return None

    sid = session_id or etat.get("session_id")
    courant = etat.get("utilisateur_connecte")

    disque = charger_etat_session()
    etat["comptes"] = disque.get("comptes", etat.get("comptes", {}))
    etat["preferences"] = disque.get("preferences", etat.get("preferences", dict(DEFAULT_PREFS)))
    etat["historique_connexions"] = disque.get("historique_connexions", etat.get("historique_connexions", []))
    sessions = _purger_sessions_expirees(disque.get("sessions_actives", {}))
    codes = _purger_codes_expires(disque.get("codes_validation", {}))
    etat["sessions_actives"] = sessions
    etat["codes_validation"] = codes

    if not sid or not isinstance(courant, dict) or sid not in sessions:
        etat["utilisateur_connecte"] = None
        if not sid or sid not in sessions:
            etat["session_id"] = None
        return None

    now_dt = datetime.now()
    last_dt = _parse_dt(sessions[sid].get("derniere_activite") or sessions[sid].get("connecte_le"))

    if last_dt is None or (now_dt - last_dt).total_seconds() >= ACTIVITY_WRITE_INTERVAL_SECONDS:
        now = _now_str()
        sessions[sid]["derniere_activite"] = now
        courant = dict(courant)
        courant["derniere_activite"] = now
        etat["utilisateur_connecte"] = courant
        etat["session_id"] = sid
        etat["sessions_actives"] = sessions
        sauvegarder_etat_session(etat)
    else:
        courant = dict(courant)
        courant["derniere_activite"] = sessions[sid].get("derniere_activite", courant.get("derniere_activite"))
        etat["utilisateur_connecte"] = courant
        etat["session_id"] = sid

    return courant


def deconnecter_utilisateur(etat: Dict[str, Any], session_id: Optional[str] = None) -> None:
    """Déconnecte UNIQUEMENT la session ciblée (par défaut la session courante)."""
    if not isinstance(etat, dict):
        return

    sid_cible = session_id or etat.get("session_id")
    disque = charger_etat_session()
    sessions = _purger_sessions_expirees(disque.get("sessions_actives", {}))
    codes = _purger_codes_expires(disque.get("codes_validation", {}))
    info_cible = sessions.pop(sid_cible, None) if sid_cible else None

    courant = etat.get("utilisateur_connecte") if isinstance(etat.get("utilisateur_connecte"), dict) else info_cible
    historique = list(disque.get("historique_connexions", []))
    if courant:
        historique.append({
            "session_id": str(sid_cible or "")[:8],
            "identifiant": courant.get("identifiant", ""),
            "nom_complet": courant.get("nom_complet", ""),
            "date": _now_str(),
            "action": "déconnexion",
        })

    etat["sessions_actives"] = sessions
    etat["codes_validation"] = codes
    etat["comptes"] = disque.get("comptes", etat.get("comptes", {}))
    etat["preferences"] = disque.get("preferences", etat.get("preferences", dict(DEFAULT_PREFS)))
    etat["historique_connexions"] = historique[-50:]

    if not session_id or sid_cible == etat.get("session_id"):
        etat["utilisateur_connecte"] = None
        etat["session_id"] = None

    sauvegarder_etat_session(etat)


def mettre_a_jour_preferences(etat: Dict[str, Any], nouvelles_prefs: Dict[str, Any]) -> Dict[str, Any]:
    """Met à jour et sauvegarde les préférences de l'application."""
    disque = charger_etat_session()
    prefs = dict(DEFAULT_PREFS)
    if isinstance(disque.get("preferences"), dict):
        prefs.update(disque["preferences"])
    if isinstance(nouvelles_prefs, dict):
        prefs.update(nouvelles_prefs)
    prefs["derniere_mise_a_jour"] = _now_str()

    sessions = _purger_sessions_expirees(disque.get("sessions_actives", {}))
    codes = _purger_codes_expires(disque.get("codes_validation", {}))

    if isinstance(etat, dict):
        if isinstance(etat.get("sessions_actives"), dict):
            sessions.update(_purger_sessions_expirees(etat["sessions_actives"]))
        if isinstance(etat.get("codes_validation"), dict):
            codes.update(_purger_codes_expires(etat["codes_validation"]))
        etat["preferences"] = prefs
        etat["comptes"] = disque.get("comptes", etat.get("comptes", {}))
        etat["sessions_actives"] = sessions
        etat["codes_validation"] = codes
        etat["historique_connexions"] = disque.get("historique_connexions", etat.get("historique_connexions", []))
        sauvegarder_etat_session(etat)
    else:
        sauvegarder_etat_session({
            "comptes": disque.get("comptes", {}),
            "preferences": prefs,
            "sessions_actives": sessions,
            "codes_validation": codes,
            "historique_connexions": disque.get("historique_connexions", []),
        })

    return prefs