"""Modèle de données pour un parc de batteries."""
from dataclasses import dataclass, asdict

@dataclass
class Batterie:
    modele: str = "US5000 4.8kWh"
    marque: str = "Pylontech"
    technologie: str = "LiFePO4"
    tension_nominale_v: float = 48.0
    capacite_ah: float = 100.0
    energie_wh: float = 4800.0
    dod_max_pct: float = 95.0
    cycles_vie: int = 6000
    prix_unitaire: float = 1250.0
    quantite: int = 0
    nb_serie: int = 1
    nb_parallele: int = 1
    jours_autonomie: float = 1.5

    @property
    def capacite_totale_kwh(self) -> float:
        return (self.energie_wh * self.quantite) / 1000.0

    @property
    def capacite_utile_kwh(self) -> float:
        return self.capacite_totale_kwh * (self.dod_max_pct / 100.0)

    @property
    def cout_total(self) -> float:
        return self.prix_unitaire * self.quantite

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "Batterie":
        valid = {k: v for k, v in data.items() if k in cls.__dataclass_fields__}
        return cls(**valid)
