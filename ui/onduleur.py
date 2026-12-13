"""Interface de sélection d'onduleur et de vérification électrique (Voc à Tmin, plage MPPT, courant)."""
import tkinter as tk
from tkinter import ttk, messagebox
from config.settings import ONDULEURS_DB
from utils.excel_manager import lire_feuille_excel
from services.dimensionnement import verifier_compatibilite_onduleur


class OnduleurFrame(ttk.Frame):
    def __init__(self, parent, controller):
        super().__init__(parent)
        self.controller = controller
        self.catalogue_ond = lire_feuille_excel(ONDULEURS_DB)
        self._build_ui()

    def _build_ui(self):
        main = ttk.Frame(self, padding=16)
        main.pack(fill="both", expand=True)

        ttk.Label(main, text="Dimensionnement & Vérification de l'Onduleur", font=("Segoe UI", 14, "bold"), foreground="#0F2642").pack(anchor="w", pady=(0, 10))

        grp_cat = ttk.LabelFrame(main, text="Catalogue Onduleurs (data/onduleurs.xlsx)", padding=12)
        grp_cat.pack(fill="x", pady=(0, 12))

        self.var_choix_ond = tk.StringVar()
        noms = [f"{o['Marque']} — {o['Modele']} ({o['Puissance_Nominale_W']} W - {o['Type']})" for o in self.catalogue_ond]
        self.cb_ond = ttk.Combobox(grp_cat, textvariable=self.var_choix_ond, values=noms, width=52, state="readonly")
        self.cb_ond.grid(row=0, column=0, columnspan=3, padx=4, pady=4, sticky="w")
        ttk.Button(grp_cat, text="Appliquer cet Onduleur", command=self._appliquer_catalogue).grid(row=0, column=3, padx=8)

        self.var_marque = tk.StringVar()
        self.var_modele = tk.StringVar()
        self.var_type = tk.StringVar()
        self.var_pnom = tk.StringVar()
        self.var_vdc_max = tk.StringVar()
        self.var_mppt_min = tk.StringVar()
        self.var_mppt_max = tk.StringVar()
        self.var_imax = tk.StringVar()
        self.var_vbat = tk.StringVar()
        self.var_prix = tk.StringVar()
        self.var_qte = tk.StringVar(value="1")

        champs = [
            ("Marque :", self.var_marque, 1, 0),
            ("Modèle :", self.var_modele, 1, 2),
            ("Type :", self.var_type, 1, 4),
            ("Puissance AC (W) :", self.var_pnom, 2, 0),
            ("Tension DC Max (V) :", self.var_vdc_max, 2, 2),
            ("MPPT Min (V) :", self.var_mppt_min, 2, 4),
            ("MPPT Max (V) :", self.var_mppt_max, 3, 0),
            ("Courant Max (A) :", self.var_imax, 3, 2),
            ("Tension Batterie (V) :", self.var_vbat, 3, 4),
            ("Quantité :", self.var_qte, 4, 0),
            ("Prix unitaire :", self.var_prix, 4, 2),
        ]
        for lbl, var, r, c in champs:
            ttk.Label(grp_cat, text=lbl).grid(row=r, column=c, sticky="w", padx=4, pady=3)
            ttk.Entry(grp_cat, textvariable=var, width=16).grid(row=r, column=c + 1, sticky="w", padx=4, pady=3)

        ttk.Button(grp_cat, text="Vérifier Compatibilité Électrique & Météo", command=self._verifier).grid(row=4, column=4, columnspan=2, padx=4, sticky="e")

        grp_diag = ttk.LabelFrame(main, text="Diagnostic Électrique (IEC 62548 / Température Min Site)", padding=12)
        grp_diag.pack(fill="both", expand=True)

        self.txt_diag = tk.Text(grp_diag, height=8, font=("Consolas", 10), state="disabled", bg="#F8FAFC")
        self.txt_diag.pack(fill="both", expand=True)

        footer = ttk.Frame(main)
        footer.pack(fill="x", pady=(10, 0))
        ttk.Button(footer, text="Valider l'Onduleur & Passer au Régulateur ->", command=self._valider_et_suivant).pack(side="right")

    def charger_donnees(self):
        ond = self.controller.projet.onduleur
        self.var_marque.set(ond.marque)
        self.var_modele.set(ond.modele)
        self.var_type.set(ond.type_onduleur)
        self.var_pnom.set(str(ond.puissance_nominale_w))
        self.var_vdc_max.set(str(ond.tension_dc_max_v))
        self.var_mppt_min.set(str(ond.plage_mppt_min_v))
        self.var_mppt_max.set(str(ond.plage_mppt_max_v))
        self.var_imax.set(str(ond.courant_max_a))
        self.var_vbat.set(str(ond.tension_batterie_v))
        self.var_qte.set(str(ond.quantite))
        self.var_prix.set(str(ond.prix_unitaire))
        self._verifier()

    def _appliquer_catalogue(self):
        idx = self.cb_ond.current()
        if idx < 0:
            return
        r = self.catalogue_ond[idx]
        self.var_marque.set(str(r["Marque"]))
        self.var_modele.set(str(r["Modele"]))
        self.var_type.set(str(r["Type"]))
        self.var_pnom.set(str(r["Puissance_Nominale_W"]))
        self.var_vdc_max.set(str(r["Tension_DC_Max_V"]))
        self.var_mppt_min.set(str(r["Plage_MPPT_Min_V"]))
        self.var_mppt_max.set(str(r["Plage_MPPT_Max_V"]))
        self.var_imax.set(str(r["Courant_Max_A"]))
        self.var_vbat.set(str(r["Tension_Batterie_V"]))
        self.var_prix.set(str(r["Prix_Unitaire"]))
        self._verifier()

    def _synchroniser(self) -> bool:
        try:
            ond = self.controller.projet.onduleur
            ond.marque = self.var_marque.get().strip()
            ond.modele = self.var_modele.get().strip()
            ond.type_onduleur = self.var_type.get().strip()
            ond.puissance_nominale_w = float(self.var_pnom.get())
            ond.tension_dc_max_v = float(self.var_vdc_max.get())
            ond.plage_mppt_min_v = float(self.var_mppt_min.get())
            ond.plage_mppt_max_v = float(self.var_mppt_max.get())
            ond.courant_max_a = float(self.var_imax.get())
            ond.tension_batterie_v = float(self.var_vbat.get())
            ond.quantite = max(1, int(self.var_qte.get()))
            ond.prix_unitaire = float(self.var_prix.get())
            return True
        except ValueError:
            messagebox.showerror("Erreur", "Paramètres numériques de l'onduleur invalides.")
            return False

    def _verifier(self):
        if not self._synchroniser():
            return
        diag = verifier_compatibilite_onduleur(self.controller.projet)
        t_min = self.controller.projet.meteo.temp_min_record
        lignes = [
            f"• Tension Voc max d'un module à Tmin ({t_min}°C) : {diag['voc_max_module_v']} V",
            f"• Tension Voc totale d'un string à {t_min}°C : {diag['voc_string_v']} V  (Limite onduleur : {self.controller.projet.onduleur.tension_dc_max_v} V)",
            f"• Plage tension Vmp string (Chaud -> STC) : {diag['vmp_string_chaud_v']} V -> {diag['vmp_string_stc_v']} V  (Fenêtre MPPT : {self.controller.projet.onduleur.plage_mppt_min_v}–{self.controller.projet.onduleur.plage_mppt_max_v} V)",
            f"• Courant Isc total champ PV : {diag['isc_total_a']} A  (Limite onduleur : {self.controller.projet.onduleur.courant_max_a} A)",
            f"• Ratio DC / AC : {diag['ratio_dc_ac']}  |  Suggestion modules/string : {diag['nb_serie_suggere']}",
            "-" * 75,
        ]
        if diag["alertes"]:
            lignes.extend(diag["alertes"])
        else:
            lignes.append("CONFORME : Toutes les vérifications électriques et thermiques sont validées.")

        self.txt_diag.config(state="normal")
        self.txt_diag.delete("1.0", tk.END)
        self.txt_diag.insert(tk.END, "\n".join(lignes))
        self.txt_diag.config(state="disabled")

    def _valider_et_suivant(self):
        if self._synchroniser():
            self.controller.aller_onglet(5)
