# Données publiées

Les fichiers de `data/raw/` sont les réponses JSON finales des deux API, conservées pour contrôler la provenance et les empreintes. `open_meteo_utc_2024-01-01_2026-09-30.json` est le snapshot météo demandé directement en UTC pour V2.1 ; `open_meteo_2024-01-01_2026-09-30.json` est conservé comme snapshot legacy V1/V2. `modeling_table.csv.gz` est la table historique de la V1. `v2_modeling_table.csv.gz` conserve les timestamps flottants, les statuts DST, les instants UTC valides, la fin des intervalles de comptage et la jointure météo sur UTC.

La V2 exclut les heures locales inexistantes ou ambiguës au moment de convertir en UTC ; elles restent visibles avec leur statut et ne sont pas remplacées par une heure inventée. La source Seattle est publiée sous `PUBLIC_DOMAIN` par la City of Seattle. Les données météo sont soumises aux conditions d'Open-Meteo indiquées dans [sources/manifest.json](../sources/manifest.json).

Le fichier [results/v2/predictions_final.csv.gz](../results/v2/predictions_final.csv.gz) suffit pour recalculer la performance V2 : aucune donnée brute ni accès réseau n'est nécessaire pour cette étape. Re-télécharger aujourd'hui peut produire une autre version de l'historique ; cela correspond à une nouvelle extraction, pas à une nouvelle lecture du score publié.
