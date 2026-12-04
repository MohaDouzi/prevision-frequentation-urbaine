# Prévision de fréquentation urbaine — V1, V2 et V2.1

Projet personnel de data science, sans commande ni validation de JCDecaux. Le site reste le Fremont Bridge à Seattle. Le compteur mesure des vélos détectés par heure, pas des personnes uniques ni une exposition publicitaire.

## Question métier de la V2

À 18:00 heure locale de Seattle, peut-on prévoir heure par heure les passages du lendemain ? La prévision doit utiliser uniquement les informations disponibles à cet instant. La journée cible `D` est donc associée à un unique `forecast_origin` : `D-1 18:00` dans `America/Los_Angeles`.

La V1 historique est conservée dans [results/v1/](results/v1/) et dans l'historique Git. Son gain de 20,02 % appartient exclusivement à son ancien protocole, qui construisait les variables au début de chaque heure cible. La V2 est séparée dans [results/v2/](results/v2/) et n'essaie pas de reproduire ce chiffre.

## Conclusion V2

La règle simple « moyenne du même créneau sur les quatre semaines précédentes » est retenue. Sur les trois fenêtres de validation chronologique, sa MAE moyenne est de 34,356 passages par heure, contre 36,662 pour la Random Forest et 39,501 pour la semaine précédente. Sur la période test `2026-07-01` à `2026-09-30`, déjà examinée dans la V1 et donc présentée comme une ré-évaluation, elle obtient une MAE de 30,947 sur 2 208 créneaux, contre 36,744 pour la Random Forest et 38,703 pour la semaine précédente.

| Période | Méthode | Créneaux communs | Dates | MAE (passages/heure) |
| --- | --- | ---: | ---: | ---: |
| Validation agrégée | Semaine précédente | 6 547 | 273 | 39,479 |
| Validation agrégée | Moyenne des 4 semaines | 6 547 | 273 | 34,338 |
| Validation agrégée | Ridge | 6 547 | 273 | 71,688 |
| Validation agrégée | Random Forest | 6 547 | 273 | 36,709 |
| Validation agrégée | Gradient Boosting | 6 547 | 273 | 41,018 |
| Test ré-examiné | Semaine précédente | 2 208 | 92 | 38,703 |
| Test ré-examiné | Moyenne des 4 semaines | 2 208 | 92 | 30,947 |
| Test ré-examiné | Ridge | 2 208 | 92 | 91,980 |
| Test ré-examiné | Random Forest | 2 208 | 92 | 36,744 |
| Test ré-examiné | Gradient Boosting | 2 208 | 92 | 45,065 |

Dans le bras A/V2, la règle simple est recommandée parce qu'elle est légèrement meilleure sur le test, meilleure en moyenne sur trois validations, facile à expliquer et moins coûteuse à maintenir. La V2.1 C sélectionne toutefois le Gradient Boosting en moyenne de validation ; je réexaminerais le choix métier si une nouvelle période complète confirme ce gain, si un flux météo prévisionnel réellement disponible à 18:00 est ajouté, ou si plusieurs sites et événements changent le régime.

## V2.1 : isoler les deux corrections

La V2.1 conserve la V2 comme bras A, corrige uniquement la coupure d'entraînement dans le bras B, puis ajoute les deux variables hebdomadaires aux modèles dans le bras C. B et C utilisent exactement les mêmes lignes d'entraînement et d'évaluation ; les couvertures propres à chaque méthode sont publiées séparément.

| Bras | Correction | Méthode sélectionnée en moyenne validation | MAE moyenne validation | Gagnants par fenêtre | MAE test ré-examiné |
| --- | --- | --- | ---: | --- | ---: |
| A | V2 publiée | Moyenne 4 semaines | 34,356 | 4 semaines ; Random Forest ; Random Forest | 30,947 pour la moyenne 4 semaines |
| B | Coupure d'entraînement à 18:00 | Moyenne 4 semaines | 34,356 | 4 semaines ; Random Forest ; Random Forest | 30,947 pour la moyenne 4 semaines |
| C | Coupure + variables hebdomadaires dans les modèles | Gradient Boosting | 32,592 | 4 semaines ; Gradient Boosting ; Random Forest | 32,079 pour Gradient Boosting |

La moyenne sur quatre semaines ne gagne donc qu'une des trois fenêtres ; la Random Forest en gagne deux dans A et B. Dans C, le Gradient Boosting gagne la moyenne des fenêtres grâce aux variables hebdomadaires, mais la règle simple gagne le trimestre juillet-septembre 2026 ; ce trimestre a déjà été examiné et ne constitue plus une évaluation indépendante.

La commande reproductible de la comparaison est :

```bash
.venv/bin/python scripts/run_v21_experiment.py
```

Les détails A/B/C sont dans [results/v2_1/abc_scores_by_window.csv](results/v2_1/abc_scores_by_window.csv), [results/v2_1/abc_selection_summary.csv](results/v2_1/abc_selection_summary.csv) et [results/v2_1/window_cutoff_metadata.csv](results/v2_1/window_cutoff_metadata.csv).

## Reproduire depuis un clone neuf

```bash
git clone https://github.com/MohaDouzi/prevision-frequentation-urbaine.git
cd prevision-frequentation-urbaine
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m pytest -q
.venv/bin/python scripts/recalculate_scores.py
```

La dernière commande lit uniquement [results/v2/predictions_final.csv.gz](results/v2/predictions_final.csv.gz) et écrit [results/v2/score_table_recalculated.csv](results/v2/score_table_recalculated.csv). Elle recalcule les MAE depuis les prédictions exportées, sans téléchargement ni réentraînement.

Pour recalculer la comparaison V2.1 B/C depuis les prédictions exportées :

```bash
.venv/bin/python scripts/recalculate_scores.py --version v21
```

Pour refaire la préparation UTC et l'expérience V2 :

```bash
.venv/bin/python scripts/prepare_v2_data.py
.venv/bin/python scripts/run_v2_experiment.py
.venv/bin/python scripts/make_figures.py
.venv/bin/python scripts/run_v21_experiment.py
.venv/bin/python scripts/make_figures.py --version v21
```

Pour vérifier explicitement la référence V1 :

```bash
.venv/bin/python scripts/recalculate_scores.py --version v1
.venv/bin/python scripts/make_figures.py --version v1
```

La commande `scripts/download_data.py` reste disponible pour re-télécharger les snapshots, mais une nouvelle extraction peut être révisée par les producteurs. Le score publié est reproductible sans service externe à partir de la table de prédictions versionnée.

## Instant de décision et données disponibles

La source Seattle est un historique Socrata publié mensuellement. Le backtest ne prétend donc pas reproduire une latence de production : il simule un flux compteur où la valeur de l'intervalle `[17:00,18:00)` devient disponible à 18:00. En production, il faudrait un flux opérationnel du capteur avec une garantie de délai ; il ne faudrait pas attendre la publication mensuelle.

La source Seattle fournit des timestamps flottants sans offset. La V2 les interprète comme heure locale `America/Los_Angeles`, convertit les horaires valides en instants UTC et conserve les anomalies : les `02:00` des passages à l'heure d'été sont `nonexistent_local_time`, et les `01:00` des retours à l'heure d'hiver sont `ambiguous_local_time`. Ces lignes ne sont ni déplacées ni fusionnées.

Les jointures météo V2 sont préparées sur `timestamp_utc`, mais la météo n'est pas utilisée. L'archive Open-Meteo contient un temps valide, pas une heure d'émission de prévision permettant de démontrer que la météo du lendemain était connue à 18:00. La V2 est donc volontairement sans météo future.

En V2.1, le snapshot météo est demandé directement en UTC dans [data/raw/open_meteo_utc_2024-01-01_2026-09-30.json](data/raw/open_meteo_utc_2024-01-01_2026-09-30.json) ; le fichier local antérieur reste conservé comme legacy pour la traçabilité.

Les variables V2 sont explicables : calendrier de la journée cible, valeur du même créneau de la semaine précédente, moyenne du même créneau sur quatre semaines, dernier comptage terminé à 18:00 et moyennes des six et vingt-quatre dernières heures terminées. Toutes les lignes d'une journée partagent le même `forecast_origin`.

L'exemple contrôlable du mardi 14 juillet 2026 à 21:00 est dans [results/v2/feature_trace_tuesday_21h.csv](results/v2/feature_trace_tuesday_21h.csv) et la fraîcheur des familles de variables dans [results/v2/feature_freshness.csv](results/v2/feature_freshness.csv).

## Sources et artefacts

- [sources/manifest.json](sources/manifest.json) : URL, licences, périodes, empreintes, sémantique de disponibilité et hypothèses.
- [sources/SOURCES.md](sources/SOURCES.md) : provenance lisible et contrôle des fuseaux.
- [data/processed/v2_modeling_table.csv.gz](data/processed/v2_modeling_table.csv.gz) : table jointe par instant UTC avec statuts DST.
- [results/v2/score_table.csv](results/v2/score_table.csv) : tableau final des deux baselines et trois modèles.
- [results/v2/coverage_table.csv](results/v2/coverage_table.csv) : couverture propre à chaque méthode.
- [results/v2/validation_window_scores.csv](results/v2/validation_window_scores.csv) : trois fenêtres de validation.
- [results/v2_1/abc_scores_by_window.csv](results/v2_1/abc_scores_by_window.csv) : comparaison A/B/C par fenêtre.
- [results/v2_1/coverage_by_method.csv](results/v2_1/coverage_by_method.csv) : couverture individuelle des baselines et des modèles.
- [results/v2_1/predictions_bc.csv.gz](results/v2_1/predictions_bc.csv.gz) : prédictions B/C contrôlées.
- [figures/v2_1/figure_01_abc_validation.png](figures/v2_1/figure_01_abc_validation.png) : MAE moyenne de validation A/B/C.
- [figures/v2_1/figure_02_abc_test.png](figures/v2_1/figure_02_abc_test.png) : résultats du trimestre réexaminé A/B/C.
- [figures/v2_1/figure_03_training_cutoff.png](figures/v2_1/figure_03_training_cutoff.png) : six observations exclues par la coupure corrigée.
- [results/v2/error_breakdown.csv](results/v2/error_breakdown.csv) : heures, week-end et jours fériés, avec nombres de créneaux et de dates.
- [figures/v2/figure_01_ordinary_day.png](figures/v2/figure_01_ordinary_day.png) : journée ordinaire.
- [figures/v2/figure_02_difficult_day.png](figures/v2/figure_02_difficult_day.png) : journée difficile.
- [figures/v2/figure_03_score_comparison.png](figures/v2/figure_03_score_comparison.png) : comparaison finale.

Le code est sous MIT. Les conditions des données restent celles de la City of Seattle et d'Open-Meteo. Aucun CV, fichier `.env`, identifiant, secret ou environnement virtuel n'est publié.

## Documents d'entretien

- [Interface de présentation](presentation/index.html) : vue autonome à ouvrir devant le tuteur, sans VS Code.
- [Guide complet de présentation](GUIDE_PRESENTATION_RECRUTEUR.md) : données, préparation, entraînement/validation/test, modèles, résultats, limites et MLOps.
- [RAPPORT_PROJET.md](RAPPORT_PROJET.md) : protocole V1/V2, tables, limites et conclusion.
- [FICHE_ENTRETIEN.md](FICHE_ENTRETIEN.md) : réponse orale de deux minutes, démonstration et trois puces de CV.
