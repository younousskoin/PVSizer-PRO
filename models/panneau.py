"""Modèle de données pour un module photovoltaïque."""
from dataclasses import dataclass, asdict

@dataclass
class Panneau:
    modele: str = "Vertex S+ 440W"
    marque: str = "Trina Solar"
    puissance_wc: float = 440.0
    voc_v: float = 52.2
    vmp_v: float = 44.0
    isc_a: float = 10.67
    imp_a: float = 10.0
    rendement_pct: float = 22.0
    surface_m2: float = 1.998
    prix_unitaire: float = 135.0
    quantite: int = 0
    nb_serie: int = 1
    nb_parallele: int = 1

    @property
    def puissance_totale_kwc(self) -> float:
        return (self.puissance_wc * self.quantite) / 1000.0

    @property
    def surface_totale_m2(self) -> float:
        return self.surface_m2 * self.quantite

    @property
    def cout_total(self) -> float:
        return self.prix_unitaire * self.quantite

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "Panneau":
        valid = {k: v for k, v in data.items() if k in cls.__dataclass_fields__}
        return cls(**valid)
