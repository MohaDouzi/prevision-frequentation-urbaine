# Rapport de projet — V2 disponible à 18:00

## 1. Décision préparée

À 18:00 heure locale de Seattle, l'équipe prépare la journée `D+1`. Elle veut une prévision, heure par heure, du nombre de passages que le compteur combiné du Fremont Bridge enregistrera le lendemain. La sortie est un indicateur de passages de vélos détectés sur un lieu précis ; elle ne mesure ni personnes uniques, ni visibilité, ni exposition à une publicité.

La ligne d'évaluation est une heure de la journée cible. Toutes les lignes de cette journée partagent le même `forecast_origin`, fixé à `D-1 18:00` dans `America/Los_Angeles`. La question V2 est donc différente de la V1 : les variables ne sont plus calculées au début de chaque heure cible.

## 2. V1 conservée comme référence

Le commit V1 de référence est `6931d5453a3d058c71561d9b2e87eb01d51ff325`. Les artefacts sont archivés dans [results/v1/](results/v1/) et le gain V1 de 20,02 % reste associé uniquement à son protocole initial : la forêt était comparée à la valeur de la semaine précédente avec des variables construites au début de chaque heure.

La V2 ne réutilise pas ce gain comme résultat métier. Elle reconstruit les informations autour de la décision de 18:00, ajoute la moyenne des quatre semaines précédentes, puis sélectionne une méthode sur trois fenêtres de validation chronologique.

## 3. Sources, instants et disponibilité

Le compteur Seattle est une source Socrata historique publiée mensuellement. Son champ `Date` est un timestamp flottant sans offset. La V2 l'interprète explicitement comme une heure de Seattle, convertit les lignes valides en instants UTC et garde un statut pour les lignes qui ne peuvent pas être converties sans hypothèse.

Sur les snapshots publiés :

- le 15 janvier 2024 à 12:00 local devient 20:00 UTC ;
- le 15 juillet 2024 à 12:00 local devient 19:00 UTC ;
- le 10 mars 2024 à 02:00 est `nonexistent_local_time` ;
- le 3 novembre 2024 à 01:00 est `ambiguous_local_time`.

Les trois `02:00` manquantes correspondent bien aux passages à l'heure d'été dans les données brutes. Les deux horaires `01:00` ambigus des retours à l'heure d'hiver ne sont pas forcés vers l'un des deux offsets possibles. Ils sont conservés dans la table normalisée mais exclus des instants UTC utilisables ; aucune heure n'est inventée et deux heures distinctes ne sont pas fusionnées.

Le compteur représente un intervalle horaire commencé à l'horodatage de la ligne. Pour la V2, la valeur `17:00` est considérée disponible à 18:00, car l'intervalle `[17:00,18:00)` est terminé. C'est une hypothèse de flux opérationnel nécessaire au backtest : la source publique est mensuelle et ne prouve pas une disponibilité temps réel. En production, il faudrait le flux du capteur ou une API opérationnelle avec un délai documenté.

La météo historique Open-Meteo a été jointe sur `timestamp_utc` pour le contrôle des sources, mais son archive fournit un temps valide et pas une heure d'émission de prévision. Il est donc impossible de démontrer que la météo du lendemain était connue avant 18:00. La V2 n'utilise aucune météo future ; l'absence de météo est préférable à une fuite d'information.

Les URL, licences, empreintes et hypothèses temporelles sont dans [sources/manifest.json](sources/manifest.json) et [sources/SOURCES.md](sources/SOURCES.md).

## 4. Variables disponibles à 18:00

Les variables sont volontairement limitées à des informations défendables devant un recruteur :

- calendrier de la cible : heure, jour de semaine, week-end, jour férié et mois ;
- valeur du même créneau local sept jours plus tôt ;
- moyenne du même créneau local des quatre semaines précédentes, uniquement si les quatre observations existent ;
- dernier comptage terminé à 18:00 ;
- moyennes des six et vingt-quatre dernières heures terminées à 18:00.

Pour chaque ligne, le fichier de prédictions conserve les timestamps du créneau cible, du `forecast_origin`, de la dernière observation utilisée et des quatre sources de la baseline. [results/v2/feature_freshness.csv](results/v2/feature_freshness.csv) donne la règle de fraîcheur par famille.

### Exemple traçable : mardi 14 juillet 2026 à 21:00

La prévision est émise lundi 13 juillet à 18:00 PDT, soit mardi 14 juillet à 01:00 UTC. Le dernier intervalle de comptage utilisable commence lundi à 17:00 et se termine à 18:00 ; son observation vaut 738 passages. Les agrégats récents sont 360,667 sur les six dernières heures et 199,792 sur les vingt-quatre dernières heures, avec respectivement 6 et 24 intervalles observés.

Pour le même créneau cible, la semaine précédente fournit 158 passages et les quatre mêmes créneaux antérieurs sont les 7, 30, 23 et 16 juin à 21:00, dont la moyenne vaut 152,5. L'observation finale du mardi 14 juillet à 21:00 est 154 passages. Toutes ces valeurs, ainsi que leurs dates sources et les prédictions des modèles, sont contrôlables dans [results/v2/feature_trace_tuesday_21h.csv](results/v2/feature_trace_tuesday_21h.csv).

## 5. Protocole d'évaluation

Les modèles sont une Ridge, une Random Forest et un Gradient Boosting, avec les estimateurs déjà utilisés en V1. Ils reçoivent uniquement les variables V2 et sont entraînés avant chaque fenêtre de validation. Les deux baselines sont calculées indépendamment des modèles : même créneau une semaine avant, puis moyenne des quatre mêmes créneaux des semaines précédentes.

La sélection repose sur trois fenêtres chronologiques : `2025-07-01` à `2025-09-30`, `2026-01-01` à `2026-03-31` et `2026-04-01` à `2026-06-30`. La période `2026-07-01` à `2026-09-30` est le test ré-examiné de la V1 ; aucune méthode n'a été choisie avec ses scores. Il n'existe pas de période complète postérieure dans le snapshot disponible pour créer un nouveau test indépendant.

Le score principal est la MAE, en passages détectés par heure :

```text
MAE = moyenne(|observation - prévision|)
```

Les scores agrégés sont calculés sur exactement les mêmes lignes contenant l'observation, les deux baselines et les trois modèles. La couverture propre à chaque méthode est séparée dans [results/v2/coverage_table.csv](results/v2/coverage_table.csv).

## 6. Résultats

### Validation de sélection

| Méthode | MAE moyenne sur 3 fenêtres | MAE min | MAE max | Fenêtres |
| --- | ---: | ---: | ---: | ---: |
| Moyenne du même créneau, 4 semaines | 34,356 | 28,365 | 41,622 | 3 |
| Random Forest | 36,662 | 29,030 | 40,565 | 3 |
| Même créneau, semaine précédente | 39,501 | 31,104 | 50,393 | 3 |
| Gradient Boosting | 40,971 | 31,653 | 47,990 | 3 |
| Ridge | 71,606 | 52,956 | 89,029 | 3 |

La règle des quatre semaines est donc retenue sans regarder le test. La table détaillée par fenêtre est [results/v2/validation_window_scores.csv](results/v2/validation_window_scores.csv), et la synthèse de sélection est [results/v2/selection_summary.csv](results/v2/selection_summary.csv).

### Test ré-examiné

| Méthode | Créneaux communs | Dates | MAE (passages/heure) | Gain vs semaine précédente |
| --- | ---: | ---: | ---: | ---: |
| Même créneau, semaine précédente | 2 208 | 92 | 38,703 | 0,00 % |
| Moyenne du même créneau, 4 semaines | 2 208 | 92 | 30,947 | 20,04 % |
| Ridge | 2 208 | 92 | 91,980 | -137,66 % |
| Random Forest | 2 208 | 92 | 36,744 | 5,06 % |
| Gradient Boosting | 2 208 | 92 | 45,065 | -16,44 % |

Le tableau contrôlable est [results/v2/score_table.csv](results/v2/score_table.csv), et [figures/v2/figure_03_score_comparison.png](figures/v2/figure_03_score_comparison.png) en donne la vue graphique. La V2 ne revendique donc pas les 20,02 % de la V1 : ici, la comparaison utile est que la règle des quatre semaines bat la semaine précédente de 20,04 % sur ce trimestre, tandis que la forêt n'apporte que 5,06 %.

La couverture méthode par méthode est distincte du score commun :

| Split | Méthode | Créneaux observés | Créneaux disponibles | Dates disponibles |
| --- | --- | ---: | ---: | ---: |
| Validation | Semaine précédente | 6 551 | 6 550 | 273 |
| Validation | Moyenne des 4 semaines | 6 551 | 6 547 | 273 |
| Validation | Ridge / Random Forest / Gradient Boosting | 6 551 | 6 551 chacun | 273 |
| Test ré-examiné | Toutes les méthodes | 2 208 | 2 208 chacune | 92 |

Les quatre lignes manquantes de la moyenne des quatre semaines proviennent de références historiques absentes autour des anomalies DST ; elles sont exclues du score commun pour que les cinq méthodes soient comparées sur les mêmes créneaux.

## 7. Où l'erreur se concentre

La table complète est [results/v2/error_breakdown.csv](results/v2/error_breakdown.csv). Quelques repères sur le test :

| Segment | Dates observées | Créneaux | Semaine précédente | Quatre semaines |
| --- | ---: | ---: | ---: | ---: |
| 17:00 | 92 | 92 | 100,674 | 81,174 |
| 08:00 | 92 | 92 | 65,728 | 50,878 |
| Semaine | 66 | 1 584 | 40,008 | 32,601 |
| Week-end | 26 | 624 | 35,389 | 26,747 |
| Jour férié | 3 | 72 | 75,069 | 75,403 |
| Jour non férié | 89 | 2 136 | 37,477 | 29,448 |

Les heures de pointe restent les plus difficiles, mais la moyenne sur quatre semaines réduit l'erreur par rapport à la semaine précédente. Les jours fériés sont un cas limite : seulement trois dates sont réellement observées dans le test et la moyenne des quatre semaines est légèrement moins bonne que la semaine précédente. Cela ne permet pas de conclure sur un effet causal ; il manque les événements, les travaux et les changements de capteur.

La [journée ordinaire du 21 août 2026](figures/v2/figure_01_ordinary_day.png) a une MAE de 24,448 pour la méthode retenue. La [journée difficile du 6 juillet 2026](figures/v2/figure_02_difficult_day.png) monte à 108,917, malgré la moyenne sur quatre semaines.

## 8. Conclusion opérationnelle

À 18:00, la méthode conseillée est la moyenne du même créneau des quatre semaines précédentes : elle est plus stable, explicable et légèrement meilleure que la forêt sur les trois validations et le test ré-examiné. Sa erreur attendue sur le test est d'environ 30,95 passages détectés par heure, mais cette moyenne masque des erreurs nettement plus fortes autour des pointes et des jours atypiques. La décision raisonnable est de préparer des créneaux et des contrôles de capacité, pas de déduire une audience publicitaire sans visibilité, événements, profils de passants et inventaire média.
