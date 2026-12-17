
"""Écran final de résultats : KPIs, sélecteur multi-courbes, comparaisons et Export PDF."""
import os
import tempfile
import tkinter as tk
from tkinter import messagebox, ttk

import matplotlib

matplotlib.use("TkAgg")
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure

from services.export_pdf import generer_rapport_pdf

MOIS_DEFAUT = ["Jan", "Fév", "Mar", "Avr", "Mai", "Juin", "Juil", "Août", "Sep", "Oct", "Nov", "Déc"]


class ResultatsFrame(ttk.Frame):
    def __init__(self, parent, controller):
        super().__init__(parent)
        self.controller = controller
        self._ax2_twin = None
        self._build_ui()

    def _build_ui(self):
        main = ttk.Frame(self, padding=10)
        main.pack(fill="both", expand=True)

        # Ligne 1 : Titre + Boutons d'action
        top = ttk.Frame(main)
        top.pack(fill="x", pady=(0, 4))
        ttk.Label(
            top,
            text="Tableau de Bord, Multi-Courbes & Comparaisons",
            font=("Segoe UI", 13, "bold"),
            foreground="#0F2642",
        ).pack(side="left")

        ttk.Button(top, text="Exporter Rapport PDF", command=self._exporter_pdf).pack(side="right", padx=(6, 0))
        ttk.Button(
            top,
            text="Sauvegarder Projet (.json)",
            command=self.controller.sauvegarder_projet_courant,
        ).pack(side="right")

        # Ligne 2 : Barre de sélection de courbes (liste déroulante + boutons d'accès rapide)
        curve_bar = ttk.LabelFrame(main, text="Sélection des Courbes & Résultats Utiles", padding=6)
        curve_bar.pack(fill="x", pady=(0, 6))

        ttk.Label(curve_bar, text="Choisir une vue :", font=("Segoe UI", 9, "bold")).pack(side="left", padx=(0, 6))
        self.var_vue = tk.StringVar(value="Production, Conso & Cash-Flow")
        modes = [
            "Production, Conso & Cash-Flow",
            "Irradiation, Température & PR",
            "Scénarios kWc & Inclinaisons",
            "Profil 24h (PV, Conso & Batterie)",
            "Surplus, Déficit & Répartition CAPEX",
            "Coûts Cumulés & Comparatif",
        ]
        self.cb_vue = ttk.Combobox(
            curve_bar, textvariable=self.var_vue, values=modes, state="readonly", width=34
        )
        self.cb_vue.pack(side="left", padx=(0, 8))
        self.cb_vue.bind("<<ComboboxSelected>>", lambda _e: self.afficher_resultats())

        ttk.Button(
            curve_bar, text="1. Prod/Conso", command=lambda: self._select_vue("Production, Conso & Cash-Flow")
        ).pack(side="left", padx=2)
        ttk.Button(
            curve_bar, text="2. Irrad/Temp", command=lambda: self._select_vue("Irradiation, Température & PR")
        ).pack(side="left", padx=2)
        ttk.Button(
            curve_bar, text="3. Scénarios", command=lambda: self._select_vue("Scénarios kWc & Inclinaisons")
        ).pack(side="left", padx=2)
        ttk.Button(
            curve_bar, text="4. Profil 24h", command=lambda: self._select_vue("Profil 24h (PV, Conso & Batterie)")
        ).pack(side="left", padx=2)
        ttk.Button(
            curve_bar, text="5. Surplus/CAPEX", command=lambda: self._select_vue("Surplus, Déficit & Répartition CAPEX")
        ).pack(side="left", padx=2)
        ttk.Button(
            curve_bar, text="6. Coûts", command=lambda: self._select_vue("Coûts Cumulés & Comparatif")
        ).pack(side="left", padx=2)

        # Ligne 3 : KPIs
        kpi_frame = ttk.Frame(main)
        kpi_frame.pack(fill="x", pady=(0, 6))
        self.kpi_labels = {}
        kpis = [
            ("pv", "Champ PV"),
            ("prod", "Production Annuelle"),
            ("couv", "Couverture / Autocons."),
            ("capex", "Investissement (CAPEX)"),
            ("roi", "ROI / VAN / LCOE"),
            ("co2", "CO2 Évité"),
        ]
        for idx, (key, titre) in enumerate(kpis):
            card = ttk.LabelFrame(kpi_frame, text=titre, padding=5)
            card.grid(row=0, column=idx, padx=3, sticky="nsew")
            kpi_frame.columnconfigure(idx, weight=1)
            lbl = ttk.Label(card, text="—", font=("Segoe UI", 9, "bold"), foreground="#1E40AF")
            lbl.pack()
            self.kpi_labels[key] = lbl

        # Ligne 4 : Graphiques Matplotlib
        self.fig = Figure(figsize=(10.8, 3.6), dpi=100)
        self.ax1 = self.fig.add_subplot(121)
        self.ax2 = self.fig.add_subplot(122)
        self.fig.subplots_adjust(wspace=0.34, bottom=0.22, top=0.86, left=0.08, right=0.94)

        self.canvas = FigureCanvasTkAgg(self.fig, master=main)
        self.canvas.get_tk_widget().pack(fill="both", expand=True)

        # Ligne 5 : Tableau comparatif
        comp_box = ttk.LabelFrame(main, text="Tableau Comparatif des Scénarios & Synthèse", padding=5)
        comp_box.pack(fill="x", pady=(5, 0))
        cols = ("scenario", "kwc", "prod", "couv", "surplus", "capex", "roi", "van")
        self.tree_comp = ttk.Treeview(comp_box, columns=cols, show="headings", height=3)
        headers = {
            "scenario": "Scénario",
            "kwc": "Puissance (kWc)",
            "prod": "Prod. (kWh/an)",
            "couv": "Couverture (%)",
            "surplus": "Surplus (kWh/an)",
            "capex": "CAPEX",
            "roi": "ROI (ans)",
            "van": "VAN 25 ans",
        }
        for c in cols:
            self.tree_comp.heading(c, text=headers[c])
            self.tree_comp.column(c, width=115, anchor="center")
        self.tree_comp.column("scenario", width=190, anchor="w")
        self.tree_comp.pack(fill="x")

    def _select_vue(self, nom_vue: str):
        self.var_vue.set(nom_vue)
        self.afficher_resultats()

    def afficher_resultats(self):
        p = self.controller.projet
        resultats = getattr(p, "resultats", None) or {}
        prod = resultats.get("production", {})
        eco = resultats.get("economie", {})
        if not prod or not eco:
            return

        dev = getattr(p, "devise", "€") or "€"
        autocons_pct = float(prod.get("taux_autoconsommation_pct", 0.0) or 0.0)
        lcoe_val = float(eco.get("lcoe", 0.0) or 0.0)

        self.kpi_labels["pv"].config(
            text=f"{float(p.panneau.puissance_totale_kwc or 0.0):.2f} kWc ({int(p.panneau.quantite or 0)} mod.)"
        )
        self.kpi_labels["prod"].config(text=f"{float(prod.get('prod_annuelle_kwh', 0.0)):,.0f} kWh/an")
        self.kpi_labels["couv"].config(
            text=f"{float(prod.get('taux_couverture_pct', 0.0)):.1f}% | Auto {autocons_pct:.1f}%"
        )
        self.kpi_labels["capex"].config(text=f"{float(eco.get('capex_total', 0.0)):,.0f} {dev}")
        self.kpi_labels["roi"].config(
            text=f"{eco.get('roi_annees', '—')}a | VAN {float(eco.get('van_25_ans', 0.0)):,.0f} | LCOE {lcoe_val:.3f}"
        )
        self.kpi_labels["co2"].config(
            text=f"{float(eco.get('co2_evite_tonnes_an', 0.0)):.2f} t/an ({float(eco.get('co2_evite_25_ans', 0.0)):.1f} t/25a)"
        )

        self._remplir_tableau_comparatif(prod, eco, dev)

        self.ax1.clear()
        self.ax2.clear()
        if self._ax2_twin is not None:
            try:
                self._ax2_twin.remove()
            except Exception:
                pass
            self._ax2_twin = None

        vue = self.var_vue.get()
        mois = list(prod.get("mois") or MOIS_DEFAUT)
        x = list(range(len(mois)))
        ville = getattr(p.meteo, "ville", "") or "Site"

        if vue == "Irradiation, Température & PR":
            ghi_j = prod.get("ghi_journalier_kwh_m2", [g / 30.4 for g in prod.get("ghi_mensuelle_kwh_m2", [150.0] * 12)])
            poa_j = prod.get("poa_journalier_kwh_m2", [q / 30.4 for q in prod.get("poa_mensuelle_kwh_m2", [160.0] * 12)])
            self.ax1.plot(x, ghi_j, marker="o", markersize=3.5, color="#0284C7", linewidth=2, label="GHI (kWh/m²/j)")
            self.ax1.plot(x, poa_j, marker="s", markersize=3.5, color="#F59E0B", linewidth=2, label="POA Incliné (kWh/m²/j)")
            self.ax1.set_xticks(x)
            self.ax1.set_xticklabels(mois, fontsize=8)
            self.ax1.set_ylabel("Irradiation (kWh/m²/j)", fontsize=9)
            self.ax1.set_title(f"Irradiation Solaire Journalière — {ville}", fontsize=10, fontweight="bold")
            self.ax1.legend(fontsize=8)
            self.ax1.grid(True, linestyle="--", alpha=0.4)

            t_amb = prod.get("temp_ambiante_c", [27.0] * 12)
            t_cell = prod.get("temp_cellule_c", [38.0] * 12)
            pr_m = prod.get("pr_mensuel_pct", [80.0] * 12)
            self.ax2.plot(x, t_amb, marker="o", markersize=3.5, color="#0EA5E9", linewidth=1.8, label="T° Ambiante (°C)")
            self.ax2.plot(x, t_cell, marker="^", markersize=4, color="#DC2626", linewidth=1.8, label="T° Cellule (°C)")
            self._ax2_twin = self.ax2.twinx()
            ax2_pr = self._ax2_twin
            ax2_pr.plot(x, pr_m, linestyle="--", marker="d", markersize=3.5, color="#16A34A", linewidth=1.8, label="PR (%)")
            self.ax2.set_xticks(x)
            self.ax2.set_xticklabels(mois, fontsize=8)
            self.ax2.set_ylabel("Température (°C)", fontsize=9)
            ax2_pr.set_ylabel("Performance Ratio (%)", fontsize=9, color="#16A34A")
            self.ax2.set_title("Températures & Performance Ratio", fontsize=10, fontweight="bold")
            lines1, labels1 = self.ax2.get_legend_handles_labels()
            lines2, labels2 = ax2_pr.get_legend_handles_labels()
            self.ax2.legend(lines1 + lines2, labels1 + labels2, fontsize=7.5, loc="best")
            self.ax2.grid(True, linestyle="--", alpha=0.4)

        elif vue == "Scénarios kWc & Inclinaisons":
            for sc in prod.get("comparaison_scenarios", []):
                self.ax1.plot(x, sc["prod_mensuelle_kwh"], marker="o", markersize=3, linewidth=1.8, label=sc["scenario"])
            self.ax1.plot(
                x,
                prod.get("conso_mensuelle_kwh", [0.0] * len(mois)),
                linestyle="--",
                marker="s",
                markersize=3,
                color="#DC2626",
                linewidth=1.8,
                label="Consommation (kWh)",
            )
            self.ax1.set_xticks(x)
            self.ax1.set_xticklabels(mois, fontsize=8)
            self.ax1.set_ylabel("Énergie (kWh)", fontsize=9)
            self.ax1.set_title("Comparaison Scénarios PV (Mensuel)", fontsize=10, fontweight="bold")
            self.ax1.legend(fontsize=7.5)
            self.ax1.grid(True, linestyle="--", alpha=0.4)

            for inc in prod.get("comparaison_inclinaisons", []):
                self.ax2.plot(x, inc["prod_mensuelle_kwh"], marker="^", markersize=4, linewidth=1.8, label=inc["label"])
            self.ax2.set_xticks(x)
            self.ax2.set_xticklabels(mois, fontsize=8)
            self.ax2.set_ylabel("Production PV (kWh)", fontsize=9)
            self.ax2.set_title("Impact de l'Inclinaison des Modules", fontsize=10, fontweight="bold")
            self.ax2.legend(fontsize=8)
            self.ax2.grid(True, linestyle="--", alpha=0.4)

        elif vue == "Profil 24h (PV, Conso & Batterie)":
            heures = prod.get("heures_24h", list(range(24)))
            self.ax1.plot(heures, prod.get("courbe_pv_24h", [0.0] * 24), color="#2563EB", linewidth=2, label="Production PV (kW)")
            self.ax1.plot(heures, prod.get("courbe_conso_24h", [0.0] * 24), color="#F59E0B", linewidth=2, label="Consommation (kW)")
            self.ax1.set_xlabel("Heure de la journée (h)", fontsize=9)
            self.ax1.set_ylabel("Puissance (kW)", fontsize=9)
            self.ax1.set_title("Profil Journalier Moyen : PV vs Consommation", fontsize=10, fontweight="bold")
            self.ax1.legend(fontsize=8)
            self.ax1.grid(True, linestyle="--", alpha=0.4)

            soc_24h = prod.get("courbe_batterie_24h", [75.0] * 24)
            self.ax2.plot(heures, soc_24h, marker="o", markersize=3, color="#10B981", linewidth=2, label="État de charge Batterie SoC (%)")
            self.ax2.fill_between(heures, soc_24h, 20, color="#10B981", alpha=0.15)
            self.ax2.axhline(20, color="#EF4444", linestyle="--", linewidth=1, label="Seuil min SoC (20%)")
            self.ax2.set_xlabel("Heure de la journée (h)", fontsize=9)
            self.ax2.set_ylabel("SoC (%)", fontsize=9)
            self.ax2.set_ylim(0, 105)
            self.ax2.set_title("Dynamique Journalière Batterie (SoC)", fontsize=10, fontweight="bold")
            self.ax2.legend(fontsize=8)
            self.ax2.grid(True, linestyle="--", alpha=0.4)

        elif vue == "Surplus, Déficit & Répartition CAPEX":
            surplus_m = prod.get("surplus_mensuel_kwh", [0.0] * len(mois))
            deficit_m = prod.get("deficit_mensuel_kwh", [0.0] * len(mois))
            self.ax1.bar([i - 0.18 for i in x], surplus_m, width=0.36, color="#10B981", label="Surplus PV (kWh)")
            self.ax1.bar([i + 0.18 for i in x], deficit_m, width=0.36, color="#EF4444", label="Déficit / Appoint (kWh)")
            self.ax1.set_xticks(x)
            self.ax1.set_xticklabels(mois, fontsize=8)
            self.ax1.set_ylabel("Énergie (kWh)", fontsize=9)
            self.ax1.set_title("Bilan Mensuel Surplus vs Déficit", fontsize=10, fontweight="bold")
            self.ax1.legend(fontsize=8)
            self.ax1.grid(axis="y", linestyle="--", alpha=0.4)

            postes = ["Panneaux", "Onduleur", "Batteries", "BOS / Inst."]
            montants = [
                float(eco.get("cout_pv", 0.0) or 0.0),
                float(eco.get("cout_onduleur", 0.0) or 0.0),
                float(eco.get("cout_batteries", 0.0) or 0.0),
                float(eco.get("cout_annexes", eco.get("cout_divers", 0.0)) or 0.0),
            ]
            couleurs = ["#2563EB", "#0EA5E9", "#10B981", "#F59E0B"]
            x_capex = list(range(len(postes)))
            bars = self.ax2.bar(x_capex, montants, color=couleurs, width=0.48)
            self.ax2.set_xticks(x_capex)
            self.ax2.set_xticklabels(postes, fontsize=8.5, rotation=0, ha="center")
            self.ax2.set_xlim(-0.6, len(postes) - 0.4)
            max_m = max(montants) if montants else 0.0
            if max_m > 0:
                self.ax2.set_ylim(0, max_m * 1.18)
                for bar, val in zip(bars, montants):
                    self.ax2.text(
                        bar.get_x() + bar.get_width() / 2.0,
                        val + max_m * 0.025,
                        f"{val:,.0f}",
                        ha="center",
                        va="bottom",
                        fontsize=7.5,
                        fontweight="bold",
                        color="#1E293B",
                    )
            self.ax2.set_ylabel(f"Coût ({dev})", fontsize=9)
            self.ax2.set_title("Répartition de l'Investissement (CAPEX)", fontsize=10, fontweight="bold")
            self.ax2.tick_params(axis="x", labelsize=8.5, pad=4)
            self.ax2.grid(axis="y", linestyle="--", alpha=0.4)

        elif vue == "Coûts Cumulés & Comparatif":
            cout_sans = eco.get("cout_sans_pv_cumule", [0.0] * 26)
            cout_avec = eco.get("cout_avec_pv_cumule", [0.0] * 26)
            annees = list(range(len(cout_sans)))
            self.ax1.plot(annees, cout_sans, color="#DC2626", linewidth=2, linestyle="--", label="Coût cumulé Sans PV")
            self.ax1.plot(annees, cout_avec, color="#1D4ED8", linewidth=2, label="Coût cumulé Avec PV (CAPEX+OPEX)")
            self.ax1.set_xlabel("Années", fontsize=9)
            self.ax1.set_ylabel(f"Coût cumulé ({dev})", fontsize=9)
            self.ax1.set_title("Comparatif Facture Énergie : Sans PV vs Avec PV", fontsize=10, fontweight="bold")
            self.ax1.legend(fontsize=8)
            self.ax1.grid(True, linestyle="--", alpha=0.4)

            comp_fin = eco.get("comparaison_financiere", {})
            for cle, lib, col in [
                ("bas", "PV -25%", "#64748B"),
                ("base", "PV Projet", "#10B981"),
                ("haut", "PV +25%", "#2563EB"),
            ]:
                if cle in comp_fin:
                    fc = comp_fin[cle]["flux_cumules"]
                    self.ax2.plot(range(len(fc)), fc, linewidth=1.8, color=col, label=lib)
            self.ax2.axhline(0, color="#475569", linewidth=1, linestyle=":")
            self.ax2.set_xlabel("Années", fontsize=9)
            self.ax2.set_ylabel(f"Cash-flow cumulé ({dev})", fontsize=9)
            self.ax2.set_title("Cash-Flow Cumulé : Comparaison 3 Tailles PV", fontsize=10, fontweight="bold")
            self.ax2.legend(fontsize=8)
            self.ax2.grid(True, linestyle="--", alpha=0.4)

        else:
            self.ax1.bar(
                [i - 0.18 for i in x],
                prod.get("prod_mensuelle_kwh", [0.0] * len(mois)),
                width=0.36,
                label="Production PV (kWh)",
                color="#2563EB",
            )
            self.ax1.bar(
                [i + 0.18 for i in x],
                prod.get("conso_mensuelle_kwh", [0.0] * len(mois)),
                width=0.36,
                label="Consommation (kWh)",
                color="#F59E0B",
            )
            self.ax1.plot(
                x,
                prod.get("autocons_mensuelle_kwh", [0.0] * len(mois)),
                color="#10B981",
                marker="o",
                markersize=3,
                linewidth=1.8,
                label="Autoconsommation (kWh)",
            )
            self.ax1.set_xticks(x)
            self.ax1.set_xticklabels(mois, fontsize=8)
            self.ax1.set_ylabel("Énergie (kWh)", fontsize=9)
            self.ax1.set_title(f"Bilan Énergétique Mensuel — {ville}", fontsize=10, fontweight="bold")
            self.ax1.legend(fontsize=7.5)
            self.ax1.grid(axis="y", linestyle="--", alpha=0.4)

            flux = eco.get("flux_cumules", [0.0])
            annees = list(range(len(flux)))
            self.ax2.axhline(0, color="#64748B", linewidth=1, linestyle="--")
            self.ax2.plot(annees, flux, marker="o", markersize=3, color="#10B981", linewidth=2, label="Cash-flow cumulé")
            self.ax2.plot(
                annees,
                eco.get("cout_sans_pv_cumule", [0.0] * len(annees)),
                linestyle=":",
                color="#DC2626",
                linewidth=1.5,
                label="Coût cumulé sans PV",
            )
            self.ax2.fill_between(annees, flux, 0, where=[f >= 0 for f in flux], color="#10B981", alpha=0.15)
            self.ax2.fill_between(annees, flux, 0, where=[f < 0 for f in flux], color="#EF4444", alpha=0.15)
            self.ax2.set_xlabel("Années d'exploitation", fontsize=9)
            self.ax2.set_ylabel(f"Montant ({dev})", fontsize=9)
            self.ax2.set_title("Rentabilité & Comparaison Réseau (25 ans)", fontsize=10, fontweight="bold")
            self.ax2.legend(fontsize=7.5)
            self.ax2.grid(True, linestyle="--", alpha=0.4)

        self.canvas.draw()

    def _remplir_tableau_comparatif(self, prod: dict, eco: dict, dev: str):
        for item in self.tree_comp.get_children():
            self.tree_comp.delete(item)

        scenarios = prod.get("comparaison_scenarios", [])
        comp_fin = eco.get("comparaison_financiere", {})
        cles_fin = ["bas", "base", "haut"]

        for idx, sc in enumerate(scenarios):
            cle = cles_fin[idx] if idx < len(cles_fin) else "base"
            finfo = comp_fin.get(cle, {})
            self.tree_comp.insert(
                "",
                "end",
                values=(
                    sc.get("scenario", f"Scénario {idx + 1}"),
                    f"{float(sc.get('kwc', 0.0)):.2f}",
                    f"{float(sc.get('prod_kwh_an', 0.0)):,.0f}",
                    f"{float(sc.get('couverture_pct', 0.0)):.1f} %",
                    f"{float(sc.get('surplus_kwh_an', 0.0)):,.0f}",
                    f"{float(finfo.get('capex', eco.get('capex_total', 0.0))):,.0f} {dev}",
                    f"{finfo.get('roi', eco.get('roi_annees', '—'))}",
                    f"{float(finfo.get('van', eco.get('van_25_ans', 0.0))):,.0f} {dev}",
                ),
            )

    def _exporter_pdf(self):
        p = self.controller.projet
        if not getattr(p, "resultats", None):
            messagebox.showwarning("Export PDF", "Veuillez d'abord lancer la simulation.")
            return

        tmp_fd, tmp_chart = tempfile.mkstemp(suffix=".png", prefix="pvsizer_chart_")
        os.close(tmp_fd)
        try:
            self.fig.savefig(tmp_chart, dpi=150)
            pdf_path = generer_rapport_pdf(p, chart_path=tmp_chart)
            messagebox.showinfo("Rapport PDF généré", f"Le rapport complet a été enregistré :\n{pdf_path}")
        except Exception as exc:
            messagebox.showerror("Erreur Export PDF", f"Impossible de générer le rapport PDF :\n{exc}")
        finally:
            if os.path.exists(tmp_chart):
                try:
                    os.remove(tmp_chart)
                except Exception:
                    pass