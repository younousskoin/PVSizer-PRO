"""Point d'entrée principal de l'application PVSizer PRO."""
import os
import sys
import tkinter as tk
from tkinter import ttk, messagebox

ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from config.settings import APP_TITLE
from models.projet import ProjetPV
from utils.file_manager import sauvegarder_projet, charger_projet
from services.production import simuler_production_annuelle
from services.economie import analyser_rentabilite
from services.ingenierie_pro import calculer_cables_et_chutes_tension
from services.session_auth import (
    charger_etat_session,
    connecter_utilisateur,
    deconnecter_utilisateur,
    mettre_a_jour_preferences,
)

from ui.accueil import AccueilFrame
from ui.projet import ProjetFrame
from ui.consommation import ConsommationFrame
from ui.pv import PVFrame
from ui.onduleur import OnduleurFrame
from ui.regulateur import RegulateurFrame
from ui.batterie import BatterieFrame
from ui.resultats import ResultatsFrame
from ui.dialogs_actions import ConnexionDialog, ParametresDialog, AProposDialog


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
        self._appliquer_client_actif_au_projet()

        self._build_menu()
        self._build_topbar()
        self._build_notebook()
        self._build_statusbar()
        self.rafraichir_vues()
        self._mettre_a_jour_barre_statut()

    def _appliquer_client_actif_au_projet(self):
        utilisateur = self.etat_session.get("utilisateur_connecte")
        if utilisateur and self.projet.client == "Client Standard":
            self.projet.client = utilisateur.get("nom_complet") or utilisateur.get("identifiant") or self.projet.client

    def _build_menu(self):
        menubar = tk.Menu(self)
        menu_fichier = tk.Menu(menubar, tearoff=0)
        menu_fichier.add_command(label="Nouveau Projet", command=self.nouveau_projet)
        menu_fichier.add_command(label="Sauvegarder Projet (.json)", command=self.sauvegarder_projet_courant)
        menu_fichier.add_separator()
        menu_fichier.add_command(label="Paramètres", command=self.ouvrir_parametres)
        menu_fichier.add_separator()
        menu_fichier.add_command(label="Quitter", command=self.quit)
        menubar.add_cascade(label="Fichier", menu=menu_fichier)

        menu_calc = tk.Menu(menubar, tearoff=0)
        menu_calc.add_command(label="Lancer la Simulation Complète", command=self.executer_simulation_et_afficher)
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

        ttk.Button(topbar, text="À propos", command=self.ouvrir_a_propos).pack(side="right", padx=(6, 0))
        ttk.Button(topbar, text="Paramètres", command=self.ouvrir_parametres).pack(side="right", padx=(6, 0))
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

        self.notebook.add(self.tab_accueil, text=" Accueil ")
        self.notebook.add(self.tab_projet, text=" Projet & Météo ")
        self.notebook.add(self.tab_conso, text=" Consommation ")
        self.notebook.add(self.tab_pv, text=" Champ PV ")
        self.notebook.add(self.tab_onduleur, text=" Onduleur ")
        self.notebook.add(self.tab_regulateur, text=" Régulateur ")
        self.notebook.add(self.tab_batterie, text=" Batterie ")
        self.notebook.add(self.tab_resultats, text=" Résultats & PDF ")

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
                self.projet.client = utilisateur.get("nom_complet") or utilisateur.get("identifiant") or self.projet.client
                self.tab_projet.charger_donnees()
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
        self.rafraichir_vues()
        self._mettre_a_jour_barre_statut()

    def ouvrir_a_propos(self):
        AProposDialog(self, self)

    def aller_onglet(self, index: int):
        self.rafraichir_vues()
        self.notebook.select(index)

    def rafraichir_vues(self):
        self.tab_accueil.rafraichir_liste()
        if hasattr(self.tab_accueil, "rafraichir_session"):
            self.tab_accueil.rafraichir_session()
        self.tab_projet.charger_donnees()
        self.tab_conso.charger_donnees()
        self.tab_pv.charger_donnees()
        self.tab_onduleur.charger_donnees()
        self.tab_regulateur.charger_donnees()
        self.tab_batterie.charger_donnees()
        self._mettre_a_jour_barre_statut()

    def nouveau_projet(self):
        self.projet = ProjetPV()
        self._appliquer_client_actif_au_projet()
        self.rafraichir_vues()
        self.aller_onglet(1)

    def sauvegarder_projet_courant(self):
        path = sauvegarder_projet(self.projet)
        self.tab_accueil.rafraichir_liste()
        messagebox.showinfo("Sauvegarde réussie", f"Projet enregistré dans :\n{path}")

    def est_connecte(self) -> bool:
        """Retourne True si un utilisateur est authentifié dans la session courante."""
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
            self.aller_onglet(1)
        except Exception as exc:
            messagebox.showerror("Erreur de chargement", f"Impossible d'ouvrir le projet :\n{exc}")

    def executer_simulation_et_afficher(self):
        res_prod = simuler_production_annuelle(self.projet)
        res_eco = analyser_rentabilite(self.projet, res_prod["prod_annuelle_kwh"])
        res_cables = calculer_cables_et_chutes_tension(self.projet)
        self.projet.resultats = {
            "production": res_prod,
            "economie": res_eco,
            "cables": res_cables,
        }
        prefs = self.etat_session.get("preferences", {})
        if prefs.get("auto_sauvegarde"):
            try:
                sauvegarder_projet(self.projet)
                self.tab_accueil.rafraichir_liste()
            except Exception:
                pass
        self.tab_resultats.afficher_resultats()
        self.notebook.select(7)


if __name__ == "__main__":
    app = PVSizerApp()
    app.mainloop()
