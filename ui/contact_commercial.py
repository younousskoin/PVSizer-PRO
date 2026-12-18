import datetime
import os
import re
import smtplib
import ssl
from email.message import EmailMessage
import streamlit as st


def _lire_valeur_cfg(cles: tuple[str, ...], defaut: str = "") -> str:
    """Lit une valeur depuis os.environ puis st.secrets (racine ou section [smtp])."""
    for cle in cles:
        val = os.getenv(cle)
        if val is not None and str(val).strip() != "":
            return str(val).strip()

    try:
        secrets_obj = getattr(st, "secrets", None)
        if secrets_obj is not None:
            for cle in cles:
                if cle in secrets_obj:
                    val = secrets_obj[cle]
                    if val is not None and str(val).strip() != "":
                        return str(val).strip()

            smtp_section = secrets_obj.get("smtp") if hasattr(secrets_obj, "get") else None
            if smtp_section is not None and hasattr(smtp_section, "get"):
                for cle in cles:
                    val = smtp_section.get(cle)
                    if val is not None and str(val).strip() != "":
                        return str(val).strip()
    except Exception:
        pass

    return defaut


def _assainir_en_tete(texte: str) -> str:
    return re.sub(r"[\r\n]+", " ", (texte or "")).strip()


def _envoyer_email_smtp(
    hote: str,
    port: int,
    utilisateur: str,
    mot_de_passe: str,
    expediteur: str,
    destinataires: list[str],
    cc: list[str] | None = None,
    objet: str = "",
    corps: str = "",
    pieces_jointes: list[str] | None = None,
    reply_to: str = "",
) -> tuple[bool, str]:
    dest_clean = [_assainir_en_tete(d) for d in (destinataires or []) if d and d.strip()]
    cc_clean = [_assainir_en_tete(c) for c in (cc or []) if c and c.strip()]

    if not (hote or "").strip():
        return False, "Hôte SMTP manquant."
    if not dest_clean:
        return False, "Aucun destinataire valide renseigné."

    try:
        port_int = int(port)
        exp_addr = _assainir_en_tete(expediteur or utilisateur or "")
        if not exp_addr:
            return False, "Adresse expéditeur ou utilisateur SMTP manquante."

        msg = EmailMessage()
        msg["From"] = exp_addr
        msg["To"] = ", ".join(dest_clean)
        if cc_clean:
            msg["Cc"] = ", ".join(cc_clean)
        reply_clean = _assainir_en_tete(reply_to)
        if reply_clean and re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", reply_clean):
            msg["Reply-To"] = reply_clean
        msg["Subject"] = _assainir_en_tete(objet) or "Notification PVSizer PRO"
        msg.set_content(corps or "")

        for chemin_pj in pieces_jointes or []:
            if chemin_pj and os.path.isfile(chemin_pj):
                with open(chemin_pj, "rb") as f_pj:
                    data_pj = f_pj.read()
                nom_pj = os.path.basename(chemin_pj)
                if nom_pj.lower().endswith(".pdf"):
                    maintype, subtype = "application", "pdf"
                elif nom_pj.lower().endswith(".txt"):
                    maintype, subtype = "text", "plain"
                elif nom_pj.lower().endswith(".json"):
                    maintype, subtype = "application", "json"
                else:
                    maintype, subtype = "application", "octet-stream"
                msg.add_attachment(data_pj, maintype=maintype, subtype=subtype, filename=nom_pj)

        tous_dest = list(dict.fromkeys(dest_clean + cc_clean))
        context = ssl.create_default_context()

        if port_int == 465:
            with smtplib.SMTP_SSL(hote.strip(), port_int, timeout=20, context=context) as serveur:
                if utilisateur and mot_de_passe:
                    serveur.login(utilisateur.strip(), mot_de_passe)
                serveur.send_message(msg, from_addr=exp_addr, to_addrs=tous_dest)
        else:
            with smtplib.SMTP(hote.strip(), port_int, timeout=20) as serveur:
                serveur.ehlo()
                if serveur.has_extn("STARTTLS"):
                    serveur.starttls(context=context)
                    serveur.ehlo()
                if utilisateur and mot_de_passe:
                    serveur.login(utilisateur.strip(), mot_de_passe)
                serveur.send_message(msg, from_addr=exp_addr, to_addrs=tous_dest)

        return True, f"E-mail envoyé avec succès à {', '.join(dest_clean)}."
    except Exception as exc:
        return False, f"Échec de l'envoi SMTP : {exc}"


def _charger_config_smtp() -> dict:
    """Récupère la configuration SMTP depuis PVSIZER_SMTP_*, st.secrets ou SMTP_*."""
    port_raw = _lire_valeur_cfg(("PVSIZER_SMTP_PORT", "port", "SMTP_PORT"), "587")
    try:
        port_int = int(port_raw)
    except ValueError:
        port_int = 587

    utilisateur = _lire_valeur_cfg(("PVSIZER_SMTP_USER", "utilisateur", "user", "SMTP_USER"), "")
    expediteur = (
        _lire_valeur_cfg(("PVSIZER_SMTP_FROM", "expediteur", "from", "SMTP_FROM"), "")
        or utilisateur
    )

    return {
        "hote": _lire_valeur_cfg(("PVSIZER_SMTP_HOST", "hote", "host", "SMTP_HOST"), "smtp.gmail.com"),
        "port": port_int,
        "utilisateur": utilisateur,
        "mot_de_passe": _lire_valeur_cfg(("PVSIZER_SMTP_PASSWORD", "mot_de_passe", "password", "SMTP_PASSWORD"), ""),
        "expediteur": expediteur,
    }


def render_formulaire_message(
    destinataire_configure: str = "pvsizerpro@outlook.com",
    projet_actif: str = "Nouveau Projet Solaire",
) -> None:
    if "messages_session" not in st.session_state:
        st.session_state.messages_session = []

    st.subheader("Envoyer un message")
    st.caption(f"Destinataire configuré : **{destinataire_configure}** — Projet actif : **{projet_actif}**")

    with st.form("form_envoyer_message", clear_on_submit=False):
        nom_prenom = st.text_input("Nom et prénom *", placeholder="Ex. Alex")
        email_contact = st.text_input("Adresse e-mail *", placeholder="exemple@domaine.com")
        objet_demande = st.text_input("Objet de la demande *", placeholder="Ex. Demande d'étude / devis PV")
        message_texte = st.text_area("Message *", placeholder="Rédigez votre message ici...")

        col1, col2 = st.columns([1, 5])
        with col1:
            soumis = st.form_submit_button("Envoyer le message", type="primary")
        with col2:
            fermer = st.form_submit_button("Fermer")

    if fermer:
        st.info("Formulaire fermé.")
        return

    if soumis:
        if not (nom_prenom.strip() and email_contact.strip() and objet_demande.strip() and message_texte.strip()):
            st.warning("Veuillez remplir tous les champs obligatoires (*).")
            return

        cfg = _charger_config_smtp()
        corps_email = (
            f"Projet actif : {projet_actif}\n"
            f"De : {nom_prenom.strip()} <{email_contact.strip()}>\n"
            f"Objet : {objet_demande.strip()}\n\n"
            f"Message :\n{message_texte.strip()}"
        )

        # Le destinataire de réception est pvsizerpro@outlook.com (et non email_contact)
        ok, retour_smtp = _envoyer_email_smtp(
            hote=cfg["hote"],
            port=cfg["port"],
            utilisateur=cfg["utilisateur"],
            mot_de_passe=cfg["mot_de_passe"],
            expediteur=cfg["expediteur"] or cfg["utilisateur"],
            destinataires=[destinataire_configure],
            objet=f"[{projet_actif}] {objet_demande.strip()}",
            corps=corps_email,
            reply_to=email_contact.strip(),
        )

        statut_label = "Envoyé" if ok else "Échec SMTP"
        st.session_state.messages_session.insert(
            0,
            {
                "date": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
                "nom_prenom": nom_prenom.strip(),
                "email_contact": email_contact.strip(),
                "destinataire": destinataire_configure,
                "objet": objet_demande.strip(),
                "message": message_texte.strip(),
                "projet": projet_actif,
                "statut": statut_label,
            },
        )

        if ok:
            st.success(f"{retour_smtp} — Message enregistré pour « {objet_demande.strip()} » de la part de {nom_prenom.strip()}.")
        else:
            st.error(retour_smtp)

    st.markdown("### Messages Récents Rédigés dans la Session")
    if st.session_state.messages_session:
        st.dataframe(st.session_state.messages_session, use_container_width=True)
    else:
        st.caption("Aucun message rédigé dans cette session.")


if __name__ == "__main__":
    st.set_page_config(page_title="PVSizer PRO — Messagerie", layout="wide")
    render_formulaire_message()