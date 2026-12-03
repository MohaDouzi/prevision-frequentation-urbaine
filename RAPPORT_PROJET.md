# Rapport de projet — Prévision de fréquentation urbaine

## 1. Question et périmètre

La question est volontairement étroite : peut-on prévoir le nombre de vélos détectés sur le Fremont Bridge pendant chaque heure, à partir de ce qui est connu avant l'heure cible, et faire mieux qu'une référence très simple ?

Ce n'est pas une mesure d'audience publicitaire. Le producteur décrit un compteur à boucles inductives installé sur les cheminements piétons/vélos ; la colonne combinée représente le total de vélos détectés pendant l'heure. Un passage détecté ne permet pas de déduire une personne unique, un temps de regard ou une exposition à une affiche.

## 2. Données et provenance

Le jeu final couvre 24 093 créneaux observés entre le 1er janvier 2024 et le 30 septembre 2026. Il réunit :

1. le compteur horaire public de la City of Seattle ;
2. l'archive horaire Open-Meteo pour un point proche du pont ;
3. le calendrier US produit de façon déterministe par la version épinglée du paquet `holidays`.

Les URL, licences, dates, périodes, transformations et empreintes sont dans [sources/manifest.json](sources/manifest.json). Les snapshots bruts sont conservés dans [data/raw/](data/raw/) et la jointure normalisée dans [data/processed/modeling_table.csv.gz](data/processed/modeling_table.csv.gz). Aucun fichier n'a été exclu pour des raisons de volume ou de licence dans cette publication.

La normalisation convertit les dates en horodatages locaux naïfs, les comptes en nombres, trie les créneaux, supprime les doublons de timestamp et joint la météo sur l'heure locale. La requête SQL de matérialisation est dans [sql/build_features.sql](sql/build_features.sql).

## 3. Ce qui est connu au moment de prévoir

La construction de variables est conçue pour prévoir le créneau `t` sans lire sa valeur future :

- heure et jour de la semaine sous forme cyclique ;
- week-end, jour férié et mois ;
- valeur à `t-24h` et valeur à `t-168h` ;
- moyenne glissante des 24 observations précédentes ;
- météo de `t-1h`, jamais la météo réalisée de `t`.

La référence publiée est la valeur à `t-168h`, c'est-à-dire le même jour et la même heure locale de la semaine précédente. Cette règle est exigeante parce qu'elle respecte immédiatement le calendrier hebdomadaire et les habitudes de déplacement ; elle échoue lors d'un jour férié, d'un événement, d'une rupture de série ou d'un changement météo marqué par rapport à la semaine précédente.

Une validation aléatoire mélangerait des créneaux voisins et ferait entrer des régimes futurs dans l'apprentissage. Le protocole est donc chronologique : train jusqu'au 31 décembre 2025, validation du 1er janvier au 30 juin 2026, test final du 1er juillet au 30 septembre 2026 (`2026-07-01` à `2026-09-30`).

## 4. Expériences

Les quatre lignes comparables sont documentées dans [experiments/EXPERIMENTS.csv](experiments/EXPERIMENTS.csv). Les trois modèles ont été entraînés sur le même train, évalués sur les mêmes créneaux et comparés à la même baseline. Le choix final est la plus petite MAE sur la validation, sans regarder le test pour sélectionner les hyperparamètres.

| Split | Modèle | Créneaux | MAE (vélos/heure) | Gain vs baseline |
| --- | --- | ---: | ---: | ---: |
| Validation | Baseline, même créneau semaine précédente | 4 341 | 43,719 | 0,00 % |
| Validation | Ridge | 4 341 | 37,575 | 14,05 % |
| Validation | Random Forest | 4 341 | 26,880 | 38,52 % |
| Validation | Gradient Boosting | 4 341 | 30,447 | 30,36 % |
| Test final | Baseline, même créneau semaine précédente | 2 208 | 38,703 | 0,00 % |
| Test final | Ridge | 2 208 | 39,097 | -1,02 % |
| Test final | Random Forest | 2 208 | 30,954 | 20,02 % |
| Test final | Gradient Boosting | 2 208 | 33,473 | 13,51 % |

La Ridge apprend une relation additive entre variables transformées et cible ; `alpha=10` réduit l'amplitude des coefficients et stabilise les variables corrélées, au prix d'un biais. Le Random Forest moyenne des arbres construits sur des sous-échantillons et réduit la variance ; le Gradient Boosting ajoute progressivement des arbres qui corrigent les résidus précédents. Ici, le Random Forest est retenu sur la validation et reste meilleur sur le test, mais la marge n'est pas une preuve de causalité.

## 5. Résultat final et diagnostic

Le modèle retenu obtient une MAE de 30,954 vélos détectés par heure sur 2 208 créneaux, contre 38,703 pour la baseline, soit un gain relatif de 20,02 %. Le tableau complet contrôlable est [results/score_table.csv](results/score_table.csv) et la figure correspondante est [figures/figure_02_test_mae.png](figures/figure_02_test_mae.png).

Le gain est surtout visible pendant les heures de pointe. Sur le test, à 17h, la MAE passe de 100,674 pour la baseline à 85,149 pour le Random Forest ; à 8h, de 65,728 à 54,238. Aux heures creuses, la différence est faible et peut s'inverser : à 0h, le modèle est à 11,496 contre 10,804 pour la baseline. Le détail par heure est dans [results/score_by_hour_test.csv](results/score_by_hour_test.csv).

Une vraie ligne montre la limite : le 4 juillet 2026 à 19:00, l'observation est 505, la baseline 231 et le Random Forest 190,842225. Sur la journée entière du 4 juillet, la MAE est 68,833 pour la baseline contre 71,046 pour le modèle ; la figure est [figures/figure_03_example_day.png](figures/figure_03_example_day.png) et les lignes sous-jacentes sont dans [results/example_day_predictions.csv](results/example_day_predictions.csv). Il est raisonnable d'y voir un effet de journée atypique, mais cette explication reste une hypothèse : le dépôt ne contient pas de table d'événements ni de causalité identifiée.

## 6. Reproductibilité

Il faut distinguer deux opérations :

- **Recalculer le score de l'expérience publiée** : cloner le dépôt, installer les versions épinglées, lancer `python scripts/recalculate_scores.py`. Cette opération lit le fichier de prédictions versionné ; elle ne dépend pas d'une API et ne réentraîne rien.
- **Refaire l'expérience** : lancer `python scripts/download_data.py`, puis `prepare_data.py`, `run_experiment.py` et `make_figures.py`. Une nouvelle extraction peut différer si Seattle ou Open-Meteo révisent l'historique ; l'effet est documenté dans le manifeste et ne doit pas être confondu avec le score publié.

Les tests vérifient la construction des lags, l'absence d'utilisation du créneau courant dans les variables retardées, la cohérence de la table de prédictions et la capacité à recalculer les chiffres publiés. Depuis un clone neuf, le test complet attendu est `5 passed` avec l'avertissement de compatibilité fourni par `holidays==0.60`.

## 7. Ce que l'étude ne permet pas de décider

Une équipe pourrait utiliser ce résultat pour dimensionner prudemment une capacité de comptage ou prioriser une vérification humaine sur des créneaux de pointe. Elle ne peut pas encore choisir un créneau publicitaire uniquement à partir de ces prévisions : il manque l'audience exposée, la visibilité, le sens de circulation fiable, le profil des personnes, les événements, les travaux, l'inventaire publicitaire et un modèle de coût de l'erreur.
