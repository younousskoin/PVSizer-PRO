"""Point d'entrée principal de l'application PVSizer PRO."""
import os
import re
import sys
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from config.settings import APP_TITLE
from models.projet import ProjetPV
from services.economie import analyser_rentabilite
from services.ingenierie_pro import calculer_cables_et_chutes_tension
from services.production import simuler_production_annuelle
from services.session_auth import (
    charger_etat_session,
    connecter_utilisateur,
    deconnecter_utilisateur,
    mettre_a_jour_preferences,
    rafraichir_session,
)
from ui.accueil import AccueilFrame
from ui.batterie import BatterieFrame
from ui.consommation import ConsommationFrame
from ui.dialogs_actions import AProposDialog, ConnexionDialog, ParametresDialog
from ui.onduleur import OnduleurFrame
from ui.projet import ProjetFrame
from ui.pv import PVFrame
from ui.regulateur import RegulateurFrame
from ui.resultats import ResultatsFrame
from utils.file_manager import charger_projet, sauvegarder_projet


def _slugify(texte: str) -> str:
    clean = re.sub(r"[^a-zA-Z0-9_-]+", "_", (texte or "").strip())
    return clean.strip("_") or "Projet_Solaire"


def _email_valide(val: str) -> bool:
    return bool(re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", (val or "").strip()))


class EnvoyerMessageDialog(tk.Toplevel):
    """Fenêtre dédiée à la composition et à l'envoi d'un message."""

    def __init__(self, parent, app: "PVSizerApp"):
        super().__init__(parent)
        self.app = app
        self.title("Envoyer un message")
        self.geometry("500x410")
        self.minsize(440, 360)
        self.transient(parent)
        self.grab_set()
        self._build_ui()

    def _build_ui(self):
        pad = ttk.Frame(self, padding=14)
        pad.pack(fill="both", expand=True)

        dest_mail = self.app.contact_commercial.get("email_contact", "pvsizerpro@outlook.com")
        ttk.Label(pad, text="Envoyer un message", font=("Segoe UI", 12, "bold")).pack(anchor="w")
        ttk.Label(
            pad,
            text=f"Destinataire : {dest_mail}  |  Projet : {self.app.projet.nom_projet}",
            foreground="#475569",
        ).pack(anchor="w", pady=(2, 10))

        user = self.app.etat_session.get("utilisateur_connecte") or {}
        nom_def = user.get("nom_complet") or (
            self.app.projet.client if self.app.projet.client != "Client Standard" else ""
        )

        ttk.Label(pad, text="Nom et prénom * :").pack(anchor="w")
        self.var_nom = tk.StringVar(value=nom_def)
        ttk.Entry(pad, textvariable=self.var_nom).pack(fill="x", pady=(2, 8))

        ttk.Label(pad, text="Adresse e-mail * :").pack(anchor="w")
        self.var_email = tk.StringVar()
        ttk.Entry(pad, textvariable=self.var_email).pack(fill="x", pady=(2, 8))

        ttk.Label(pad, text="Objet de la demande * :").pack(anchor="w")
        self.var_objet = tk.StringVar()
        ttk.Entry(pad, textvariable=self.var_objet).pack(fill="x", pady=(2, 8))

        ttk.Label(pad, text="Message * :").pack(anchor="w")
        self.txt_message = tk.Text(pad, height=6, wrap="word")
        self.txt_message.pack(fill="both", expand=True, pady=(2, 10))

        btns = ttk.Frame(pad)
        btns.pack(fill="x")
        ttk.Button(btns, text="Envoyer le message", command=self._envoyer).pack(side="left")
        ttk.Button(btns, text="Fermer", command=self.destroy).pack(side="right")

    def _envoyer(self):
        nom = self.var_nom.get().strip()
        email = self.var_email.get().strip()
        objet = self.var_objet.get().strip()
        corps = self.txt_message.get("1.0", "end").strip()

        if not all([nom, email, objet, corps]):
            messagebox.showwarning(
                "Champs obligatoires",
                "Veuillez remplir tous les champs marqués (*).",
                parent=self,
            )
            return
        if not _email_valide(email):
            messagebox.showwarning(
                "E-mail invalide",
                "Veuillez saisir une adresse e-mail valide.",
                parent=self,
            )
            return

        messagebox.showinfo(
            "Message préparé",
            f"Votre message « {objet} » de la part de {nom} a bien été pris en compte.",
            parent=self,
        )
        self.destroy()


class ContactCommercialFrame(ttk.Frame):
    """Feuille dédiée aux coordonnées de contact et aux repères commerciaux."""

    def __init__(self, parent, app: "PVSizerApp"):
        super().__init__(parent, padding=12)
        self.app = app
        self._build_ui()
        self.charger_donnees()

    def _build_ui(self):
        ttk.Label(
            self,
            text="Contact & Informations Commerciales",
            font=("Segoe UI", 13, "bold"),
        ).pack(anchor="w")
        ttk.Label(
            self,
            text=(
                "Feuille dédiée aux coordonnées de contact et aux repères commerciaux du projet, "
                "séparée du parcours technique et de simulation."
            ),
            foreground="#475569",
        ).pack(anchor="w", pady=(2, 10))

        frm_coords = ttk.LabelFrame(self, text="Coordonnées & Références Commerciales", padding=10)
        frm_coords.pack(fill="x", pady=(0, 10))

        ttk.Label(frm_coords, text="Adresse e-mail de contact * :").grid(row=0, column=0, sticky="w", padx=(0, 8), pady=4)
        self.var_email = tk.StringVar()
        ttk.Entry(frm_coords, textvariable=self.var_email, width=38).grid(row=0, column=1, sticky="w", padx=(0, 20), pady=4)

        ttk.Label(frm_coords, text="Référence offre / dossier :").grid(row=0, column=2, sticky="w", padx=(0, 8), pady=4)
        self.var_ref = tk.StringVar()
        ttk.Entry(frm_coords, textvariable=self.var_ref, width=34).grid(row=0, column=3, sticky="w", pady=4)

        ttk.Label(frm_coords, text="Téléphone / WhatsApp commercial :").grid(row=1, column=0, sticky="w", padx=(0, 8), pady=4)
        self.var_tel = tk.StringVar()
        ttk.Entry(frm_coords, textvariable=self.var_tel, width=38).grid(row=1, column=1, sticky="w", padx=(0, 20), pady=4)

        ttk.Label(frm_coords, text="Client / Maître d'ouvrage :").grid(row=1, column=2, sticky="w", padx=(0, 8), pady=4)
        self.var_client = tk.StringVar()
        ttk.Entry(frm_coords, textvariable=self.var_client, width=34, state="readonly").grid(row=1, column=3, sticky="w", pady=4)

        ttk.Label(frm_coords, text="Notes & conditions commerciales :").grid(row=2, column=0, columnspan=4, sticky="w", pady=(8, 4))
        self.txt_conditions = tk.Text(frm_coords, height=4, width=90, wrap="word")
        self.txt_conditions.grid(row=3, column=0, columnspan=4, sticky="ew", pady=(0, 6))

        ttk.Button(
            frm_coords,
            text="Enregistrer les informations commerciales",
            command=self.enregistrer_infos,
        ).grid(row=4, column=0, columnspan=2, sticky="w", pady=(4, 0))

        ttk.Button(
            frm_coords,
            text="Envoyer un message",
            command=lambda: EnvoyerMessageDialog(self.winfo_toplevel(), self.app),
        ).grid(row=4, column=2, columnspan=2, sticky="e", pady=(4, 0))

        frm_rep = ttk.LabelFrame(self, text="Repères Commerciaux & Économiques du Projet", padding=10)
        frm_rep.pack(fill="x", pady=(0, 10))

        self.lbl_rep_email = ttk.Label(frm_rep, text="Contact E-mail : —")
        self.lbl_rep_email.grid(row=0, column=0, sticky="w", padx=(0, 24), pady=3)

        self.lbl_rep_tarif = ttk.Label(frm_rep, text="Tarif Réseau : —")
        self.lbl_rep_tarif.grid(row=0, column=1, sticky="w", padx=(0, 24), pady=3)

        self.lbl_rep_bos = ttk.Label(frm_rep, text="Coûts BOS / Inst. : —")
        self.lbl_rep_bos.grid(row=1, column=0, sticky="w", padx=(0, 24), pady=3)

        self.lbl_rep_capex = ttk.Label(frm_rep, text="CAPEX Estimé : —")
        self.lbl_rep_capex.grid(row=1, column=1, sticky="w", padx=(0, 24), pady=3)

        ttk.Button(
            frm_rep,
            text="Exporter Fiche Commerciale (.txt)",
            command=self.exporter_fiche_txt,
        ).grid(row=2, column=0, columnspan=2, sticky="w", pady=(8, 0))

    def charger_donnees(self):
        com = self.app.contact_commercial
        proj = self.app.projet
        eco_res = proj.resultats.get("economie", {}) if proj.resultats else {}
        dev_c = proj.devise

        self.var_email.set(com.get("email_contact", "pvsizerpro@outlook.com"))
        self.var_tel.set(com.get("telephone", ""))
        self.var_ref.set(com.get("reference_offre", ""))
        self.var_client.set(proj.client)

        self.txt_conditions.delete("1.0", "end")
        self.txt_conditions.insert("1.0", com.get("conditions_commerciales", ""))

        mail_actuel = com.get("email_contact", "pvsizerpro@outlook.com")
        self.lbl_rep_email.config(text=f"Contact E-mail : {mail_actuel}")
        self.lbl_rep_tarif.config(text=f"Tarif Réseau : {proj.tarif_kwh:.2f} {dev_c}/kWh")
        self.lbl_rep_bos.config(text=f"Coûts BOS / Inst. : {proj.cout_installation_divers:,.0f} {dev_c}")
        if eco_res:
            self.lbl_rep_capex.config(text=f"CAPEX Estimé : {eco_res.get('capex_total', 0):,.0f} {dev_c}")
        else:
            self.lbl_rep_capex.config(text="CAPEX Estimé : À simuler")

    def enregistrer_infos(self):
        mail_clean = self.var_email.get().strip()
        if mail_clean and not _email_valide(mail_clean):
            messagebox.showwarning("Adresse invalide", "Veuillez saisir une adresse e-mail de contact valide.")
            return

        self.app.contact_commercial = {
            "email_contact": mail_clean or "pvsizerpro@outlook.com",
            "telephone": self.var_tel.get().strip(),
            "reference_offre": self.var_ref.get().strip(),
            "conditions_commerciales": self.txt_conditions.get("1.0", "end").strip(),
        }
        self.charger_donnees()
        messagebox.showinfo("Enregistré", "Informations de contact et commerciales mises à jour.")

    def exporter_fiche_txt(self):
        proj = self.app.projet
        com = self.app.contact_commercial
        eco_res = proj.resultats.get("economie", {}) if proj.resultats else {}
        dev_c = proj.devise
        nom_slug = _slugify(proj.nom_projet)

        contenu = (
            f"=== FICHE CONTACT & COMMERCIALE — {proj.nom_projet} ===\n"
            f"Référence offre : {com.get('reference_offre') or f'OFF-{nom_slug}-001'}\n"
            f"E-mail de contact : {com.get('email_contact', 'pvsizerpro@outlook.com')}\n"
            f"Téléphone : {com.get('telephone') or 'Non renseigné'}\n"
            f"Client : {proj.client} | Site : {proj.meteo.ville} ({proj.meteo.pays})\n"
            f"Architecture : {proj.type_installation} | Puissance PV : {proj.panneau.puissance_totale_kwc:.2f} kWc\n"
            f"Tarif kWh : {proj.tarif_kwh} {dev_c} | Coûts BOS : {proj.cout_installation_divers:,.0f} {dev_c}\n"
            f"CAPEX estimé : {eco_res.get('capex_total', 0):,.0f} {dev_c}\n"
            f"Conditions : {com.get('conditions_commerciales', 'Étude / devis indicatif valable 30 jours.')}\n"
        )

        chemin = filedialog.asksaveasfilename(
            title="Enregistrer la fiche commerciale",
            defaultextension=".txt",
            initialfile=f"{nom_slug}_commercial.txt",
            filetypes=[("Fichiers texte", "*.txt"), ("Tous les fichiers", "*.*")],
        )
        if not chemin:
            return
        with open(chemin, "w", encoding="utf-8") as f:
            f.write(contenu)
        messagebox.showinfo("Export réussi", f"Fiche commerciale enregistrée :\n{chemin}")


class PVSizerApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(APP_TITLE)
        self.geometry("1180x740")
        self.minsize(1040, 660)

        style = ttk.Style(self)
        if "clam" in style.theme_names():
            style.theme_use("clam")

        self.etat_session = charger_etat_session()
        self.projet = ProjetPV()
        self.contact_commercial = {
            "email_contact": os.getenv("PVSIZER_CONTACT_EMAIL", "pvsizerpro@outlook.com"),
            "telephone": "",
            "reference_offre": "",
            "conditions_commerciales": "Étude / devis indicatif valable 30 jours.",
        }
        self._appliquer_client_actif_au_projet()

        self._build_menu()
        self._build_topbar()
        self._build_notebook()
        self._build_statusbar()
        self.rafraichir_vues()

    def _appliquer_client_actif_au_projet(self):
        utilisateur = self.etat_session.get("utilisateur_connecte")
        if utilisateur and self.projet.client == "Client Standard":
            self.projet.client = (
                utilisateur.get("nom_complet")
                or utilisateur.get("identifiant")
                or self.projet.client
            )

    def rafraichir_etat_session(self):
        """Synchronise l'état de session avec le disque (expiration TTL et préférences)."""
        rafraichir_session(self.etat_session)
        return self.etat_session

    def _build_menu(self):
        menubar = tk.Menu(self)
        menu_fichier = tk.Menu(menubar, tearoff=0)
        menu_fichier.add_command(label="Nouveau Projet", command=self.nouveau_projet)
        menu_fichier.add_command(
            label="Sauvegarder Projet (.json)", command=self.sauvegarder_projet_courant
        )
        menu_fichier.add_separator()
        menu_fichier.add_command(label="Paramètres", command=self.ouvrir_parametres)
        menu_fichier.add_separator()
        menu_fichier.add_command(label="Quitter", command=self.quit)
        menubar.add_cascade(label="Fichier", menu=menu_fichier)

        menu_calc = tk.Menu(menubar, tearoff=0)
        menu_calc.add_command(
            label="Lancer la Simulation Complète", command=self.executer_simulation_et_afficher
        )
        menubar.add_cascade(label="Simulation", menu=menu_calc)

        menu_compte = tk.Menu(menubar, tearoff=0)
        menu_compte.add_command(label="Se connecter / Compte", command=self.ouvrir_connexion)
        menu_compte.add_command(label="Se déconnecter", command=self.effectuer_deconnexion)
        menubar.add_cascade(label="Compte", menu=menu_compte)

        menu_aide = tk.Menu(menubar, tearoff=0)
        menu_aide.add_command(label="À propos de PVSizer PRO", command=self.ouvrir_a_propos)
        menubar.add_cascade(label="Aide", menu=menu_aide)

        self.config(menu=menubar)

    def _build_topbar(self):
        topbar = ttk.Frame(self, padding=(10, 6))
        topbar.pack(fill="x")

        self.lbl_topbar_user = ttk.Label(
            topbar,
            text="Invité (Non connecté)",
            font=("Segoe UI", 9, "bold"),
            foreground="#334155",
        )
        self.lbl_topbar_user.pack(side="left")

        ttk.Button(topbar, text="À propos", command=self.ouvrir_a_propos).pack(
            side="right", padx=(6, 0)
        )
        ttk.Button(topbar, text="Paramètres", command=self.ouvrir_parametres).pack(
            side="right", padx=(6, 0)
        )
        self.btn_top_connexion = ttk.Button(
            topbar, text="Se connecter", command=self.ouvrir_connexion
        )
        self.btn_top_connexion.pack(side="right", padx=(6, 0))

    def _build_notebook(self):
        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill="both", expand=True, padx=6, pady=(0, 4))

        self.tab_accueil = AccueilFrame(self.notebook, self)
        self.tab_projet = ProjetFrame(self.notebook, self)
        self.tab_conso = ConsommationFrame(self.notebook, self)
        self.tab_pv = PVFrame(self.notebook, self)
        self.tab_onduleur = OnduleurFrame(self.notebook, self)
        self.tab_regulateur = RegulateurFrame(self.notebook, self)
        self.tab_batterie = BatterieFrame(self.notebook, self)
        self.tab_resultats = ResultatsFrame(self.notebook, self)
        self.tab_commercial = ContactCommercialFrame(self.notebook, self)

        self.notebook.add(self.tab_accueil, text=" Accueil ")
        self.notebook.add(self.tab_projet, text=" Projet & Météo ")
        self.notebook.add(self.tab_conso, text=" Consommation ")
        self.notebook.add(self.tab_pv, text=" Champ PV ")
        self.notebook.add(self.tab_onduleur, text=" Onduleur ")
        self.notebook.add(self.tab_regulateur, text=" Régulateur ")
        self.notebook.add(self.tab_batterie, text=" Batterie ")
        self.notebook.add(self.tab_resultats, text=" Résultats & PDF ")
        self.notebook.add(self.tab_commercial, text=" Contact & Commercial ")

    def _build_statusbar(self):
        self.statusbar = ttk.Label(
            self,
            text="",
            relief="sunken",
            anchor="w",
            padding=(10, 4),
            font=("Segoe UI", 8),
        )
        self.statusbar.pack(side="bottom", fill="x")

    def _mettre_a_jour_barre_statut(self):
        utilisateur = self.etat_session.get("utilisateur_connecte")
        prefs = self.etat_session.get("preferences", {})
        if utilisateur:
            nom = utilisateur.get("nom_complet") or utilisateur.get("identifiant")
            self.btn_top_connexion.config(text="Compte / Déconnexion")
            self.lbl_topbar_user.config(text=f"Connecté : {nom}", foreground="#0F766E")
            etat_str = f"Connecté : {nom}"
        else:
            self.btn_top_connexion.config(text="Se connecter")
            self.lbl_topbar_user.config(text="Non connecté", foreground="#475569")
            etat_str = "Non connecté"

        self.statusbar.config(
            text=(
                f"{etat_str}  |  Thème : {prefs.get('theme', 'Clair')}  |  "
                f"Langue : {prefs.get('langue', 'Français')}  |  "
                f"Unités : {prefs.get('unite_systeme', 'Métrique (SI)')}  |  "
                f"Projet : {self.projet.nom_projet}"
            )
        )
        if hasattr(self.tab_accueil, "rafraichir_session"):
            self.tab_accueil.rafraichir_session()

    def ouvrir_connexion(self):
        ConnexionDialog(self, self)

    def effectuer_connexion(
        self,
        identifiant: str,
        mot_de_passe: str,
        nom_complet: str = "",
        organisation: str = "",
    ):
        ok, msg = connecter_utilisateur(
            self.etat_session,
            identifiant=identifiant,
            mot_de_passe=mot_de_passe,
            nom_complet=nom_complet,
            organisation=organisation,
        )
        if ok:
            utilisateur = self.etat_session.get("utilisateur_connecte") or {}
            if self.projet.client == "Client Standard":
                self.projet.client = (
                    utilisateur.get("nom_complet")
                    or utilisateur.get("identifiant")
                    or self.projet.client
                )
                self.tab_projet.charger_donnees()
                self.tab_commercial.charger_donnees()
            self._mettre_a_jour_barre_statut()
        return ok, msg

    def effectuer_deconnexion(self):
        deconnecter_utilisateur(self.etat_session)
        self._mettre_a_jour_barre_statut()

    def ouvrir_parametres(self):
        ParametresDialog(self, self)

    def appliquer_parametres(
        self,
        nouvelles_prefs: dict,
        devise: str,
        tarif_kwh: float,
        pr_estime: float,
    ):
        mettre_a_jour_preferences(self.etat_session, nouvelles_prefs)
        self.projet.devise = devise
        self.projet.tarif_kwh = tarif_kwh
        self.projet.pr_estime = pr_estime
        self.projet.resultats = {}
        self.rafraichir_vues()
        if hasattr(self.tab_resultats, "afficher_resultats"):
            self.tab_resultats.afficher_resultats()

    def ouvrir_a_propos(self):
        AProposDialog(self, self)

    def aller_onglet(self, index: int, rafraichir: bool = True):
        if rafraichir:
            self.rafraichir_vues()
        self.notebook.select(index)

    def rafraichir_vues(self):
        self.rafraichir_etat_session()
        self.tab_accueil.rafraichir_liste()
        if hasattr(self.tab_accueil, "rafraichir_session"):
            self.tab_accueil.rafraichir_session()
        self.tab_projet.charger_donnees()
        self.tab_conso.charger_donnees()
        self.tab_pv.charger_donnees()
        self.tab_onduleur.charger_donnees()
        self.tab_regulateur.charger_donnees()
        self.tab_batterie.charger_donnees()
        self.tab_commercial.charger_donnees()
        self._mettre_a_jour_barre_statut()

    def nouveau_projet(self):
        self.projet = ProjetPV()
        self._appliquer_client_actif_au_projet()
        self.rafraichir_vues()
        self.aller_onglet(1, rafraichir=False)

    def sauvegarder_projet_courant(self):
        if not self.exiger_connexion("sauvegarder un projet."):
            return
        try:
            path = sauvegarder_projet(self.projet)
            self.tab_accueil.rafraichir_liste()
            messagebox.showinfo("Sauvegarde réussie", f"Projet enregistré dans :\n{path}")
        except Exception as exc:
            messagebox.showerror("Erreur de sauvegarde", f"Impossible d'enregistrer le projet :\n{exc}")

    def est_connecte(self) -> bool:
        """Retourne True si un utilisateur est authentifié dans la session courante."""
        self.rafraichir_etat_session()
        return bool(self.etat_session.get("utilisateur_connecte"))

    def exiger_connexion(self, motif: str = "accéder aux projets enregistrés.") -> bool:
        """Vérifie la connexion et propose d'ouvrir la fenêtre d'authentification si nécessaire."""
        if self.est_connecte():
            return True
        rep = messagebox.askyesno(
            "Identification requise",
            f"Vous devez vous identifier pour {motif}\n\nSouhaitez-vous vous connecter maintenant ?",
        )
        if rep:
            self.ouvrir_connexion()
        return self.est_connecte()

    def charger_projet_depuis_chemin(self, filepath: str):
        if not self.exiger_connexion("ouvrir un projet enregistré."):
            return
        try:
            self.projet = charger_projet(filepath)
            self.rafraichir_vues()
            if self.projet.resultats:
                self.tab_resultats.afficher_resultats()
            self.aller_onglet(1, rafraichir=False)
        except Exception as exc:
            messagebox.showerror("Erreur de chargement", f"Impossible d'ouvrir le projet :\n{exc}")

    def executer_simulation_et_afficher(self):
        try:
            res_prod = simuler_production_annuelle(self.projet)
            res_eco = analyser_rentabilite(self.projet, res_prod["prod_annuelle_kwh"])
            res_cables = calculer_cables_et_chutes_tension(self.projet)
            self.projet.resultats = {
                "production": res_prod,
                "economie": res_eco,
                "cables": res_cables,
            }
        except Exception as exc:
            messagebox.showerror("Erreur de simulation", f"Échec du calcul :\n{exc}")
            return

        prefs = self.etat_session.get("preferences", {})
        if prefs.get("auto_sauvegarde"):
            try:
                sauvegarder_projet(self.projet)
                self.tab_accueil.rafraichir_liste()
            except Exception as exc:
                messagebox.showwarning(
                    "Sauvegarde automatique ignorée",
                    f"La simulation a réussi mais la sauvegarde automatique a échoué :\n{exc}",
                )
        self.tab_commercial.charger_donnees()
        self.tab_resultats.afficher_resultats()
        self.notebook.select(7)


if __name__ == "__main__":
    app = PVSizerApp()
    app.mainloop()