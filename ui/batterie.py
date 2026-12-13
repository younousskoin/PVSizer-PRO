"""Interface de dimensionnement du parc de batteries."""
import tkinter as tk
from tkinter import ttk, messagebox
from config.settings import BATTERIES_DB
from utils.excel_manager import lire_feuille_excel
from services.dimensionnement import dimensionner_batteries


class BatterieFrame(ttk.Frame):
    def __init__(self, parent, controller):
        super().__init__(parent)
        self.controller = controller
        self.catalogue_bat = lire_feuille_excel(BATTERIES_DB)
        self._build_ui()

    def _build_ui(self):
        main = ttk.Frame(self, padding=16)
        main.pack(fill="both", expand=True)

        ttk.Label(main, text="Dimensionnement du Parc de Stockage Batterie", font=("Segoe UI", 14, "bold"), foreground="#0F2642").pack(anchor="w", pady=(0, 10))

        grp_cat = ttk.LabelFrame(main, text="Catalogue Batteries (data/batteries.xlsx)", padding=12)
        grp_cat.pack(fill="x", pady=(0, 12))

        self.var_choix_bat = tk.StringVar()
        noms = [f"{b['Marque']} — {b['Modele']} ({b['Technologie']} - {b['Tension_Nominale_V']}V {b['Capacite_Ah']}Ah)" for b in self.catalogue_bat]
        self.cb_bat = ttk.Combobox(grp_cat, textvariable=self.var_choix_bat, values=noms, width=56, state="readonly")
        self.cb_bat.grid(row=0, column=0, columnspan=3, padx=4, pady=4, sticky="w")
        ttk.Button(grp_cat, text="Appliquer cette Batterie", command=self._appliquer_catalogue).grid(row=0, column=3, padx=8)

        self.var_marque = tk.StringVar()
        self.var_modele = tk.StringVar()
        self.var_tech = tk.StringVar()
        self.var_vnom = tk.StringVar()
        self.var_cap_ah = tk.StringVar()
        self.var_dod = tk.StringVar()
        self.var_prix = tk.StringVar()
        self.var_autonomie = tk.StringVar(value="1.5")
        self.var_serie = tk.StringVar(value="1")
        self.var_parallele = tk.StringVar(value="1")

        champs = [
            ("Marque :", self.var_marque, 1, 0),
            ("Modèle :", self.var_modele, 1, 2),
            ("Technologie :", self.var_tech, 1, 4),
            ("Tension unitaire (V) :", self.var_vnom, 2, 0),
            ("Capacité (Ah) :", self.var_cap_ah, 2, 2),
            ("DoD Max (%) :", self.var_dod, 2, 4),
            ("Autonomie souhaitée (j) :", self.var_autonomie, 3, 0),
            ("Batteries en Série :", self.var_serie, 3, 2),
            ("Branches Parallèle :", self.var_parallele, 3, 4),
            ("Prix unitaire :", self.var_prix, 4, 0),
        ]
        for lbl, var, r, c in champs:
            ttk.Label(grp_cat, text=lbl).grid(row=r, column=c, sticky="w", padx=4, pady=3)
            ttk.Entry(grp_cat, textvariable=var, width=16).grid(row=r, column=c + 1, sticky="w", padx=4, pady=3)

        ttk.Button(grp_cat, text="Calculer Parc Batterie Optimal", command=self._calculer_auto).grid(row=4, column=4, columnspan=2, padx=4, sticky="e")

        grp_res = ttk.LabelFrame(main, text="Synthèse du Stockage Électrochimique", padding=12)
        grp_res.pack(fill="x")
        self.lbl_synthese = ttk.Label(grp_res, text="", font=("Segoe UI", 10, "bold"), foreground="#1E40AF", justify="left")
        self.lbl_synthese.pack(anchor="w")

        footer = ttk.Frame(main)
        footer.pack(fill="x", pady=(14, 0))
        ttk.Button(footer, text="Lancer la Simulation Complète & Voir les Résultats ->", command=self._valider_et_simuler).pack(side="right")

    def charger_donnees(self):
        bat = self.controller.projet.batterie
        self.var_marque.set(bat.marque)
        self.var_modele.set(bat.modele)
        self.var_tech.set(bat.technologie)
        self.var_vnom.set(str(bat.tension_nominale_v))
        self.var_cap_ah.set(str(bat.capacite_ah))
        self.var_dod.set(str(bat.dod_max_pct))
        self.var_prix.set(str(bat.prix_unitaire))
        self.var_autonomie.set(str(bat.jours_autonomie))
        self.var_serie.set(str(bat.nb_serie))
        self.var_parallele.set(str(bat.nb_parallele))
        self._maj_affichage()

    def _appliquer_catalogue(self):
        idx = self.cb_bat.current()
        if idx < 0:
            return
        r = self.catalogue_bat[idx]
        self.var_marque.set(str(r["Marque"]))
        self.var_modele.set(str(r["Modele"]))
        self.var_tech.set(str(r["Technologie"]))
        self.var_vnom.set(str(r["Tension_Nominale_V"]))
        self.var_cap_ah.set(str(r["Capacite_Ah"]))
        self.var_dod.set(str(r["DoD_Max_pct"]))
        self.var_prix.set(str(r["Prix_Unitaire"]))
        self._synchroniser()
        self._maj_affichage()

    def _synchroniser(self) -> bool:
        try:
            bat = self.controller.projet.batterie
            bat.marque = self.var_marque.get().strip()
            bat.modele = self.var_modele.get().strip()
            bat.technologie = self.var_tech.get().strip()
            bat.tension_nominale_v = float(self.var_vnom.get())
            bat.capacite_ah = float(self.var_cap_ah.get())
            bat.energie_wh = bat.tension_nominale_v * bat.capacite_ah
            bat.dod_max_pct = float(self.var_dod.get())
            bat.prix_unitaire = float(self.var_prix.get())
            bat.jours_autonomie = float(self.var_autonomie.get())
            bat.nb_serie = max(0, int(self.var_serie.get()))
            bat.nb_parallele = max(0, int(self.var_parallele.get()))
            bat.quantite = bat.nb_serie * bat.nb_parallele
            return True
        except ValueError:
            messagebox.showerror("Erreur", "Vérifiez les valeurs numériques du parc batterie.")
            return False

    def _calculer_auto(self):
        if not self._synchroniser():
            return
        res = dimensionner_batteries(self.controller.projet)
        self.var_serie.set(str(res["nb_serie_requis"]))
        self.var_parallele.set(str(res["nb_parallele_requis"]))
        self._synchroniser()
        self._maj_affichage()

    def _maj_affichage(self):
        res = dimensionner_batteries(self.controller.projet)
        bat = self.controller.projet.batterie
        if "Réseau" in self.controller.projet.type_installation and "Hybride" not in self.controller.projet.type_installation:
            self.lbl_synthese.config(text="Installation raccordée réseau sans stockage : aucun parc batterie requis (0 kWh).")
        else:
            couverture_j = (
                bat.capacite_utile_kwh / max(self.controller.projet.consommation_journaliere_kwh, 0.01)
            )
            self.lbl_synthese.config(
                text=(
                    f"Capacité brute recommandée : {res['capacite_requise_kwh']} kWh (Bus DC {res.get('tension_bus_v', 48)} V)\n"
                    f"Configuration retenue : {bat.quantite} batterie(s) ({bat.nb_serie}S x {bat.nb_parallele}P) — "
                    f"Capacité totale : {bat.capacite_totale_kwh:.2f} kWh | Capacité utile (DoD {bat.dod_max_pct}%) : {bat.capacite_utile_kwh:.2f} kWh | "
                    f"Autonomie réelle estimée : {couverture_j:.2f} j (cible : {bat.jours_autonomie:.1f} j)"
                )
            )

    def _valider_et_simuler(self):
        if self._synchroniser():
            self.controller.executer_simulation_et_afficher()
