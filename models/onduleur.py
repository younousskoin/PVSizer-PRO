"""Modèle de données pour un onduleur solaire."""
from dataclasses import dataclass, asdict

@dataclass
class Onduleur:
    modele: str = "MultiPlus-II 48/5000"
    marque: str = "Victron Energy"
    type_onduleur: str = "Hybride"
    puissance_nominale_w: float = 4000.0
    tension_dc_max_v: float = 450.0
    plage_mppt_min_v: float = 120.0
    plage_mppt_max_v: float = 400.0
    courant_max_a: float = 35.0
    tension_batterie_v: float = 48.0
    rendement_pct: float = 95.0
    prix_unitaire: float = 1150.0
    quantite: int = 1

    @property
    def puissance_totale_kw(self) -> float:
        return (self.puissance_nominale_w * self.quantite) / 1000.0

    @property
    def cout_total(self) -> float:
        return self.prix_unitaire * self.quantite

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "Onduleur":
        valid = {k: v for k, v in data.items() if k in cls.__dataclass_fields__}
        return cls(**valid)
