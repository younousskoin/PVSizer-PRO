"""Interface de sélection et de dimensionnement des régulateurs de charge solaire (MPPT / PWM)."""
import tkinter as tk
from tkinter import ttk, messagebox
from config.settings import REGULATEURS_DB
from utils.excel_manager import lire_feuille_excel
from services.dimensionnement import dimensionner_regulateur


class RegulateurFrame(ttk.Frame):
    def __init__(self, parent, controller):
        super().__init__(parent)
        self.controller = controller
        self.catalogue_reg = lire_feuille_excel(REGULATEURS_DB)
        self._build_ui()

    def _build_ui(self):
        main = ttk.Frame(self, padding=16)
        main.pack(fill="both", expand=True)

        header = ttk.Frame(main)
        header.pack(fill="x", pady=(0, 10))
        ttk.Label(
            header,
            text="Dimensionnement du Régulateur de Charge Solaire (MPPT / PWM)",
            font=("Segoe UI", 14, "bold"),
            foreground="#0F2642",
        ).pack(side="left")

        self.var_actif = tk.BooleanVar(value=False)
        chk_actif = ttk.Checkbutton(
            header,
            text="Activer un régulateur externe dédié (couplage DC)",
            variable=self.var_actif,
            command=self._verifier,
        )
        chk_actif.pack(side="right")

        grp_cat = ttk.LabelFrame(main, text="Catalogue Régulateurs de Charge (data/regulateurs.xlsx — 150 références)", padding=12)
        grp_cat.pack(fill="x", pady=(0, 12))

        ttk.Label(grp_cat, text="Filtre / Modèle :").grid(row=0, column=0, sticky="w", padx=4, pady=4)
        self.var_choix_reg = tk.StringVar()
        noms = [
            f"{r['Marque']} — {r['Modele']} ({r['Type_Regulation']} | {r['Courant_Max_A']}A / {r['Tension_PV_Max_V']}V)"
            for r in self.catalogue_reg
        ]
        self.cb_reg = ttk.Combobox(grp_cat, textvariable=self.var_choix_reg, values=noms, width=54, state="readonly")
        self.cb_reg.grid(row=0, column=1, columnspan=3, padx=4, pady=4, sticky="w")
        ttk.Button(grp_cat, text="Appliquer ce Régulateur", command=self._appliquer_catalogue).grid(row=0, column=4, columnspan=2, padx=8, sticky="w")

        self.var_marque = tk.StringVar()
        self.var_modele = tk.StringVar()
        self.var_type = tk.StringVar()
        self.var_imax = tk.StringVar()
        self.var_vpv_max = tk.StringVar()
        self.var_vbat = tk.StringVar()
        self.var_rdt = tk.StringVar()
        self.var_qte = tk.StringVar(value="1")
        self.var_prix = tk.StringVar()

        champs = [
            ("Marque :", self.var_marque, 1, 0),
            ("Modèle :", self.var_modele, 1, 2),
            ("Technologie :", self.var_type, 1, 4),
            ("Courant Max (A) :", self.var_imax, 2, 0),
            ("Tension PV Max (V) :", self.var_vpv_max, 2, 2),
            ("Tension Batterie :", self.var_vbat, 2, 4),
            ("Rendement (%) :", self.var_rdt, 3, 0),
            ("Quantité :", self.var_qte, 3, 2),
            ("Prix unitaire :", self.var_prix, 3, 4),
        ]
        for lbl, var, r, c in champs:
            ttk.Label(grp_cat, text=lbl).grid(row=r, column=c, sticky="w", padx=4, pady=3)
            ttk.Entry(grp_cat, textvariable=var, width=16).grid(row=r, column=c + 1, sticky="w", padx=4, pady=3)

        btn_bar = ttk.Frame(grp_cat)
        btn_bar.grid(row=4, column=0, columnspan=6, sticky="ew", pady=(8, 0))
        ttk.Button(btn_bar, text="Calculer Nombre Optimal", command=self._calculer_auto).pack(side="left", padx=4)
        ttk.Button(btn_bar, text="Vérifier Compatibilité Électrique & Thermique", command=self._verifier).pack(side="right", padx=4)

        grp_diag = ttk.LabelFrame(main, text="Diagnostic & Dimensionnement du Régulateur de Charge", padding=12)
        grp_diag.pack(fill="both", expand=True)

        self.txt_diag = tk.Text(grp_diag, height=8, font=("Consolas", 10), state="disabled", bg="#F8FAFC")
        self.txt_diag.pack(fill="both", expand=True)

        footer = ttk.Frame(main)
        footer.pack(fill="x", pady=(10, 0))
        ttk.Button(footer, text="Valider le Régulateur & Passer au Stockage ->", command=self._valider_et_suivant).pack(side="right")

    def charger_donnees(self):
        reg = self.controller.projet.regulateur
        self.var_actif.set(bool(reg.actif))
        self.var_marque.set(reg.marque)
        self.var_modele.set(reg.modele)
        self.var_type.set(reg.type_regulation)
        self.var_imax.set(str(reg.courant_max_a))
        self.var_vpv_max.set(str(reg.tension_pv_max_v))
        self.var_vbat.set(str(reg.tension_batterie_v))
        self.var_rdt.set(str(reg.rendement_pct))
        self.var_qte.set(str(max(1, reg.quantite) if reg.actif else reg.quantite))
        self.var_prix.set(str(reg.prix_unitaire))
        self._verifier()

    def _appliquer_catalogue(self):
        idx = self.cb_reg.current()
        if idx < 0:
            return
        r = self.catalogue_reg[idx]
        self.var_actif.set(True)
        self.var_marque.set(str(r["Marque"]))
        self.var_modele.set(str(r["Modele"]))
        self.var_type.set(str(r["Type_Regulation"]))
        self.var_imax.set(str(r["Courant_Max_A"]))
        self.var_vpv_max.set(str(r["Tension_PV_Max_V"]))
        self.var_vbat.set(str(r["Tension_Batterie_V"]))
        self.var_rdt.set(str(r["Rendement_pct"]))
        self.var_prix.set(str(r["Prix_Unitaire"]))
        if int(float(self.var_qte.get() or 0)) <= 0:
            self.var_qte.set("1")
        self._verifier()

    def _synchroniser(self) -> bool:
        try:
            reg = self.controller.projet.regulateur
            reg.actif = bool(self.var_actif.get())
            reg.marque = self.var_marque.get().strip()
            reg.modele = self.var_modele.get().strip()
            reg.type_regulation = self.var_type.get().strip()
            reg.courant_max_a = float(self.var_imax.get())
            reg.tension_pv_max_v = float(self.var_vpv_max.get())
            reg.tension_batterie_v = self.var_vbat.get().strip()
            reg.rendement_pct = float(self.var_rdt.get())
            reg.quantite = max(0, int(self.var_qte.get())) if reg.actif else 0
            reg.prix_unitaire = float(self.var_prix.get())
            return True
        except ValueError:
            messagebox.showerror("Erreur", "Paramètres numériques du régulateur invalides.")
            return False

    def _calculer_auto(self):
        self.var_actif.set(True)
        if not self._synchroniser():
            return
        diag = dimensionner_regulateur(self.controller.projet)
        self.var_qte.set(str(diag["nb_regulateurs_recommande"]))
        self._verifier()

    def _verifier(self):
        if not self._synchroniser():
            return
        reg = self.controller.projet.regulateur
        diag = dimensionner_regulateur(self.controller.projet)
        t_min = self.controller.projet.meteo.temp_min_record

        if not reg.actif:
            lignes = [
                "MODE : Régulation MPPT intégrée à l'onduleur hybride / réseau (régulateur externe désactivé).",
                "• Cochez « Activer un régulateur externe dédié » ou appliquez un modèle du catalogue pour dimensionner un contrôleur MPPT/PWM séparé.",
                f"• À titre indicatif pour ce champ PV ({self.controller.projet.panneau.puissance_totale_kwc:.2f} kWc) sur bus {diag['tension_bus_v']:.0f} V :",
                f"  - Courant de charge requis : {diag['courant_charge_requis_a']} A",
                f"  - Tension Voc string à {t_min}°C : {diag['voc_string_v']} V",
                f"  - Quantité suggérée ({reg.modele}) : {diag['nb_regulateurs_recommande']} unité(s)",
            ]
        else:
            lignes = [
                f"• Régulateur actif : {reg.marque} {reg.modele} ({reg.type_regulation}) × {reg.quantite} unité(s)",
                f"• Tension Voc string à Tmin ({t_min}°C) : {diag['voc_string_v']} V  (Limite PV Max régulateur : {reg.tension_pv_max_v} V)",
                f"• Courant de charge requis (bus {diag['tension_bus_v']:.0f} V) : {diag['courant_charge_requis_a']} A  |  Capacité installée : {diag['courant_installe_a']} A",
                f"• Nombre de régulateurs recommandé : {diag['nb_regulateurs_recommande']}  |  Coût total régulation : {reg.cout_total:,.2f} {self.controller.projet.devise}",
                "-" * 75,
            ]
            if diag["alertes"]:
                lignes.extend(diag["alertes"])
            else:
                lignes.append("CONFORME : Le régulateur de charge est correctement dimensionné pour ce champ PV.")

        self.txt_diag.config(state="normal")
        self.txt_diag.delete("1.0", tk.END)
        self.txt_diag.insert(tk.END, "\n".join(lignes))
        self.txt_diag.config(state="disabled")

    def _valider_et_suivant(self):
        if self._synchroniser():
            self.controller.aller_onglet(6)
