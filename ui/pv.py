"""Interface de sélection des panneaux solaires et de dimensionnement du champ PV."""
import tkinter as tk
from tkinter import ttk, messagebox
from config.settings import PANNEAUX_DB
from utils.excel_manager import lire_feuille_excel
from services.dimensionnement import dimensionner_champ_pv

class PVFrame(ttk.Frame):
    def __init__(self, parent, controller):
        super().__init__(parent)
        self.controller = controller
        self.catalogue_pv = lire_feuille_excel(PANNEAUX_DB)
        self._build_ui()

    def _build_ui(self):
        main = ttk.Frame(self, padding=16)
        main.pack(fill="both", expand=True)

        ttk.Label(main, text="Dimensionnement du Champ Photovoltaïque", font=("Segoe UI", 14, "bold"), foreground="#0F2642").pack(anchor="w", pady=(0, 10))

        grp_cat = ttk.LabelFrame(main, text="Sélection du Module PV (data/panneaux.xlsx)", padding=12)
        grp_cat.pack(fill="x", pady=(0, 12))

        self.var_choix_pv = tk.StringVar()
        noms_pv = [f"{p['Marque']} — {p['Modele']} ({p['Puissance_Wc']} Wc)" for p in self.catalogue_pv]
        self.cb_pv = ttk.Combobox(grp_cat, textvariable=self.var_choix_pv, values=noms_pv, width=48, state="readonly")
        self.cb_pv.grid(row=0, column=0, columnspan=3, padx=4, pady=4, sticky="w")
        ttk.Button(grp_cat, text="Appliquer ce Module", command=self._appliquer_module_catalogue).grid(row=0, column=3, padx=8)

        self.var_marque = tk.StringVar()
        self.var_modele = tk.StringVar()
        self.var_pwc = tk.StringVar()
        self.var_voc = tk.StringVar()
        self.var_vmp = tk.StringVar()
        self.var_isc = tk.StringVar()
        self.var_imp = tk.StringVar()
        self.var_surf = tk.StringVar()
        self.var_prix = tk.StringVar()

        specs = [
            ("Marque :", self.var_marque, 1, 0),
            ("Modèle :", self.var_modele, 1, 2),
            ("Puissance (Wc) :", self.var_pwc, 1, 4),
            ("Voc (V) :", self.var_voc, 2, 0),
            ("Vmp (V) :", self.var_vmp, 2, 2),
            ("Isc (A) :", self.var_isc, 2, 4),
            ("Imp (A) :", self.var_imp, 3, 0),
            ("Surface (m²) :", self.var_surf, 3, 2),
            ("Prix unitaire :", self.var_prix, 3, 4),
        ]
        for lbl, var, r, c in specs:
            ttk.Label(grp_cat, text=lbl).grid(row=r, column=c, sticky="w", padx=4, pady=3)
            ttk.Entry(grp_cat, textvariable=var, width=16).grid(row=r, column=c+1, sticky="w", padx=4, pady=3)

        grp_dim = ttk.LabelFrame(main, text="Dimensionnement Automatique & Configuration Strings", padding=12)
        grp_dim.pack(fill="x", pady=(0, 12))

        self.lbl_reco = ttk.Label(grp_dim, text="", font=("Segoe UI", 10, "bold"), foreground="#0369A1")
        self.lbl_reco.grid(row=0, column=0, columnspan=6, sticky="w", pady=(0, 8))

        self.var_serie = tk.StringVar(value="1")
        self.var_parallele = tk.StringVar(value="1")

        ttk.Label(grp_dim, text="Modules en Série (par string) :").grid(row=1, column=0, padx=4, sticky="w")
        ttk.Entry(grp_dim, textvariable=self.var_serie, width=10).grid(row=1, column=1, padx=4)

        ttk.Label(grp_dim, text="Strings en Parallèle :").grid(row=1, column=2, padx=4, sticky="w")
        ttk.Entry(grp_dim, textvariable=self.var_parallele, width=10).grid(row=1, column=3, padx=4)

        ttk.Button(grp_dim, text="⚡ Calculer & Appliquer Recommandation", command=self._calculer_auto).grid(row=1, column=4, padx=12)

        self.lbl_bilan_pv = ttk.Label(grp_dim, text="", font=("Segoe UI", 10, "bold"), foreground="#15803D")
        self.lbl_bilan_pv.grid(row=2, column=0, columnspan=6, sticky="w", pady=(10, 0))

        footer = ttk.Frame(main)
        footer.pack(fill="x", pady=(12, 0))
        ttk.Button(footer, text="Valider le Champ PV & Passer à l'Onduleur ➔", command=self._valider_et_suivant).pack(side="right")

    def charger_donnees(self):
        pan = self.controller.projet.panneau
        self.var_marque.set(pan.marque)
        self.var_modele.set(pan.modele)
        self.var_pwc.set(str(pan.puissance_wc))
        self.var_voc.set(str(pan.voc_v))
        self.var_vmp.set(str(pan.vmp_v))
        self.var_isc.set(str(pan.isc_a))
        self.var_imp.set(str(pan.imp_a))
        self.var_surf.set(str(pan.surface_m2))
        self.var_prix.set(str(pan.prix_unitaire))
        self.var_serie.set(str(pan.nb_serie))
        self.var_parallele.set(str(pan.nb_parallele))
        self._maj_affichage_reco()

    def _appliquer_module_catalogue(self):
        idx = self.cb_pv.current()
        if idx < 0:
            return
        row = self.catalogue_pv[idx]
        self.var_marque.set(str(row["Marque"]))
        self.var_modele.set(str(row["Modele"]))
        self.var_pwc.set(str(row["Puissance_Wc"]))
        self.var_voc.set(str(row["Voc_V"]))
        self.var_vmp.set(str(row["Vmp_V"]))
        self.var_isc.set(str(row["Isc_A"]))
        self.var_imp.set(str(row["Imp_A"]))
        self.var_surf.set(str(row["Surface_m2"]))
        self.var_prix.set(str(row["Prix_Unitaire"]))
        self._synchroniser_modele()
        self._maj_affichage_reco()

    def _synchroniser_modele(self) -> bool:
        try:
            pan = self.controller.projet.panneau
            pan.marque = self.var_marque.get().strip()
            pan.modele = self.var_modele.get().strip()
            pan.puissance_wc = float(self.var_pwc.get())
            pan.voc_v = float(self.var_voc.get())
            pan.vmp_v = float(self.var_vmp.get())
            pan.isc_a = float(self.var_isc.get())
            pan.imp_a = float(self.var_imp.get())
            pan.surface_m2 = float(self.var_surf.get())
            pan.prix_unitaire = float(self.var_prix.get())
            pan.nb_serie = max(1, int(self.var_serie.get()))
            pan.nb_parallele = max(1, int(self.var_parallele.get()))
            pan.quantite = pan.nb_serie * pan.nb_parallele
            return True
        except ValueError:
            messagebox.showerror("Erreur", "Vérifiez que toutes les valeurs numériques des panneaux sont valides.")
            return False

    def _maj_affichage_reco(self):
        res = dimensionner_champ_pv(self.controller.projet)
        pan = self.controller.projet.panneau
        self.lbl_reco.config(
            text=f"Irradiation POA de référence : {res['irrad_ref_kwh_m2_j']} kWh/m²/j  |  Puissance crête requise : {res['p_crete_requise_kwc']} kWc  |  Nombre recommandé : {res['nb_panneaux_recommande']} panneaux"
        )
        self.lbl_bilan_pv.config(
            text=f"Configuration actuelle : {pan.quantite} modules ({pan.nb_serie}S × {pan.nb_parallele}P)  |  Puissance installée : {pan.puissance_totale_kwc:.2f} kWc  |  Surface : {pan.surface_totale_m2:.1f} m²"
        )

    def _calculer_auto(self):
        if not self._synchroniser_modele():
            return
        res = dimensionner_champ_pv(self.controller.projet)
        nb = res["nb_panneaux_recommande"]
        ond = self.controller.projet.onduleur
        vmp = max(self.controller.projet.panneau.vmp_v, 1.0)
        s_ideal = max(1, int(((ond.plage_mppt_min_v + ond.plage_mppt_max_v) / 2.0) // vmp))
        nb_s = min(nb, s_ideal)
        nb_p = max(1, (nb + nb_s - 1) // nb_s)
        self.var_serie.set(str(nb_s))
        self.var_parallele.set(str(nb_p))
        self._synchroniser_modele()
        self._maj_affichage_reco()

    def _valider_et_suivant(self):
        if self._synchroniser_modele():
            pan = self.controller.projet.panneau
            ond = self.controller.projet.onduleur
            if pan.quantite <= 0:
                messagebox.showwarning("Champ PV", "Veuillez définir au moins 1 module (série et parallèle).")
                return
            self.controller.aller_onglet(4)
