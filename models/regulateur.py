"""Modèle de données pour un régulateur de charge solaire (MPPT / PWM)."""
from dataclasses import dataclass, asdict


@dataclass
class Regulateur:
    modele: str = "SmartSolar-150/60-006"
    marque: str = "Victron Energy"
    type_regulation: str = "MPPT"
    courant_max_a: float = 60.0
    tension_pv_max_v: float = 150.0
    tension_batterie_v: str = "12/24/48V"
    rendement_pct: float = 98.0
    prix_unitaire: float = 340.5
    quantite: int = 0
    actif: bool = False  # True si régulateur externe utilisé (sinon MPPT intégré à l'onduleur)

    @property
    def courant_total_a(self) -> float:
        return self.courant_max_a * self.quantite if self.actif else 0.0

    @property
    def cout_total(self) -> float:
        return (self.prix_unitaire * self.quantite) if self.actif else 0.0

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "Regulateur":
        valid = {k: v for k, v in data.items() if k in cls.__dataclass_fields__}
        return cls(**valid)
