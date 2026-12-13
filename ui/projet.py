"""Interface de configuration du projet et du module météorologique."""
import tkinter as tk
from tkinter import ttk, messagebox
from services.meteo import (
    charger_villes_locales, geocoder_ville, recuperer_meteo_open_meteo, calculer_poa_mensuel
)
from config.settings import MOIS_NOMS
from utils.validators import valider_float

class ProjetFrame(ttk.Frame):
    def __init__(self, parent, controller):
        super().__init__(parent)
        self.controller = controller
        self.villes_locales = charger_villes_locales()
        self._build_ui()

    def _build_ui(self):
        main = ttk.Frame(self, padding=16)
        main.pack(fill="both", expand=True)

        grp_info = ttk.LabelFrame(main, text="Informations Générales & Paramètres Économiques", padding=12)
        grp_info.pack(fill="x", pady=(0, 12))

        self.var_nom = tk.StringVar()
        self.var_client = tk.StringVar()
        self.var_type = tk.StringVar()
        self.var_devise = tk.StringVar()
        self.var_tarif = tk.StringVar()
        self.var_pr = tk.StringVar()
        self.var_divers = tk.StringVar()

        ttk.Label(grp_info, text="Nom du projet :").grid(row=0, column=0, sticky="w", padx=4, pady=4)
        ttk.Entry(grp_info, textvariable=self.var_nom, width=28).grid(row=0, column=1, sticky="w", padx=4, pady=4)

        ttk.Label(grp_info, text="Client / Maître d'ouvrage :").grid(row=0, column=2, sticky="w", padx=4, pady=4)
        ttk.Entry(grp_info, textvariable=self.var_client, width=28).grid(row=0, column=3, sticky="w", padx=4, pady=4)

        ttk.Label(grp_info, text="Architecture système :").grid(row=1, column=0, sticky="w", padx=4, pady=4)
        cb_type = ttk.Combobox(grp_info, textvariable=self.var_type, width=30, state="readonly", values=[
            "Hybride (Autoconsommation + Stockage)",
            "Site Autonome (Off-Grid)",
            "Autoconsommation Réseau (Sans Batterie)"
        ])
        cb_type.grid(row=1, column=1, sticky="w", padx=4, pady=4)

        ttk.Label(grp_info, text="Performance Ratio (PR) :").grid(row=1, column=2, sticky="w", padx=4, pady=4)
        ttk.Entry(grp_info, textvariable=self.var_pr, width=12).grid(row=1, column=3, sticky="w", padx=4, pady=4)

        ttk.Label(grp_info, text="Devise :").grid(row=2, column=0, sticky="w", padx=4, pady=4)
        ttk.Combobox(grp_info, textvariable=self.var_devise, width=16, state="readonly", values=["EUR (€)", "USD ($)", "GNF (FG)", "XOF (FCFA)", "MAD (DH)"]).grid(row=2, column=1, sticky="w", padx=4, pady=4)

        ttk.Label(grp_info, text="Tarif kWh réseau :").grid(row=2, column=2, sticky="w", padx=4, pady=4)
        ttk.Entry(grp_info, textvariable=self.var_tarif, width=12).grid(row=2, column=3, sticky="w", padx=4, pady=4)

        ttk.Label(grp_info, text="Coûts BOS / Installation :").grid(row=2, column=4, sticky="w", padx=4, pady=4)
        ttk.Entry(grp_info, textvariable=self.var_divers, width=12).grid(row=2, column=5, sticky="w", padx=4, pady=4)

        grp_meteo = ttk.LabelFrame(main, text="Module Météorologique & Irradiation Solaire (GHI / POA)", padding=12)
        grp_meteo.pack(fill="both", expand=True)

        bar_src = ttk.Frame(grp_meteo)
        bar_src.pack(fill="x", pady=(0, 8))

        ttk.Label(bar_src, text="Base locale Excel :").pack(side="left", padx=(0, 4))
        self.var_ville_locale = tk.StringVar()
        noms_villes = [f"{v['Ville']} ({v['Pays']})" for v in self.villes_locales]
        self.cb_villes = ttk.Combobox(bar_src, textvariable=self.var_ville_locale, values=noms_villes, width=24, state="readonly")
        self.cb_villes.pack(side="left", padx=(0, 6))
        ttk.Button(bar_src, text="Charger Base Locale", command=self._appliquer_ville_locale).pack(side="left", padx=(0, 16))

        ttk.Label(bar_src, text="Recherche Monde (API Open-Meteo) :").pack(side="left", padx=(0, 4))
        self.var_recherche_ville = tk.StringVar()
        ttk.Entry(bar_src, textvariable=self.var_recherche_ville, width=20).pack(side="left", padx=(0, 4))
        ttk.Button(bar_src, text="🌐 Télécharger Météo Réelle", command=self._telecharger_meteo_api).pack(side="left")

        grid_geo = ttk.Frame(grp_meteo)
        grid_geo.pack(fill="x", pady=6)

        self.var_ville = tk.StringVar()
        self.var_pays = tk.StringVar()
        self.var_lat = tk.StringVar()
        self.var_lon = tk.StringVar()
        self.var_inclinaison = tk.StringVar()
        self.var_azimut = tk.StringVar()
        self.var_albedo = tk.StringVar()
        self.var_tmin = tk.StringVar()
        self.var_source_meteo = tk.StringVar()

        self.var_vent = tk.StringVar()
        fields = [
            ("Ville :", self.var_ville, 0, 0),
            ("Pays :", self.var_pays, 0, 2),
            ("Latitude (°) :", self.var_lat, 0, 4),
            ("Longitude (°) :", self.var_lon, 0, 6),
            ("Inclinaison (°) :", self.var_inclinaison, 1, 0),
            ("Azimut (° 180=Sud) :", self.var_azimut, 1, 2),
            ("Albédo sol :", self.var_albedo, 1, 4),
            ("T° Min Record (°C) :", self.var_tmin, 1, 6),
            ("Vent moyen (m/s) :", self.var_vent, 2, 4),
        ]
        for label, var, r, c in fields:
            ttk.Label(grid_geo, text=label).grid(row=r, column=c, sticky="w", padx=4, pady=3)
            ttk.Entry(grid_geo, textvariable=var, width=13).grid(row=r, column=c+1, sticky="w", padx=4, pady=3)

        ttk.Label(grid_geo, text="Source active :", font=("Segoe UI", 9, "bold")).grid(row=2, column=0, sticky="w", padx=4, pady=3)
        ttk.Label(grid_geo, textvariable=self.var_source_meteo, foreground="#0369A1").grid(row=2, column=1, columnspan=3, sticky="w", padx=4)
        ttk.Button(grid_geo, text="Recalculer Transposition POA", command=self._recalculer_poa).grid(row=2, column=6, columnspan=2, sticky="e", padx=4)

        tbl_frame = ttk.Frame(grp_meteo)
        tbl_frame.pack(fill="x", pady=(8, 6))

        ttk.Label(tbl_frame, text="Mois", font=("Segoe UI", 9, "bold"), width=18).grid(row=0, column=0, sticky="w")
        ttk.Label(tbl_frame, text="GHI (kWh/m²/j)", font=("Segoe UI", 9, "bold"), width=18).grid(row=1, column=0, sticky="w")
        ttk.Label(tbl_frame, text="POA Incliné (kWh/m²/j)", font=("Segoe UI", 9, "bold"), width=18, foreground="#1E40AF").grid(row=2, column=0, sticky="w")
        ttk.Label(tbl_frame, text="T° Ambiante (°C)", font=("Segoe UI", 9, "bold"), width=18).grid(row=3, column=0, sticky="w")

        self.vars_ghi, self.vars_poa, self.vars_temp = [], [], []
        for idx, m_nom in enumerate(MOIS_NOMS):
            ttk.Label(tbl_frame, text=m_nom, font=("Segoe UI", 9, "bold")).grid(row=0, column=idx+1, padx=2)
            vg, vp, vt = tk.StringVar(), tk.StringVar(), tk.StringVar()
            self.vars_ghi.append(vg)
            self.vars_poa.append(vp)
            self.vars_temp.append(vt)

            ttk.Entry(tbl_frame, textvariable=vg, width=6, justify="center").grid(row=1, column=idx+1, padx=2, pady=2)
            ttk.Entry(tbl_frame, textvariable=vp, width=6, justify="center", state="readonly").grid(row=2, column=idx+1, padx=2, pady=2)
            ttk.Entry(tbl_frame, textvariable=vt, width=6, justify="center").grid(row=3, column=idx+1, padx=2, pady=2)

        footer = ttk.Frame(main)
        footer.pack(fill="x", pady=(10, 0))
        ttk.Button(footer, text="💾 Enregistrer & Passer à la Consommation ➔", command=self._valider_et_suivant).pack(side="right")

    def charger_donnees(self):
        p = self.controller.projet
        self.var_nom.set(p.nom_projet)
        self.var_client.set(p.client)
        self.var_type.set(p.type_installation)
        self.var_devise.set(p.devise)
        self.var_tarif.set(str(p.tarif_kwh))
        self.var_pr.set(str(p.pr_estime))
        self.var_divers.set(str(p.cout_installation_divers))

        m = p.meteo
        self.var_ville.set(m.ville)
        self.var_pays.set(m.pays)
        self.var_lat.set(str(m.latitude))
        self.var_lon.set(str(m.longitude))
        self.var_inclinaison.set(str(m.inclinaison_deg))
        self.var_azimut.set(str(m.azimut_deg))
        self.var_albedo.set(str(m.albedo))
        self.var_tmin.set(str(m.temp_min_record))
        self.var_vent.set(str(getattr(m, "vitesse_vent_ms", 3.2)))
        self.var_source_meteo.set(m.source)

        for i in range(12):
            self.vars_ghi[i].set(f"{m.ghi_mensuel[i]:.2f}")
            self.vars_poa[i].set(f"{m.poa_mensuel[i]:.2f}")
            self.vars_temp[i].set(f"{m.temp_mensuelle[i]:.1f}")

    def _appliquer_ville_locale(self):
        idx = self.cb_villes.current()
        if idx < 0:
            return
        v = self.villes_locales[idx]
        self.var_ville.set(str(v["Ville"]))
        self.var_pays.set(str(v["Pays"]))
        self.var_lat.set(str(v["Latitude"]))
        self.var_lon.set(str(v["Longitude"]))
        self.var_inclinaison.set(str(v["Inclinaison_Opt_deg"]))
        self.var_azimut.set(str(v["Azimut_Opt_deg"]))
        self.var_tmin.set(str(v["Temp_Min_C"]))
        self.var_vent.set("3.2")
        self.var_source_meteo.set("Base locale Excel (irradiations.xlsx)")

        ghi_vals = [float(v[m]) for m in MOIS_NOMS]
        t_moy = float(v["Temp_Moy_C"])
        for i in range(12):
            self.vars_ghi[i].set(f"{ghi_vals[i]:.2f}")
            self.vars_temp[i].set(f"{t_moy:.1f}")
        self._recalculer_poa()

    def _telecharger_meteo_api(self):
        ville = self.var_recherche_ville.get().strip() or self.var_ville.get().strip()
        if not ville:
            messagebox.showwarning("Météo", "Veuillez saisir le nom d'une ville à rechercher.")
            return
        ok_geo, geo, msg_geo = geocoder_ville(ville)
        if not ok_geo:
            messagebox.showerror("Géocodage", msg_geo)
            return

        ok_met, met, msg_met = recuperer_meteo_open_meteo(geo["latitude"], geo["longitude"])
        if not ok_met:
            messagebox.showerror("API Météo", msg_met)
            return

        self.var_ville.set(geo["ville"])
        self.var_pays.set(geo["pays"])
        self.var_lat.set(f"{geo['latitude']:.3f}")
        self.var_lon.set(f"{geo['longitude']:.3f}")
        inc_opt = round(min(45.0, max(10.0, abs(geo["latitude"]) * 0.85)), 1)
        az_opt = 180.0 if geo["latitude"] >= 0 else 0.0
        self.var_inclinaison.set(str(inc_opt))
        self.var_azimut.set(str(az_opt))
        self.var_tmin.set(str(met["temp_min_record"]))
        self.var_vent.set(str(met.get("vitesse_vent_ms", 3.2)))
        self.var_source_meteo.set(met["source"])

        for i in range(12):
            self.vars_ghi[i].set(f"{met['ghi_mensuel'][i]:.2f}")
            self.vars_temp[i].set(f"{met['temp_mensuelle'][i]:.1f}")

        self._recalculer_poa()
        messagebox.showinfo("Météo importée", f"Données solaires et thermiques importées pour {geo['ville']} ({geo['pays']}).")

    def _recalculer_poa(self):
        try:
            lat = float(self.var_lat.get().replace(",", "."))
            inc = float(self.var_inclinaison.get().replace(",", "."))
            az = float(self.var_azimut.get().replace(",", "."))
            alb = float(self.var_albedo.get().replace(",", "."))
            ghi = [float(v.get().replace(",", ".")) for v in self.vars_ghi]
            poa = calculer_poa_mensuel(ghi, lat, inc, az, alb)
            for i in range(12):
                self.vars_poa[i].set(f"{poa[i]:.2f}")
        except ValueError:
            messagebox.showerror("Erreur de saisie", "Vérifiez que Latitude, Inclinaison, Azimut et GHI sont numériques.")

    def _valider_et_suivant(self):
        ok_pr, pr, err = valider_float(self.var_pr.get(), "Performance Ratio", 0.4, 0.98)
        if not ok_pr:
            messagebox.showerror("Validation", err)
            return
        ok_tarif, tarif, err = valider_float(self.var_tarif.get(), "Tarif kWh", 0.0, 10000.0)
        if not ok_tarif:
            messagebox.showerror("Validation", err)
            return
        ok_div, divers, err = valider_float(self.var_divers.get(), "Coûts divers", 0.0)
        if not ok_div:
            messagebox.showerror("Validation", err)
            return

        try:
            lat = float(self.var_lat.get().replace(",", "."))
            lon = float(self.var_lon.get().replace(",", "."))
            inc = float(self.var_inclinaison.get().replace(",", "."))
            az = float(self.var_azimut.get().replace(",", "."))
            alb = float(self.var_albedo.get().replace(",", "."))
            tmin = float(self.var_tmin.get().replace(",", "."))
            vent = float(self.var_vent.get().replace(",", "."))
            ghi = [float(v.get().replace(",", ".")) for v in self.vars_ghi]
            temp = [float(v.get().replace(",", ".")) for v in self.vars_temp]
            poa = calculer_poa_mensuel(ghi, lat, inc, az, alb)
        except ValueError:
            messagebox.showerror("Validation", "Les paramètres météorologiques contiennent une valeur invalide.")
            return

        p = self.controller.projet
        p.nom_projet = self.var_nom.get().strip() or "Projet Solaire"
        p.client = self.var_client.get().strip() or "Client"
        p.type_installation = self.var_type.get()
        p.devise = self.var_devise.get()
        p.tarif_kwh = tarif
        p.pr_estime = pr
        p.cout_installation_divers = divers

        p.meteo.source = self.var_source_meteo.get()
        p.meteo.ville = self.var_ville.get().strip()
        p.meteo.pays = self.var_pays.get().strip()
        p.meteo.latitude = lat
        p.meteo.longitude = lon
        p.meteo.inclinaison_deg = inc
        p.meteo.azimut_deg = az
        p.meteo.albedo = alb
        p.meteo.temp_min_record = tmin
        p.meteo.vitesse_vent_ms = max(0.0, vent)
        p.meteo.ghi_mensuel = ghi
        p.meteo.poa_mensuel = poa
        p.meteo.temp_mensuelle = temp

        self.controller.aller_onglet(2)
