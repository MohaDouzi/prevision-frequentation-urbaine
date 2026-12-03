# Prévision de fréquentation urbaine

Projet personnel de data science, publié pour être audité par un tiers. Il n'est ni commandé, ni validé, ni affilié à JCDecaux. Aucun logo, document de candidature, coordonnée privée ou secret n'est inclus.

## Résumé en une minute

La cible est le nombre de vélos détectés pendant un créneau horaire par le compteur combiné du Fremont Bridge à Seattle. Ce compteur utilise des boucles inductives sur les cheminements piétons/vélos : il compte des passages détectés, pas des personnes uniques, des regards vers une publicité ou une exposition publicitaire.

La référence est la valeur du même créneau local sept jours plus tôt. Les données couvrent le 1er janvier 2024 au 30 septembre 2026 ; le découpage final est temporel : entraînement jusqu'au 31 décembre 2025, validation du 1er janvier au 30 juin 2026, test du 1er juillet au 30 septembre 2026 (`2026-07-01` à `2026-09-30`).

| Split | Baseline MAE | Random Forest MAE | Gain relatif | Créneaux comparés |
| --- | ---: | ---: | ---: | ---: |
| Validation | 43,719 | 26,880 | 38,52 % | 4 341 |
| Test final | 38,703 | 30,954 | 20,02 % | 2 208 |

Le Random Forest a été choisi uniquement sur la validation. Le test final n'a pas servi à choisir, régler ou réentraîner le modèle. Les chiffres ci-dessus proviennent de [results/score_table.csv](results/score_table.csv) et peuvent être recalculés depuis les prédictions publiées, sans télécharger les données et sans réentraîner les modèles.

## Reproduire le score publié depuis un clone neuf

```bash
git clone https://github.com/MohaDouzi/prevision-frequentation-urbaine.git
cd prevision-frequentation-urbaine
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m pytest -q
.venv/bin/python scripts/recalculate_scores.py
```

La dernière commande lit seulement [results/predictions_final.csv.gz](results/predictions_final.csv.gz) et écrit [results/score_table_recalculated.csv](results/score_table_recalculated.csv). Elle recalcule la MAE, le nombre de créneaux complets et le gain relatif pour la validation et le test. Elle ne télécharge rien et ne réentraîne aucun modèle.

Pour refaire tout le pipeline de données et de modèles sur les snapshots publiés :

```bash
.venv/bin/python scripts/prepare_data.py
.venv/bin/python scripts/run_experiment.py
.venv/bin/python scripts/make_figures.py
```

Pour re-télécharger les sources auprès de leurs producteurs, utiliser explicitement :

```bash
.venv/bin/python scripts/download_data.py
```

Cette dernière action peut produire un snapshot différent si le producteur corrige son historique. C'est la différence entre « recalculer le score de l'expérience publiée », qui est stable grâce au fichier de prédictions versionné, et « refaire l'expérience avec des données téléchargées aujourd'hui », qui dépend de l'état actuel des API.

## Comment le score est calculé

Une ligne de [results/predictions_final.csv.gz](results/predictions_final.csv.gz) contient le site, le créneau local, l'observation, la baseline et les trois prédictions. Les lignes avec une observation, une baseline et les trois prédictions présentes sont comparées sur exactement le même sous-ensemble dans chaque split.

Pour un modèle (m), la métrique est :

```text
MAE(m) = moyenne(|observation - prédiction_m|)
```

L'unité est donc le nombre moyen de vélos détectés par heure d'écart absolu. Le gain est `(MAE_baseline - MAE_modèle) / MAE_baseline`, exprimé en pourcentage. Les prédictions sont ramenées à zéro si un modèle produit une valeur négative, car un comptage ne peut pas être négatif.

## Données et provenance

- [sources/manifest.json](sources/manifest.json) donne les URL, licences, périodes, transformations, dates d'extraction et empreintes SHA-256 des réponses finales.
- [sources/SOURCES.md](sources/SOURCES.md) explique la provenance en langage lisible.
- [data/README.md](data/README.md) décrit les snapshots bruts et la table normalisée.
- Les réponses brutes du compteur et de la météo sont publiées dans [data/raw/](data/raw/), et la table jointe dans [data/processed/](data/processed/).

Le compteur de Seattle est déclaré `PUBLIC_DOMAIN` dans ses métadonnées et attribué à la City of Seattle. Open-Meteo est documenté sous les termes indiqués dans le manifeste, avec attribution à conserver. Le code de ce dépôt est sous MIT ; les conditions des sources restent celles de leurs producteurs.

## Protocole final

Les variables disponibles au début du créneau sont : heure et jour encodés de manière cyclique, week-end, jour férié, saison, lag de 24 heures, lag de 168 heures, moyenne glissante des 24 heures précédentes et météo décalée d'une heure. La météo observée du créneau à prédire n'est volontairement pas utilisée : dans une mise en production, elle ne serait connue qu'après le créneau, sauf à la remplacer par une prévision météo disponible à l'instant de décision.

Les candidats sont une Ridge (`alpha=10` avec standardisation), un Random Forest (`200` arbres, profondeur maximale `20`) et un Gradient Boosting (`250` estimateurs, taux d'apprentissage `0,04`). Tous les paramètres sont dans [src/freq_urb/models.py](src/freq_urb/models.py) et la configuration des dates dans [src/freq_urb/config.py](src/freq_urb/config.py). Les expériences sont résumées dans [experiments/EXPERIMENTS.csv](experiments/EXPERIMENTS.csv).

La requête SQL exécutée pour matérialiser la table horaire propre est [sql/build_features.sql](sql/build_features.sql). La construction des variables temporelles et retardées est en Python dans [src/freq_urb/features.py](src/freq_urb/features.py), avec des tests anti-fuite dans [tests/test_features.py](tests/test_features.py).

## Résultats, figures et entretien

- [RAPPORT_PROJET.md](RAPPORT_PROJET.md) : rapport complet, limites et distinction entre les deux formes de reproductibilité.
- [FICHE_ENTRETIEN.md](FICHE_ENTRETIEN.md) : parcours oral de cinq minutes, réponses aux questions techniques et démonstration de trois minutes.
- [figures/figure_01_weekly_profile.png](figures/figure_01_weekly_profile.png) : phénomène horaire et différence semaine/week-end.
- [figures/figure_02_test_mae.png](figures/figure_02_test_mae.png) : comparaison sur le test final.
- [figures/figure_03_example_day.png](figures/figure_03_example_day.png) : journée réelle où le modèle est moins bon que la baseline en moyenne.
- [results/score_by_hour_test.csv](results/score_by_hour_test.csv) : où le modèle gagne ou perd par heure.

## Limites à dire clairement

Le compteur ne mesure ni les individus uniques ni l'exposition à un support publicitaire. L'étude porte sur un seul site, un seul type de passage et un historique dont le producteur peut réviser les lignes. Les variables de météo sont historiques et retardées, pas des prévisions météo opérationnelles. Les événements, travaux, incidents, campagnes, fermetures et changements de capteur ne sont pas observés ; leurs effets restent des hypothèses et empêchent de transformer directement la prévision en décision de planification média.
