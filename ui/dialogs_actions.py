"""Fenêtres modales pour : Se connecter / Compte, Paramètres (style HOMER) et À propos."""

import os
import tkinter as tk
from tkinter import messagebox, ttk

import config.settings as settings
from config.settings import (
    APP_TITLE,
    APP_VERSION,
    COEFF_TEMP_PUISSANCE,
    COEFF_TEMP_VOC,
    COUT_MAINTENANCE_PCT,
    DATA_DIR,
    DEVISE_DEFAULT,
    DUREE_VIE_PROJET_ANS,
    NOCT_DEFAULT,
    PERTES_CABLES_DEFAULT,
    PR_DEFAULT,
    PROJECTS_DIR,
    REPORTS_DIR,
    TARIFS_DEVISE_DEFAUT,
    TAUX_ACTUALISATION,
    TEMP_STC,
)


def _ouvrir_en_modal(dialog: tk.Toplevel, parent: tk.Misc) -> None:
    """Configure une fenêtre modale proprement sans risquer d'erreur Tcl sur grab_set."""
    dialog.transient(parent)
    dialog.update_idletasks()
    try:
        dialog.wait_visibility()
        dialog.grab_set()
    except tk.TclError:
        pass


def _nom_dossier_racine() -> str:
    """Retourne le nom du répertoire racine du projet de manière fiable."""
    for attr in ("BASE_DIR", "ROOT_DIR", "PROJECT_ROOT"):
        chemin = getattr(settings, attr, None)
        if chemin:
            nom = os.path.basename(os.path.normpath(chemin))
            if nom:
                return nom
    parent_dir = os.path.dirname(os.path.normpath(DATA_DIR))
    return os.path.basename(parent_dir) or os.path.basename(os.path.normpath(DATA_DIR))


class ConnexionDialog(tk.Toplevel):
    """Boîte de dialogue de connexion / gestion du compte utilisateur."""

    def __init__(self, parent, controller):
        super().__init__(parent)
        self.controller = controller
        self.title("Se connecter — PVSizer PRO")
        self.geometry("460x380")
        self.minsize(430, 350)
        self._build_ui()
        _ouvrir_en_modal(self, parent)

    def _build_ui(self):
        container = ttk.Frame(self, padding=18)
        container.pack(fill="both", expand=True)

        utilisateur = (self.controller.etat_session or {}).get("utilisateur_connecte")

        ttk.Label(
            container,
            text="Authentification & Profil Utilisateur",
            font=("Segoe UI", 13, "bold"),
            foreground="#0F2642",
        ).pack(anchor="w")
        ttk.Label(
            container,
            text="Identification requise pour ouvrir ou charger un projet enregistré.",
            font=("Segoe UI", 9),
            foreground="#475569",
            wraplength=415,
        ).pack(anchor="w", pady=(2, 12))

        if utilisateur:
            cadre_actif = ttk.LabelFrame(container, text="Session Active", padding=12)
            cadre_actif.pack(fill="x", pady=(0, 14))
            ttk.Label(
                cadre_actif,
                text=f"Nom complet : {utilisateur.get('nom_complet', '—')}",
                font=("Segoe UI", 10, "bold"),
            ).pack(anchor="w")
            ttk.Label(
                cadre_actif,
                text=f"Identifiant : {utilisateur.get('identifiant', '—')}",
                font=("Segoe UI", 9),
            ).pack(anchor="w", pady=(2, 0))
            if utilisateur.get("organisation"):
                ttk.Label(
                    cadre_actif,
                    text=f"Organisation : {utilisateur.get('organisation')}",
                    font=("Segoe UI", 9),
                ).pack(anchor="w", pady=(2, 0))
            ttk.Label(
                cadre_actif,
                text=f"Connecté depuis : {utilisateur.get('connecte_le', '—')}",
                font=("Segoe UI", 8),
                foreground="#475569",
            ).pack(anchor="w", pady=(4, 0))

            btn_row = ttk.Frame(container)
            btn_row.pack(fill="x", pady=(8, 0))
            ttk.Button(
                btn_row,
                text="Se déconnecter",
                command=self._deconnecter,
            ).pack(side="left")
            ttk.Button(
                btn_row,
                text="Fermer",
                command=self.destroy,
            ).pack(side="right")
            return

        form = ttk.LabelFrame(container, text="Identifiants de Connexion", padding=12)
        form.pack(fill="x")

        ttk.Label(form, text="Identifiant ou E-mail *").grid(row=0, column=0, sticky="w", pady=4)
        self.entry_ident = ttk.Entry(form, width=34)
        self.entry_ident.grid(row=0, column=1, sticky="ew", pady=4, padx=(8, 0))
        self.entry_ident.focus_set()

        ttk.Label(form, text="Mot de passe *").grid(row=1, column=0, sticky="w", pady=4)
        self.entry_mdp = ttk.Entry(form, width=34, show="*")
        self.entry_mdp.grid(row=1, column=1, sticky="ew", pady=4, padx=(8, 0))

        ttk.Label(form, text="Nom complet (optionnel)").grid(row=2, column=0, sticky="w", pady=4)
        self.entry_nom = ttk.Entry(form, width=34)
        self.entry_nom.grid(row=2, column=1, sticky="ew", pady=4, padx=(8, 0))

        ttk.Label(form, text="Organisation / Bureau").grid(row=3, column=0, sticky="w", pady=4)
        self.entry_org = ttk.Entry(form, width=34)
        self.entry_org.grid(row=3, column=1, sticky="ew", pady=4, padx=(8, 0))

        form.columnconfigure(1, weight=1)

        ttk.Label(
            container,
            text="Compte démo : identifiant = ingenieur | mot de passe = pvsizer123",
            font=("Segoe UI", 8),
            foreground="#64748B",
            wraplength=415,
        ).pack(anchor="w", pady=(10, 12))

        actions = ttk.Frame(container)
        actions.pack(fill="x")
        ttk.Button(actions, text="Valider la connexion", command=self._valider).pack(side="left")
        ttk.Button(actions, text="Annuler", command=self.destroy).pack(side="right")

    def _valider(self):
        ok, msg = self.controller.effectuer_connexion(
            identifiant=self.entry_ident.get(),
            mot_de_passe=self.entry_mdp.get(),
            nom_complet=self.entry_nom.get(),
            organisation=self.entry_org.get(),
        )
        if not ok:
            messagebox.showwarning("Connexion", msg, parent=self)
            return
        messagebox.showinfo("Connexion réussie", msg, parent=self)
        self.destroy()

    def _deconnecter(self):
        self.controller.effectuer_deconnexion()
        messagebox.showinfo("Déconnexion", "Vous êtes maintenant déconnecté.", parent=self)
        self.destroy()


class ParametresDialog(tk.Toplevel):
    """Boîte de dialogue de paramétrage structurée façon HOMER (Général / Modèle PV / Économie)."""

    def __init__(self, parent, controller):
        super().__init__(parent)
        self.controller = controller
        self.title("Paramètres (Style HOMER) — PVSizer PRO")
        self.geometry("580x490")
        self.minsize(540, 450)
        self._build_ui()
        _ouvrir_en_modal(self, parent)

    def _tarif_par_defaut(self, devise: str) -> float:
        if devise in TARIFS_DEVISE_DEFAUT:
            return float(TARIFS_DEVISE_DEFAUT[devise])
        if DEVISE_DEFAULT in TARIFS_DEVISE_DEFAUT:
            return float(TARIFS_DEVISE_DEFAUT[DEVISE_DEFAULT])
        return 0.18

    def _remplir_tarif(self, valeur: float | str) -> None:
        self.entry_tarif.delete(0, tk.END)
        self.entry_tarif.insert(0, str(valeur))

    def _on_devise_change(self, _event=None) -> None:
        devise_selectionnee = self.combo_devise.get()
        if devise_selectionnee in TARIFS_DEVISE_DEFAUT:
            self._remplir_tarif(TARIFS_DEVISE_DEFAUT[devise_selectionnee])

    def _build_ui(self):
        container = ttk.Frame(self, padding=14)
        container.pack(fill="both", expand=True)

        prefs = (self.controller.etat_session or {}).get("preferences") or {}
        projet = self.controller.projet

        ttk.Label(
            container,
            text="Paramètres d'Étude & Simulation (HOMER)",
            font=("Segoe UI", 13, "bold"),
            foreground="#0F2642",
        ).pack(anchor="w", pady=(0, 8))

        notebook = ttk.Notebook(container)
        notebook.pack(fill="both", expand=True)

        # Onglet 1 : Général & Interface
        tab_gen = ttk.Frame(notebook, padding=12)
        notebook.add(tab_gen, text=" Général & Interface ")

        ttk.Label(tab_gen, text="Thème visuel :").grid(row=0, column=0, sticky="w", pady=5)
        self.combo_theme = ttk.Combobox(
            tab_gen, values=["Clair", "Bleu Acier"], state="readonly", width=26
        )
        self.combo_theme.set(prefs.get("theme", "Clair"))
        self.combo_theme.grid(row=0, column=1, sticky="w", pady=5, padx=(10, 0))

        ttk.Label(tab_gen, text="Langue d'interface :").grid(row=1, column=0, sticky="w", pady=5)
        self.combo_langue = ttk.Combobox(
            tab_gen, values=["Français", "English"], state="readonly", width=26
        )
        self.combo_langue.set(prefs.get("langue", "Français"))
        self.combo_langue.grid(row=1, column=1, sticky="w", pady=5, padx=(10, 0))

        ttk.Label(tab_gen, text="Système d'unités :").grid(row=2, column=0, sticky="w", pady=5)
        self.combo_unite = ttk.Combobox(
            tab_gen, values=["Métrique (SI)", "Impérial"], state="readonly", width=26
        )
        self.combo_unite.set(prefs.get("unite_systeme", "Métrique (SI)"))
        self.combo_unite.grid(row=2, column=1, sticky="w", pady=5, padx=(10, 0))

        self.var_autosave = tk.BooleanVar(value=bool(prefs.get("auto_sauvegarde", False)))
        ttk.Checkbutton(
            tab_gen,
            text="Sauvegarder automatiquement après chaque simulation",
            variable=self.var_autosave,
        ).grid(row=3, column=0, columnspan=2, sticky="w", pady=(10, 0))

        # Onglet 2 : Modèle Physique PV & Pertes (style HOMER)
        tab_pv = ttk.Frame(notebook, padding=12)
        notebook.add(tab_pv, text=" Modèle PV & Pertes ")

        ttk.Label(tab_pv, text="Performance Ratio (PR) :").grid(row=0, column=0, sticky="w", pady=5)
        self.entry_pr = ttk.Entry(tab_pv, width=22)
        self.entry_pr.insert(0, str(getattr(projet, "pr_estime", PR_DEFAULT)))
        self.entry_pr.grid(row=0, column=1, sticky="w", pady=5, padx=(10, 0))

        ttk.Label(tab_pv, text="Pertes câbles par défaut :").grid(row=1, column=0, sticky="w", pady=5)
        self.lbl_pertes = ttk.Label(tab_pv, text=f"{PERTES_CABLES_DEFAULT * 100:.1f} %")
        self.lbl_pertes.grid(row=1, column=1, sticky="w", pady=5, padx=(10, 0))

        ttk.Label(tab_pv, text="Température de référence STC :").grid(row=2, column=0, sticky="w", pady=5)
        ttk.Label(
            tab_pv, text=f"{TEMP_STC:.1f} °C (NOCT défaut : {NOCT_DEFAULT:.1f} °C)"
        ).grid(row=2, column=1, sticky="w", pady=5, padx=(10, 0))

        ttk.Label(tab_pv, text="Coeff. thermique Puissance / Voc :").grid(
            row=3, column=0, sticky="w", pady=5
        )
        ttk.Label(
            tab_pv,
            text=f"{COEFF_TEMP_PUISSANCE * 100:.2f}%/°C  |  {COEFF_TEMP_VOC * 100:.2f}%/°C",
        ).grid(row=3, column=1, sticky="w", pady=5, padx=(10, 0))

        # Onglet 3 : Économie (HOMER : Devise, Tarif, Durée, Actualisation)
        tab_eco = ttk.Frame(notebook, padding=12)
        notebook.add(tab_eco, text=" Économie (HOMER) ")

        devise_initiale = getattr(projet, "devise", DEVISE_DEFAULT)
        tarif_initial = getattr(projet, "tarif_kwh", self._tarif_par_defaut(devise_initiale))

        ttk.Label(tab_eco, text="Devise :").grid(row=0, column=0, sticky="w", pady=5)
        self.combo_devise = ttk.Combobox(
            tab_eco,
            values=list(TARIFS_DEVISE_DEFAUT.keys()),
            state="readonly",
            width=24,
        )
        self.combo_devise.set(devise_initiale)
        self.combo_devise.grid(row=0, column=1, sticky="w", pady=5, padx=(10, 0))
        self.combo_devise.bind("<<ComboboxSelected>>", self._on_devise_change)

        ttk.Label(tab_eco, text="Tarif de référence (kWh) :").grid(row=1, column=0, sticky="w", pady=5)
        self.entry_tarif = ttk.Entry(tab_eco, width=26)
        self._remplir_tarif(tarif_initial)
        self.entry_tarif.grid(row=1, column=1, sticky="w", pady=5, padx=(10, 0))

        ttk.Label(tab_eco, text="Durée de vie du projet :").grid(row=2, column=0, sticky="w", pady=5)
        ttk.Label(tab_eco, text=f"{DUREE_VIE_PROJET_ANS} ans").grid(
            row=2, column=1, sticky="w", pady=5, padx=(10, 0)
        )

        ttk.Label(tab_eco, text="Taux d'actualisation réel :").grid(row=3, column=0, sticky="w", pady=5)
        ttk.Label(tab_eco, text=f"{TAUX_ACTUALISATION * 100:.1f} % / an").grid(
            row=3, column=1, sticky="w", pady=5, padx=(10, 0)
        )

        ttk.Label(tab_eco, text="O&M annuel par défaut :").grid(row=4, column=0, sticky="w", pady=5)
        ttk.Label(tab_eco, text=f"{COUT_MAINTENANCE_PCT * 100:.1f} % du CAPEX").grid(
            row=4, column=1, sticky="w", pady=5, padx=(10, 0)
        )

        btn_row = ttk.Frame(container)
        btn_row.pack(fill="x", pady=(10, 0))
        ttk.Button(btn_row, text="Réinitialiser défauts", command=self._reinitialiser).pack(
            side="left"
        )
        ttk.Button(btn_row, text="Annuler", command=self.destroy).pack(side="right", padx=(6, 0))
        ttk.Button(btn_row, text="Enregistrer", command=self._enregistrer).pack(side="right")

    def _reinitialiser(self):
        self.combo_theme.set("Clair")
        self.combo_langue.set("Français")
        self.combo_unite.set("Métrique (SI)")
        self.var_autosave.set(False)
        self.combo_devise.set(DEVISE_DEFAULT)
        self._remplir_tarif(self._tarif_par_defaut(DEVISE_DEFAULT))
        self.entry_pr.delete(0, tk.END)
        self.entry_pr.insert(0, str(PR_DEFAULT))

    def _enregistrer(self):
        try:
            tarif = float(self.entry_tarif.get().strip().replace(",", "."))
        except ValueError:
            messagebox.showwarning(
                "Tarif invalide",
                "Veuillez saisir un tarif kWh numérique valide.",
                parent=self,
            )
            return

        if tarif <= 0:
            messagebox.showwarning(
                "Tarif invalide",
                "Le tarif de référence par kWh doit être strictement supérieur à 0.",
                parent=self,
            )
            return

        try:
            pr = float(self.entry_pr.get().strip().replace(",", "."))
        except ValueError:
            messagebox.showwarning(
                "PR invalide",
                "Veuillez saisir un Performance Ratio (PR) numérique valide.",
                parent=self,
            )
            return

        if not (0.20 <= pr <= 1.00):
            messagebox.showwarning(
                "PR hors plage",
                "Le Performance Ratio (PR) doit être compris entre 0.20 et 1.00.",
                parent=self,
            )
            return

        nouvelles_prefs = {
            "theme": self.combo_theme.get(),
            "langue": self.combo_langue.get(),
            "unite_systeme": self.combo_unite.get(),
            "auto_sauvegarde": bool(self.var_autosave.get()),
        }
        self.controller.appliquer_parametres(
            nouvelles_prefs=nouvelles_prefs,
            devise=self.combo_devise.get(),
            tarif_kwh=tarif,
            pr_estime=pr,
        )
        messagebox.showinfo("Paramètres", "Paramètres enregistrés et appliqués.", parent=self)
        self.destroy()


class AProposDialog(tk.Toplevel):
    """Boîte de dialogue d'information « À propos » structurée façon HOMER."""

    def __init__(self, parent, controller):
        super().__init__(parent)
        self.controller = controller
        self.title("À propos — PVSizer PRO")
        self.geometry("560x440")
        self.minsize(520, 410)
        self._build_ui()
        _ouvrir_en_modal(self, parent)

    def _build_ui(self):
        container = ttk.Frame(self, padding=16)
        container.pack(fill="both", expand=True)

        ttk.Label(
            container,
            text=APP_TITLE,
            font=("Segoe UI", 12, "bold"),
            foreground="#0F2642",
            wraplength=520,
        ).pack(anchor="w")
        ttk.Label(
            container,
            text=(
                f"Version : {APP_VERSION}  |  "
                "Modélisation hybride & dimensionnement PV (référence HOMER)"
            ),
            font=("Segoe UI", 9, "bold"),
            foreground="#1E40AF",
            wraplength=520,
        ).pack(anchor="w", pady=(4, 10))

        notebook = ttk.Notebook(container)
        notebook.pack(fill="both", expand=True)

        tab_sys = ttk.Frame(notebook, padding=12)
        notebook.add(tab_sys, text=" Système & Répertoires ")

        lignes_sys = [
            (
                f"Durée de vie d'étude : {DUREE_VIE_PROJET_ANS} ans | "
                f"Taux d'actualisation : {TAUX_ACTUALISATION * 100:.1f}%"
            ),
            (
                f"Maintenance annuelle par défaut : {COUT_MAINTENANCE_PCT * 100:.1f}% | "
                f"Pertes câbles : {PERTES_CABLES_DEFAULT * 100:.1f}%"
            ),
            f"Répertoire racine : {_nom_dossier_racine()}/",
            f"Bases de données : {os.path.basename(os.path.normpath(DATA_DIR))}/",
            f"Projets enregistrés : {os.path.basename(os.path.normpath(PROJECTS_DIR))}/",
            f"Rapports générés : {os.path.basename(os.path.normpath(REPORTS_DIR))}/",
        ]
        for texte in lignes_sys:
            ttk.Label(
                tab_sys, text=texte, font=("Segoe UI", 9), wraplength=500, justify="left"
            ).pack(anchor="w", pady=2)

        tab_mod = ttk.Frame(notebook, padding=12)
        notebook.add(tab_mod, text=" Modules & Méthodologie ")

        lignes_mod = [
            "• Météorologie : Base locale Excel & API Open-Meteo (GHI -> POA, T° min/max).",
            "• Charges : Inventaire équipements, puissance appelée, pointe de démarrage & kWh/j.",
            (
                "• Composants : Champ PV (kWc, séries/parallèles, NOCT), "
                "Onduleur MPPT, Régulateur, Batterie."
            ),
            (
                "• Économie & Ingénierie : CAPEX, OPEX, VAN, TRI/ROI, LCOE, "
                "chutes de tension & export PDF."
            ),
        ]
        for texte in lignes_mod:
            ttk.Label(
                tab_mod, text=texte, font=("Segoe UI", 9), wraplength=500, justify="left"
            ).pack(anchor="w", pady=3)

        ttk.Button(container, text="Fermer", command=self.destroy).pack(anchor="e", pady=(10, 0))