# Manifeste des sources

## Compteur

- Producteur : City of Seattle, Seattle Department of Transportation.
- URL de l'API : <https://data.seattle.gov/resource/65db-xm6k.json>.
- Métadonnées : <https://data.seattle.gov/api/views/65db-xm6k>.
- Licence déclarée par le portail : `PUBLIC_DOMAIN`, attribution « City of Seattle ».
- Période extraite : `2024-01-01` à `2026-09-30`, créneaux horaires locaux.
- Transformation : conservation de `date` et de la colonne combinée, conversion numérique, tri et dédoublonnage par timestamp.

Le producteur décrit des boucles inductives sur les chemins piétons/vélos. La colonne combinée est un total de vélos détectés pendant l'heure ; les colonnes NB/SB donnent des comptages de cheminements mais ne constituent pas une identification certaine du sens.

## Météo

- Producteur/service : Open-Meteo historical weather API.
- URL : <https://archive-api.open-meteo.com/v1/archive>.
- Conditions et attribution : <https://open-meteo.com/en/data-licenses>.
- Licence/termes consignés à l'extraction : `CC BY 4.0 / Open-Meteo terms`.
- Point : latitude `47.627415`, longitude `-122.32291`, proche du Fremont Bridge.
- Période extraite : `2024-01-01` à `2026-09-30`, fuseau `America/Los_Angeles`.
- Variables : température à 2 m, précipitation, vitesse du vent à 10 m.
- Transformation : jointure sur le timestamp local ; seules les valeurs de l'heure précédente sont utilisées dans les variables du modèle.

## Calendrier

- Paquet `holidays==0.60`, <https://pypi.org/project/holidays/>.
- Code source et licence du paquet : <https://github.com/vacanza/python-holidays>.
- Transformation : drapeau de jour férié US généré de manière déterministe pour 2024-2026.

## Empreintes et révision

La date d'extraction finale et les SHA-256 des deux réponses JSON sont dans [manifest.json](manifest.json). Les fichiers sont inclus dans le dépôt. Une extraction ultérieure peut différer si un producteur révise des lignes ; la commande de recalcul du score reste indépendante grâce aux prédictions publiées.
