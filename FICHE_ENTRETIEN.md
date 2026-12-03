# Fiche d'entretien technique — parcours oral de cinq minutes

## Fil conducteur de cinq minutes

Je commence par la question métier et je définis précisément la cible : ici, des vélos détectés par heure sur un compteur public, pas des personnes exposées à une publicité. Je montre ensuite la baseline de la semaine précédente et le découpage chronologique, puis je compare Ridge, Random Forest et Gradient Boosting sur la validation avant de verrouiller le test final du 2026-07-01 au 2026-09-30. Je termine par le gain de 20,02 % sur 2 208 créneaux identiques, la journée du 4 juillet où le modèle perd contre la baseline, et les informations manquantes avant toute décision média.

## Questions probables et réponses orales

### Que compte exactement un capteur ? Pourquoi un nombre de passages ne donne-t-il pas directement le nombre de personnes exposées à une publicité ?

Le compteur du Fremont Bridge utilise des boucles inductives sur les cheminements piétons/vélos et agrège les vélos détectés pendant une heure, avec deux champs directionnels et une colonne combinée. Un passage peut être le même individu plusieurs fois, le capteur ne mesure pas l'identité ni le temps passé dans le champ visuel, et le fichier ne contient pas la visibilité d'un support. Je parle donc de « vélos détectés par heure », jamais d'audience publicitaire.

Contrôle : la définition du producteur est reprise dans [sources/SOURCES.md](sources/SOURCES.md) et dans les données brutes [data/raw/seattle_counter_2024-01-01_2026-09-30.json](data/raw/seattle_counter_2024-01-01_2026-09-30.json).

### Pourquoi le même créneau de la semaine précédente est-il une référence exigeante ? Quand cette règle échoue-t-elle dans nos données ?

Le lag de 168 heures respecte immédiatement le jour et l'heure, donc il capture une partie de la saisonnalité hebdomadaire sans entraîner de modèle. Il échoue quand la semaine comparable n'est pas comparable : jour férié, événement, travaux, rupture de capteur ou météo très différente. Dans nos résultats, la faiblesse est visible sur des journées atypiques comme le 4 juillet 2026, où la MAE du modèle est 71,046 contre 68,833 pour la baseline.

Contrôle : [results/example_day_predictions.csv](results/example_day_predictions.csv) et [figures/figure_03_example_day.png](figures/figure_03_example_day.png).

### Qu'apprend une régression Ridge et à quoi sert sa pénalisation ? Quelle différence de principe entre une Random Forest qui moyenne des arbres et un Gradient Boosting qui corrige progressivement les erreurs ?

La Ridge apprend une combinaison additive des variables, après standardisation, et la pénalisation L2 réduit les coefficients pour stabiliser la solution quand les variables sont corrélées ; elle échange donc un peu de biais contre moins de variance. Une Random Forest construit des arbres variés et moyenne leurs sorties, tandis qu'un Gradient Boosting ajoute séquentiellement des arbres pour corriger les résidus des précédents. Dans cette expérience, la validation donne 37,575 à la Ridge, 26,880 au Random Forest et 30,447 au Gradient Boosting.

Contrôle : les paramètres sont dans [src/freq_urb/models.py](src/freq_urb/models.py), les résultats dans [experiments/EXPERIMENTS.csv](experiments/EXPERIMENTS.csv).

### Pourquoi une validation chronologique ? Donne un exemple daté du projet où une variable apparemment légitime introduirait une information venue du futur.

Une validation chronologique reproduit l'usage réel : apprendre sur le passé et prévoir une période ultérieure, sans mélanger les régimes. Pour prévoir le 4 juillet 2026 à 19:00, utiliser la météo réalisée à 19:00 ou le total de la journée du 4 juillet introduirait une information disponible seulement après le début du créneau ; utiliser le comptage de 20:00 serait une fuite encore plus directe. Le code n'utilise que la météo de 18:00 et les observations strictement antérieures, avec un test séparé de juillet à septembre.

Contrôle : [src/freq_urb/features.py](src/freq_urb/features.py) et les dates dans [src/freq_urb/config.py](src/freq_urb/config.py).

### Pourquoi la MAE ? Que représente-t-elle dans notre unité ? Quelle limite importante masque-t-elle ? Que changerait une métrique comme la RMSE ?

La MAE est directement lisible : 30,954 signifie qu'en moyenne la prédiction s'écarte de 30,954 vélos détectés par heure, sans amplifier les écarts. Elle masque toutefois la direction de l'erreur et donne le même poids à une erreur de 50 dans une heure creuse et à une erreur de 50 dans une pointe ; elle ne dit pas non plus si quelques catastrophes existent. La RMSE élèverait les grandes erreurs au carré et serait plus sensible aux pics, mais serait moins directement exprimable dans l'unité d'un écart typique.

Contrôle : formule et unité dans [README.md](README.md), chiffres dans [results/score_table.csv](results/score_table.csv).

### Quel modèle a été retenu sur la validation ? Quel résultat a-t-il obtenu sur le test final, face à la baseline et sur exactement les mêmes observations ?

Le Random Forest a été retenu parce qu'il a la plus petite MAE de validation : 26,880 contre 43,719 pour la baseline, soit 38,52 % de gain. Sur le test final, il obtient 30,954 contre 38,703, soit 20,02 % de gain, sur exactement 2 208 lignes complètes comparables. Le test n'a pas servi à choisir le modèle.

Contrôle : lignes `validation` et `test` de [results/score_table.csv](results/score_table.csv), ou [figures/figure_02_test_mae.png](figures/figure_02_test_mae.png).

### Où le modèle apporte-t-il réellement quelque chose ? Où fait-il moins bien ? Quelles explications avons-nous testées et lesquelles restent des hypothèses ?

Le gain est surtout aux heures de pointe : à 17h, la MAE passe de 100,674 à 85,149, et à 8h de 65,728 à 54,238. Le modèle fait légèrement moins bien à 0h, 11,496 contre 10,804, et sur la journée du 4 juillet, 71,046 contre 68,833 ; une vraie ligne de cette journée est 505 observés contre 231 pour la baseline et 190,842225 pour le Random Forest à 19:00. Nous avons contrôlé l'erreur par heure et inspecté une journée atypique ; l'effet exact des événements, travaux et ruptures de capteur reste une hypothèse car aucune table causale n'est publiée.

Contrôle : [results/score_by_hour_test.csv](results/score_by_hour_test.csv), [results/example_day_predictions.csv](results/example_day_predictions.csv) et [figures/figure_03_example_day.png](figures/figure_03_example_day.png).

### Si une équipe JCDecaux voulait utiliser ces prévisions pour choisir des créneaux, quelle décision pourrait-elle raisonnablement prendre ? Quelle information lui manquerait encore ?

Elle pourrait raisonnablement utiliser le modèle pour prioriser des créneaux de pointe à vérifier, dimensionner une collecte complémentaire ou comparer des scénarios de fréquentation, avec une marge d'incertitude. Elle ne devrait pas transformer directement la sortie en nombre de personnes exposées ou en valeur média. Il manquerait notamment l'audience réellement visible, les événements et travaux, le sens et le profil des passants, l'inventaire des faces, ainsi qu'un coût métier des erreurs.

Contrôle : limites et périmètre dans [RAPPORT_PROJET.md](RAPPORT_PROJET.md).

## Démonstration sans exécuter le code — trois minutes

### 1. Comprendre le phénomène — 45 secondes

À ouvrir : [figures/figure_01_weekly_profile.png](figures/figure_01_weekly_profile.png).

Phrase à dire : « La forme horaire est différente selon le type de journée : les jours ouvrés ont des pointes marquées, alors que le week-end est plus étalé ; c'est précisément pourquoi une référence hebdomadaire est un bon point de départ mais pas une vérité universelle. »

Relance probable : « Avez-vous contrôlé que ce n'est pas seulement la météo ? » Réponse : « La météo est jointe et utilisée avec un retard d'une heure, mais je n'ai pas de protocole causal ni de journal d'événements ; je présente donc cette figure comme un phénomène descriptif, pas comme un effet causal. »

### 2. Juger la performance — 60 secondes

À ouvrir : [results/score_table.csv](results/score_table.csv), puis éventuellement [figures/figure_02_test_mae.png](figures/figure_02_test_mae.png).

Phrase à dire : « Le choix a été fait sur la validation et le Random Forest garde un gain de 20,02 % sur 2 208 créneaux jamais utilisés pour choisir ; la comparaison est équitable parce que chaque ligne a observation, baseline et trois prédictions. »

Relance probable : « Pouvez-vous retrouver le chiffre sans le modèle ? » Réponse : « Oui, `python scripts/recalculate_scores.py` lit uniquement `results/predictions_final.csv.gz`, recalcule la MAE et le gain, puis produit une table indépendante. »

### 3. Discuter une limite — 75 secondes

À ouvrir : [figures/figure_03_example_day.png](figures/figure_03_example_day.png).

Phrase à dire : « Le 4 juillet 2026, la journée est atypique : à 19:00 on observe 505 passages, alors que la baseline prévoit 231 et le Random Forest 190,842225 ; sur cette journée, le modèle est même légèrement moins bon que la baseline. »

Relance probable : « Quelle action prendriez-vous ? » Réponse : « Je déclencherais une vérification d'événement, de travaux et de qualité du capteur avant de modifier le modèle ; il ne faut pas attribuer automatiquement l'écart à la météo ou au modèle sans information externe. »
