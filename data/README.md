# Données publiées

Les fichiers de `data/raw/` sont les réponses JSON finales des deux API, conservées pour permettre de contrôler la provenance et les empreintes. `data/processed/modeling_table.csv.gz` est la jointure normalisée utilisée par le pipeline ; elle contient 24 093 créneaux et les champs météo associés.

Le compteur est publié sous `PUBLIC_DOMAIN` par la City of Seattle. Les données météo sont soumises aux conditions d'Open-Meteo indiquées dans [sources/manifest.json](../sources/manifest.json). Les transformations sont détaillées dans [sources/SOURCES.md](../sources/SOURCES.md).

Le fichier [results/predictions_final.csv.gz](../results/predictions_final.csv.gz) est suffisant pour recalculer la performance publiée : aucune donnée brute ni accès réseau n'est nécessaire pour cette étape. Re-télécharger aujourd'hui peut produire une autre version de l'historique ; cela correspond à une nouvelle expérience, pas à une nouvelle lecture du score publié.
