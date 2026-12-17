"""Interface de saisie et d'analyse du bilan de consommation électrique."""
import tkinter as tk
from tkinter import messagebox, ttk

from utils.validators import valider_float, valider_int


class ConsommationFrame(ttk.Frame):
    def __init__(self, parent, controller):
        super().__init__(parent)
        self.controller = controller
        self._build_ui()

    def _build_ui(self):
        main = ttk.Frame(self, padding=16)
        main.pack(fill="both", expand=True)

        ttk.Label(
            main,
            text="Bilan des Puissances & Consommation Journalière",
            font=("Segoe UI", 14, "bold"),
            foreground="#0F2642",
        ).pack(anchor="w", pady=(0, 10))

        form = ttk.LabelFrame(main, text="Ajouter un Récepteur / Équipement", padding=10)
        form.pack(fill="x", pady=(0, 10))

        self.var_nom = tk.StringVar()
        self.var_puiss = tk.StringVar()
        self.var_qte = tk.StringVar(value="1")
        self.var_heures = tk.StringVar()
        self.var_fdem = tk.StringVar(value="1.0")

        ttk.Label(form, text="Désignation :").grid(row=0, column=0, padx=4, sticky="w")
        ent_nom = ttk.Entry(form, textvariable=self.var_nom, width=24)
        ent_nom.grid(row=0, column=1, padx=4)

        ttk.Label(form, text="Puissance (W) :").grid(row=0, column=2, padx=4, sticky="w")
        ent_puiss = ttk.Entry(form, textvariable=self.var_puiss, width=10)
        ent_puiss.grid(row=0, column=3, padx=4)

        ttk.Label(form, text="Quantité :").grid(row=0, column=4, padx=4, sticky="w")
        ent_qte = ttk.Entry(form, textvariable=self.var_qte, width=6)
        ent_qte.grid(row=0, column=5, padx=4)

        ttk.Label(form, text="Durée (h/j) :").grid(row=0, column=6, padx=4, sticky="w")
        ent_heures = ttk.Entry(form, textvariable=self.var_heures, width=8)
        ent_heures.grid(row=0, column=7, padx=4)

        ttk.Label(form, text="Coeff. Démarrage :").grid(row=0, column=8, padx=4, sticky="w")
        ent_fdem = ttk.Entry(form, textvariable=self.var_fdem, width=6)
        ent_fdem.grid(row=0, column=9, padx=4)

        ttk.Button(form, text="➕ Ajouter", command=self._ajouter_equipement).grid(row=0, column=10, padx=8)

        for widget in (ent_nom, ent_puiss, ent_qte, ent_heures, ent_fdem):
            widget.bind("<Return>", lambda _e: self._ajouter_equipement())

        tree_container = ttk.Frame(main)
        tree_container.pack(fill="both", expand=True)

        cols = ("nom", "puissance", "quantite", "heures", "fdem", "p_tot", "e_jour")
        self.tree = ttk.Treeview(tree_container, columns=cols, show="headings", height=11)
        headers = [
            ("nom", "Équipement", 220),
            ("puissance", "Puissance Unitaire (W)", 140),
            ("quantite", "Qté", 60),
            ("heures", "Heures/j", 80),
            ("fdem", "Coeff. Dém.", 90),
            ("p_tot", "Puissance Totale (W)", 140),
            ("e_jour", "Énergie (Wh/j)", 130),
        ]
        for col_id, title, w in headers:
            self.tree.heading(col_id, text=title)
            self.tree.column(col_id, width=w, anchor="center" if col_id != "nom" else "w")

        scrollbar = ttk.Scrollbar(tree_container, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        self.tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        bottom = ttk.Frame(main)
        bottom.pack(fill="x", pady=(10, 0))

        ttk.Button(
            bottom, text="🗑️ Supprimer la ligne sélectionnée", command=self._supprimer_selection
        ).pack(side="left")

        self.lbl_totaux = ttk.Label(bottom, text="", font=("Segoe UI", 11, "bold"), foreground="#1E40AF")
        self.lbl_totaux.pack(side="left", padx=24)

        ttk.Button(
            bottom, text="Configurer le Champ PV ➔", command=lambda: self.controller.aller_onglet(3)
        ).pack(side="right")

    def _mettre_a_jour_bilan_projet(self):
        """Recalcule les totaux si le modèle ne les dérive pas automatiquement en @property."""
        p = self.controller.projet
        if hasattr(p, "recalculer_bilan") and callable(p.recalculer_bilan):
            p.recalculer_bilan()
            return

        equipements = getattr(p, "equipements", None) or []
        energie_wh_j = 0.0
        p_max_w = 0.0
        p_pointe_w = 0.0

        for eq in equipements:
            pw = float(eq.get("puissance_w", 0.0) or 0.0)
            qte = int(eq.get("quantite", 0) or 0)
            hj = float(eq.get("heures_jour", 0.0) or 0.0)
            fd = float(eq.get("facteur_demarrage", 1.0) or 1.0)

            p_tot = pw * qte
            energie_wh_j += p_tot * hj
            p_max_w += p_tot
            # Pointe max : un récepteur démarre avec son facteur de démarrage pendant que les autres tournent
            if p_tot > 0:
                pointe_eq = p_tot * max(1.0, fd)
                p_pointe_w = max(p_pointe_w, (p_max_w - p_tot) + pointe_eq)

        p.consommation_journaliere_kwh = round(energie_wh_j / 1000.0, 4)
        p.puissance_appelee_max_w = round(p_max_w, 2)
        p.puissance_crete_demar_w = round(p_pointe_w, 2)

    def charger_donnees(self):
        for item in self.tree.get_children():
            self.tree.delete(item)
        p = self.controller.projet
        equipements = getattr(p, "equipements", None) or []

        for eq in equipements:
            nom = str(eq.get("nom", "") or "Équipement")
            pw = float(eq.get("puissance_w", 0.0) or 0.0)
            qte = int(eq.get("quantite", 1) or 1)
            hj = float(eq.get("heures_jour", 0.0) or 0.0)
            fd = float(eq.get("facteur_demarrage", 1.0) or 1.0)

            p_tot = pw * qte
            e_jour = p_tot * hj
            self.tree.insert(
                "",
                "end",
                values=(
                    nom,
                    f"{pw:.0f}",
                    qte,
                    f"{hj:.1f}",
                    f"{fd:.1f}",
                    f"{p_tot:.0f}",
                    f"{e_jour:.0f}",
                ),
            )

        conso_kwh = float(getattr(p, "consommation_journaliere_kwh", 0.0) or 0.0)
        p_max = float(getattr(p, "puissance_appelee_max_w", 0.0) or 0.0)
        p_demar = float(getattr(p, "puissance_crete_demar_w", 0.0) or 0.0)

        self.lbl_totaux.config(
            text=(
                f"Consommation : {conso_kwh:.2f} kWh/j  |  "
                f"Puissance max : {p_max:.0f} W  |  "
                f"Pointe démarrage : {p_demar:.0f} W"
            )
        )

    def _ajouter_equipement(self):
        nom = self.var_nom.get().strip()
        if not nom:
            messagebox.showwarning("Saisie", "Veuillez indiquer le nom de l'équipement.")
            return
        ok1, pw, e1 = valider_float(self.var_puiss.get(), "Puissance", 1.0)
        ok2, qte, e2 = valider_int(self.var_qte.get(), "Quantité", 1)
        ok3, hj, e3 = valider_float(self.var_heures.get(), "Heures/jour", 0.1, 24.0)
        ok4, fd, e4 = valider_float(self.var_fdem.get(), "Coeff. démarrage", 1.0, 10.0)
        for ok, err in [(ok1, e1), (ok2, e2), (ok3, e3), (ok4, e4)]:
            if not ok:
                messagebox.showerror("Validation", err)
                return

        self.controller.projet.equipements.append({
            "nom": nom,
            "puissance_w": float(pw),
            "quantite": int(qte),
            "heures_jour": float(hj),
            "facteur_demarrage": float(fd),
        })
        self._mettre_a_jour_bilan_projet()
        self.var_nom.set("")
        self.var_puiss.set("")
        self.var_heures.set("")
        self.charger_donnees()

    def _supprimer_selection(self):
        sel = self.tree.selection()
        if not sel:
            return
        idx = self.tree.index(sel[0])
        if 0 <= idx < len(self.controller.projet.equipements):
            del self.controller.projet.equipements[idx]
            self._mettre_a_jour_bilan_projet()
            self.charger_donnees()