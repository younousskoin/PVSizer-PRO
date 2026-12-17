"""Écran d'accueil : présentation, création rapide ou ouverture d'un projet existant."""

import os
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from PIL import Image, ImageTk

from config.settings import LOGO_PATH, PROJECTS_DIR
from utils.file_manager import lister_projets


class AccueilFrame(ttk.Frame):
    """Vue d'accueil de PVSizer PRO."""

    def __init__(self, parent, controller):
        super().__init__(parent)
        self.controller = controller
        self.logo_photo = None
        self.projets_paths = []
        self._build_ui()

    def _build_ui(self):
        container = ttk.Frame(self, padding=24)
        container.pack(fill="both", expand=True)

        # ------------------------------------------------------------------
        # En-tête : Logo, Titre, Sous-titre et Actions rapides
        # ------------------------------------------------------------------
        header = ttk.Frame(container)
        header.pack(fill="x", pady=(0, 14))

        self._charger_logo(header)

        title_box = ttk.Frame(header)
        title_box.pack(side="left", fill="x", expand=True)

        ttk.Label(
            title_box,
            text="PVSizer PRO — Ingénierie Solaire & Météo",
            font=("Segoe UI", 18, "bold"),
            foreground="#0F2642",
        ).pack(anchor="w")

        ttk.Label(
            title_box,
            text=(
                "Dimensionnement complet : Météorologie (API Open-Meteo & Base Locale), "
                "Transposition POA, Bilan énergétique, Onduleurs MPPT, Stockage & Rentabilité."
            ),
            font=("Segoe UI", 10),
            foreground="#475569",
            wraplength=680,
            justify="left",
        ).pack(anchor="w", pady=(4, 0))

        quick_actions = ttk.Frame(header)
        quick_actions.pack(side="right", anchor="ne")

        self.btn_accueil_connexion = ttk.Button(
            quick_actions,
            text="Se connecter",
            command=self.controller.ouvrir_connexion,
        )
        self.btn_accueil_connexion.pack(side="left", padx=(0, 6))

        ttk.Button(
            quick_actions,
            text="Paramètres",
            command=self.controller.ouvrir_parametres,
        ).pack(side="left", padx=(0, 6))

        ttk.Button(
            quick_actions,
            text="À propos",
            command=self.controller.ouvrir_a_propos,
        ).pack(side="left")

        # ------------------------------------------------------------------
        # Bandeau d'état de session et préférences
        # ------------------------------------------------------------------
        status_bar = ttk.Frame(container, padding=(10, 6))
        status_bar.pack(fill="x", pady=(0, 12))

        self.lbl_session_banner = ttk.Label(
            status_bar,
            text="",
            font=("Segoe UI", 9, "italic"),
            foreground="#1E3A8A",
        )
        self.lbl_session_banner.pack(side="left", anchor="w")

        self.lbl_projets_count = ttk.Label(
            status_bar,
            text="",
            font=("Segoe UI", 9),
            foreground="#64748B",
        )
        self.lbl_projets_count.pack(side="right", anchor="e")

        # ------------------------------------------------------------------
        # Zone principale : Nouveau projet & Projets enregistrés
        # ------------------------------------------------------------------
        cards_frame = ttk.Frame(container)
        cards_frame.pack(fill="both", expand=True, pady=(0, 14))
        cards_frame.columnconfigure(0, weight=1, uniform="cards")
        cards_frame.columnconfigure(1, weight=1, uniform="cards")
        cards_frame.rowconfigure(0, weight=1)

        # Carte gauche : Nouvelle étude
        card_new = ttk.LabelFrame(
            cards_frame,
            text="Nouvelle Étude Photovoltaïque",
            padding=16,
        )
        card_new.grid(row=0, column=0, sticky="nsew", padx=(0, 8))

        steps_summary = "\n".join([
            "Démarrez un nouveau dimensionnement pas à pas :",
            "  1. Site & Données Météorologiques (GPS / Ville / API)",
            "  2. Profil de consommation électrique",
            "  3. Champ PV, Onduleur & Parc Batterie",
            "  4. Simulation annuelle & Export PDF",
        ])
        ttk.Label(
            card_new,
            text=steps_summary,
            font=("Segoe UI", 10),
            foreground="#1E293B",
            justify="left",
        ).pack(anchor="w", pady=(0, 16))

        ttk.Button(
            card_new,
            text="+ Créer un Nouveau Projet",
            command=self.controller.nouveau_projet,
        ).pack(anchor="w")

        # Carte droite : Projets enregistrés
        card_open = ttk.LabelFrame(
            cards_frame,
            text="Projets Enregistrés (projects/)",
            padding=16,
        )
        card_open.grid(row=0, column=1, sticky="nsew", padx=(8, 0))

        list_container = ttk.Frame(card_open)
        list_container.pack(fill="both", expand=True, pady=(0, 10))

        scrollbar = ttk.Scrollbar(list_container, orient="vertical")
        self.listbox_projets = tk.Listbox(
            list_container,
            height=6,
            font=("Segoe UI", 10),
            activestyle="dotbox",
            selectmode=tk.SINGLE,
            yscrollcommand=scrollbar.set,
        )
        scrollbar.config(command=self.listbox_projets.yview)

        self.listbox_projets.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        self.listbox_projets.bind("<Double-Button-1>", lambda _e: self._ouvrir_selection())

        btn_row = ttk.Frame(card_open)
        btn_row.pack(fill="x")

        self.btn_ouvrir_sel = ttk.Button(
            btn_row,
            text="Ouvrir Sélectionné",
            command=self._ouvrir_selection,
        )
        self.btn_ouvrir_sel.pack(side="left", padx=(0, 6))

        self.btn_parcourir_json = ttk.Button(
            btn_row,
            text="Parcourir (.json)",
            command=self._parcourir_projet,
        )
        self.btn_parcourir_json.pack(side="left", padx=(0, 6))

        ttk.Button(
            btn_row,
            text="Actualiser",
            command=self.rafraichir_liste,
        ).pack(side="right")

        # ------------------------------------------------------------------
        # Pipeline d'ingénierie intégré (6 étapes)
        # ------------------------------------------------------------------
        workflow = ttk.LabelFrame(
            container,
            text="Pipeline Ingénierie Intégré",
            padding=14,
        )
        workflow.pack(fill="x")

        etapes = [
            ("1. Projet & Météo", "Base Excel / API Open-Meteo\nGHI -> POA, T° Min/Max"),
            ("2. Consommation", "Inventaire récepteurs\nPuissance crête & Wh/j"),
            ("3. Champ PV", "Calcul kWc & Calepinage\nCorrection thermique NOCT"),
            ("4. Onduleur & Régul.", "Contrôle Voc à Tmin\nMPPT / PWM & Ratio DC/AC"),
            ("5. Batterie", "Autonomie & DoD\nArchitecture Série/Parallèle"),
            ("6. Résultats & PDF", "Graphiques 12 mois\nVAN, ROI, LCOE & Rapport"),
        ]

        for idx, (titre, desc) in enumerate(etapes):
            box = ttk.Frame(workflow, relief="groove", padding=8)
            box.grid(row=0, column=idx, padx=4, sticky="nsew")
            workflow.columnconfigure(idx, weight=1, uniform="pipeline")

            ttk.Label(
                box,
                text=titre,
                font=("Segoe UI", 9, "bold"),
                foreground="#1E40AF",
            ).pack()
            ttk.Label(
                box,
                text=desc,
                font=("Segoe UI", 8),
                foreground="#334155",
                justify="center",
            ).pack(pady=(4, 0))

        self.rafraichir_liste()
        self.rafraichir_session()

    def _charger_logo(self, parent):
        if not LOGO_PATH or not os.path.exists(LOGO_PATH):
            self.logo_photo = None
            return
        try:
            with Image.open(LOGO_PATH) as img:
                img = img.convert("RGBA")
                max_size = (72, 72)
                img.thumbnail(max_size, Image.Resampling.LANCZOS)
                self.logo_photo = ImageTk.PhotoImage(img)
            lbl_logo = ttk.Label(parent, image=self.logo_photo)
            lbl_logo.pack(side="left", padx=(0, 16))
        except Exception:
            self.logo_photo = None

    def rafraichir_session(self):
        if hasattr(self.controller, "rafraichir_etat_session") and callable(self.controller.rafraichir_etat_session):
            self.controller.rafraichir_etat_session()

        etat = getattr(self.controller, "etat_session", {}) or {}
        utilisateur = etat.get("utilisateur_connecte")
        prefs = etat.get("preferences") or {}

        if utilisateur:
            nom = utilisateur.get("nom_complet") or utilisateur.get("identifiant") or "Utilisateur"
            self.btn_accueil_connexion.config(text=f"Compte ({nom})")
            statut_user = f"Utilisateur connecté : {nom}"
            state_projets = "normal"
        else:
            self.btn_accueil_connexion.config(text="Se connecter")
            statut_user = "Mode invité (Non connecté — identification requise pour ouvrir un projet)"
            state_projets = "disabled"

        self.btn_ouvrir_sel.config(state=state_projets)
        self.btn_parcourir_json.config(state=state_projets)

        theme = prefs.get("theme", "Clair")
        langue = prefs.get("langue", "Français")
        unites = prefs.get("unite_systeme", "Métrique (SI)")

        self.lbl_session_banner.config(
            text=f"{statut_user}  |  Thème : {theme}  |  Langue : {langue}  |  Unités : {unites}"
        )

    def rafraichir_liste(self):
        self.listbox_projets.delete(0, tk.END)
        self.projets_paths = list(lister_projets() or [])

        for path in self.projets_paths:
            self.listbox_projets.insert(tk.END, os.path.basename(path))

        nb = len(self.projets_paths)
        self.lbl_projets_count.config(
            text=f"{nb} projet{'s' if nb > 1 else ''} disponible{'s' if nb > 1 else ''}"
        )

    def _ouvrir_selection(self):
        if not self.controller.exiger_connexion("ouvrir un projet enregistré."):
            return
        sel = self.listbox_projets.curselection()
        if not sel:
            messagebox.showinfo("Sélection", "Veuillez sélectionner un projet dans la liste.")
            return
        index = sel[0]
        if 0 <= index < len(self.projets_paths):
            self.controller.charger_projet_depuis_chemin(self.projets_paths[index])

    def _parcourir_projet(self):
        if not self.controller.exiger_connexion("ouvrir un projet enregistré."):
            return
        initial_dir = PROJECTS_DIR if PROJECTS_DIR and os.path.isdir(PROJECTS_DIR) else os.getcwd()
        path = filedialog.askopenfilename(
            initialdir=initial_dir,
            title="Ouvrir un projet PVSizer PRO",
            filetypes=[("Fichiers Projet JSON", "*.json"), ("Tous les fichiers", "*.*")],
        )
        if path:
            self.controller.charger_projet_depuis_chemin(path)