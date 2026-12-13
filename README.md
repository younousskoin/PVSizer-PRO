# PVSizer PRO V9 — Suite d'Ingénierie Photovoltaïque & Météorologie

## Nouveautés de la Version 9 (V9)
- **Mise à niveau V9.0.0** : identification unifiée de la suite V9 dans les paramètres (`config/settings.py`) et rapports techniques.
- **Calculs de protections électriques DC/AC (`services/ingenierie_pro.py`)** : détermination automatique des calibres de fusibles gPV côté DC, tension de parafoudre SPD DC, calibre de disjoncteur côté AC et tension Voc de chaîne en complément des sections de câbles et chutes de tension.
- **Suite de tests automatisés (`tests/test_pvsizer_v9.py`)** : vérification du dimensionnement PV, de la compatibilité onduleur/régulateur/batterie, de la simulation de production, des protections électriques et de l'analyse financière.

## Base de données intégrée (`data/`)
- **`irradiations.xlsx`** : 48 villes (dont 10 villes de Guinée + Afrique et Europe) avec GHI mensuel, inclinaison/azimut optimaux et températures min/moy/max.
- **`panneaux.xlsx`** : modules monocristallins TOPCon / PERC / IBC.
- **`onduleurs.xlsx`** : onduleurs hybrides et réseau.
- **`regulateurs.xlsx`** : régulateurs de charge MPPT / PWM.
- **`batteries.xlsx`** : références LiFePO4, Plomb-Gel, Plomb-AGM et OPzV.

## Lancement dans VS Code
1. Extraire l'archive `PVSizer_PRO_Complet_v9.zip`.
2. Ouvrir le dossier `PVSizer` dans **Visual Studio Code**.
3. Installer les dépendances :
   ```bash
   pip install -r requirements.txt
   ```
4. Exécuter `python main.py` (ou appuyer sur **F5**).
5. Lancer les tests unitaires :
   ```bash
   python -m unittest discover -s tests
   ```
