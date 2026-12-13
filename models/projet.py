"""Modèle central d'un projet de dimensionnement photovoltaïque avec données météo."""
from dataclasses import dataclass, field, asdict
from typing import List, Dict, Any
from datetime import datetime
from models.panneau import Panneau
from models.onduleur import Onduleur
from models.batterie import Batterie
from models.regulateur import Regulateur


@dataclass
class DonneesMeteo:
    source: str = "Base locale Excel"
    ville: str = "Conakry"
    pays: str = "Guinée"
    latitude: float = 9.509
    longitude: float = -13.712
    inclinaison_deg: float = 12.0
    azimut_deg: float = 180.0
    albedo: float = 0.20
    ghi_mensuel: List[float] = field(default_factory=lambda: [
        5.65, 6.10, 6.45, 6.30, 5.70, 4.75, 4.10, 4.05, 4.65, 5.15, 5.45, 5.50
    ])
    poa_mensuel: List[float] = field(default_factory=lambda: [
        5.90, 6.25, 6.45, 6.15, 5.45, 4.50, 3.90, 3.90, 4.55, 5.15, 5.60, 5.75
    ])
    temp_mensuelle: List[float] = field(default_factory=lambda: [
        26.5, 27.0, 27.8, 28.2, 27.9, 26.8, 25.8, 25.5, 26.1, 26.7, 27.2, 26.8
    ])
    temp_min_record: float = 21.0
    temp_max_record: float = 34.5
    vitesse_vent_ms: float = 3.2


@dataclass
class ProjetPV:
    nom_projet: str = "Nouveau Projet Solaire"
    client: str = "Client Standard"
    type_installation: str = "Hybride (Autoconsommation + Stockage)"
    date_creation: str = field(default_factory=lambda: datetime.now().strftime("%Y-%m-%d %H:%M"))
    devise: str = "EUR (€)"
    tarif_kwh: float = 0.18
    pr_estime: float = 0.80
    cout_installation_divers: float = 850.0

    meteo: DonneesMeteo = field(default_factory=DonneesMeteo)
    equipements: List[Dict[str, Any]] = field(default_factory=lambda: [
        {"nom": "Éclairage LED", "puissance_w": 15, "quantite": 12, "heures_jour": 6.0, "facteur_demarrage": 1.0},
        {"nom": "Réfrigérateur Classe A++", "puissance_w": 150, "quantite": 1, "heures_jour": 10.0, "facteur_demarrage": 3.0},
        {"nom": "Ordinateurs & Box Internet", "puissance_w": 120, "quantite": 3, "heures_jour": 8.0, "facteur_demarrage": 1.0},
        {"nom": "Climatiseur Inverter", "puissance_w": 1200, "quantite": 1, "heures_jour": 5.0, "facteur_demarrage": 1.5},
        {"nom": "Pompe à eau", "puissance_w": 750, "quantite": 1, "heures_jour": 2.0, "facteur_demarrage": 2.5},
    ])
    panneau: Panneau = field(default_factory=Panneau)
    onduleur: Onduleur = field(default_factory=Onduleur)
    batterie: Batterie = field(default_factory=Batterie)
    regulateur: Regulateur = field(default_factory=Regulateur)
    resultats: Dict[str, Any] = field(default_factory=dict)

    @property
    def consommation_journaliere_kwh(self) -> float:
        total_wh = sum(e["puissance_w"] * e["quantite"] * e["heures_jour"] for e in self.equipements)
        return total_wh / 1000.0

    @property
    def puissance_appelee_max_w(self) -> float:
        return sum(e["puissance_w"] * e["quantite"] for e in self.equipements)

    @property
    def puissance_crete_demar_w(self) -> float:
        return sum(e["puissance_w"] * e["quantite"] * e.get("facteur_demarrage", 1.0) for e in self.equipements)

    def to_dict(self) -> dict:
        return {
            "nom_projet": self.nom_projet,
            "client": self.client,
            "type_installation": self.type_installation,
            "date_creation": self.date_creation,
            "devise": self.devise,
            "tarif_kwh": self.tarif_kwh,
            "pr_estime": self.pr_estime,
            "cout_installation_divers": self.cout_installation_divers,
            "meteo": asdict(self.meteo),
            "equipements": self.equipements,
            "panneau": self.panneau.to_dict(),
            "onduleur": self.onduleur.to_dict(),
            "batterie": self.batterie.to_dict(),
            "regulateur": self.regulateur.to_dict(),
            "resultats": self.resultats,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "ProjetPV":
        proj = cls()
        for k in ["nom_projet", "client", "type_installation", "date_creation", "devise", "tarif_kwh", "pr_estime", "cout_installation_divers"]:
            if k in data:
                setattr(proj, k, data[k])
        if "meteo" in data:
            m_data = {k: v for k, v in data["meteo"].items() if k in DonneesMeteo.__dataclass_fields__}
            proj.meteo = DonneesMeteo(**m_data)
        if "equipements" in data:
            proj.equipements = data["equipements"]
        if "panneau" in data:
            proj.panneau = Panneau.from_dict(data["panneau"])
        if "onduleur" in data:
            proj.onduleur = Onduleur.from_dict(data["onduleur"])
        if "batterie" in data:
            proj.batterie = Batterie.from_dict(data["batterie"])
        if "regulateur" in data:
            proj.regulateur = Regulateur.from_dict(data["regulateur"])
        if "resultats" in data:
            proj.resultats = data["resultats"]
        return proj
