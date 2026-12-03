# Manifeste des sources V1/V2

## Compteur Seattle

- Producteur : City of Seattle, Seattle Department of Transportation.
- API : <https://data.seattle.gov/resource/65db-xm6k.json>.
- Métadonnées : <https://data.seattle.gov/api/views/65db-xm6k>.
- Licence déclarée : `PUBLIC_DOMAIN`, attribution « City of Seattle ».
- Période extraite : `2024-01-01` à `2026-09-30`.
- Sémantique : la ligne représente le total de vélos détectés pendant l'heure indiquée par le capteur ; les boucles inductives ne fournissent ni identité ni exposition publicitaire.
- Publication : historique Socrata rafraîchi mensuellement. La source publique ne garantit pas une disponibilité temps réel ; la V2 simule un flux opérationnel où une heure terminée devient utilisable à la fin de son intervalle.

### Timestamps et DST

Le champ `date` est un timestamp flottant sans offset. La V2 le traite comme une heure de Seattle (`America/Los_Angeles`) et produit `timestamp_utc` uniquement si la conversion est univoque. Une heure inexistante pendant le passage au printemps reçoit `nonexistent_local_time`. Une heure ambiguë pendant le retour à l'hiver reçoit `ambiguous_local_time`. Les lignes restent présentes dans [data/processed/v2_modeling_table.csv.gz](../data/processed/v2_modeling_table.csv.gz), mais ne sont pas utilisées comme instants UTC ; aucune ligne n'est déplacée ou fusionnée.

Contrôles effectués : `2024-01-15 12:00` devient `20:00 UTC` en hiver ; `2024-07-15 12:00` devient `19:00 UTC` en été ; `2024-03-10 02:00` est inexistante ; `2024-11-03 01:00` est ambiguë. Les tests de ces quatre cas sont dans [tests/test_data.py](../tests/test_data.py).

## Météo Open-Meteo

- Service : Open-Meteo historical weather API.
- API : <https://archive-api.open-meteo.com/v1/archive>.
- Termes et attribution : <https://open-meteo.com/en/data-licenses>.
- Licence/termes consignés à l'extraction : `CC BY 4.0 / Open-Meteo terms`.
- Point : latitude `47.627415`, longitude `-122.32291`, proche du Fremont Bridge.
- Variables extraites : température à 2 m, précipitation, vitesse du vent à 10 m.
- V1 : les variables météo historiques étaient retardées d'une heure dans le protocole initial.
- V2.1 : le snapshot [open_meteo_utc_2024-01-01_2026-09-30.json](../data/raw/open_meteo_utc_2024-01-01_2026-09-30.json) est demandé directement avec `timezone=UTC`, vérifié par `utc_offset_seconds=0` et joint sur `timestamp_utc`. Le snapshot antérieur [open_meteo_2024-01-01_2026-09-30.json](../data/raw/open_meteo_2024-01-01_2026-09-30.json) est conservé comme legacy pour la traçabilité, mais n'est plus utilisé pour l'alignement UTC.
- Aucune météo future n'entre dans les modèles finaux. L'archive ne donne pas une heure d'émission de prévision, donc on ne peut pas prouver que la météo du lendemain était connue à 18:00.

## Calendrier

- Paquet `holidays==0.60`, <https://pypi.org/project/holidays/>.
- Code source et licence : <https://github.com/vacanza/python-holidays>.
- La V2 génère un indicateur de jour férié US à partir de la date cible ; ce calendrier est connu avant la décision.

## Disponibilité des variables V2

Pour une cible mardi 14 juillet 2026 à 21:00, l'origine est lundi 13 juillet 2026 à 18:00 PDT (`2026-07-14T01:00:00Z`). Le dernier comptage utilisé commence lundi à 17:00 et son intervalle se termine à l'origine. Les baselines utilisent les mêmes créneaux des 7, 14, 21 et 28 jours locaux précédents. Les dates, valeurs et empreintes de cette ligne sont dans [results/v2/feature_trace_tuesday_21h.csv](../results/v2/feature_trace_tuesday_21h.csv).

La météo future est explicitement exclue. Pour l'intégrer dans une version ultérieure, il faudrait une archive de prévisions contenant au moins `forecast_origin_utc`, `valid_time_utc`, la valeur prévue et l'heure de publication ; seules les prévisions dont l'origine est antérieure ou égale à 18:00 pourraient être utilisées.

## Empreintes et révision

La date d'extraction finale et les SHA-256 des deux réponses JSON sont dans [manifest.json](manifest.json). Les fichiers sont inclus dans le dépôt. Une extraction ultérieure peut différer si un producteur révise son historique ; les scores V1 et V2 publiés restent reproductibles à partir de leurs fichiers de prédictions versionnés.
