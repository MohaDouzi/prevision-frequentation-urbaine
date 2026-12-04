# Guide de présentation — prévision de fréquentation urbaine

Ce document est un support de préparation à l'entretien. Il explique le projet avec des mots simples, puis donne les détails techniques utiles si le recruteur approfondit. Le projet est personnel : il n'a pas été commandé ni validé par JCDecaux.

## 1. Le projet en une phrase

À 18 h, heure locale de Seattle, je prévois heure par heure les passages de vélos détectés le lendemain par le compteur du Fremont Bridge, puis je compare des modèles de machine learning à deux règles historiques simples.

Le capteur ne compte pas des personnes uniques et ne mesure pas une audience publicitaire. Il compte des passages de vélos détectés par heure sur un site précis. Le lien avec la publicité extérieure est donc indirect : ce signal peut aider à préparer des créneaux, mais il ne permet pas de conclure combien de personnes ont vu une publicité.

## 2. Le pitch oral de 45 secondes

> J'ai travaillé sur un historique horaire du compteur du Fremont Bridge à Seattle. La question est opérationnelle : à 18 h, avec les informations réellement disponibles à ce moment, peut-on prévoir les 24 heures du lendemain ? J'ai construit deux références simples — le même créneau de la semaine précédente et la moyenne du même créneau sur les quatre semaines précédentes — puis comparé Ridge, Random Forest et Gradient Boosting avec une validation chronologique. La règle des quatre semaines est un concurrent très sérieux : dans l'expérience V2, elle a la meilleure moyenne de validation dans le bras A et obtient 30,947 passages par heure de MAE sur le trimestre juillet-septembre 2026 réexaminé. Dans la variante V2.1 enrichie, le Gradient Boosting gagne la moyenne des validations avec 32,592, mais la règle des quatre semaines reste meilleure sur ce trimestre avec 30,947 ; je recommanderais donc provisoirement la règle simple, tout en demandant une nouvelle période indépendante avant une mise en production.

## 3. La question essentielle : qu'est-ce que l'entraînement ?

Oui : entraîner un modèle signifie lui donner un jeu de données historique pour qu'il apprenne une relation entre des variables d'entrée `X` et une cible `y`.

Dans ce projet, une ligne correspond à un créneau horaire à prévoir :

```text
X = informations disponibles à 18 h la veille
y = nombre réellement observé pendant l'heure cible
```

Par exemple, pour prévoir mardi 14 juillet 2026 à 21 h :

- le modèle reçoit le calendrier de mardi, l'historique déjà disponible lundi à 18 h et, dans la variante V2.1 C, les quatre références hebdomadaires ;
- il ne reçoit pas le comptage de mardi à 21 h, ni celui de lundi à 21 h, car ces valeurs sont postérieures à la décision de lundi 18 h ;
- après mardi 21 h, l'observation réelle devient disponible et permet de calculer l'erreur.

### Les trois jeux à distinguer

| Jeu | Rôle dans ce projet | Ce qu'on en fait |
| --- | --- | --- |
| Entraînement | Créneaux historiques antérieurs, dont la mesure est terminée et disponible à la date de décision considérée | `fit(X_train, y_train)` apprend les paramètres du modèle |
| Validation | Trois fenêtres chronologiques séparées | On prédit ces créneaux, on calcule la MAE et on choisit la méthode |
| Test final | 1er juillet au 30 septembre 2026 | On mesure la performance finale de la méthode retenue |

Le temps est important. Ce n'est pas un tirage aléatoire : les données futures ne doivent jamais se retrouver dans l'entraînement d'une prévision passée.

### Ce que fait concrètement une fenêtre

Pour chaque fenêtre de validation :

1. Je fixe la première journée à prévoir.
2. Je calcule le premier `forecast_origin`, c'est-à-dire la veille à 18 h dans `America/Los_Angeles`.
3. Je garde pour l'entraînement uniquement les observations dont l'intervalle de mesure est terminé et dont la cible est disponible au plus tard à cet instant.
4. J'ajuste les prétraitements et le modèle sur cet entraînement uniquement.
5. Je prédis les créneaux de la fenêtre, puis je calcule la MAE.

La coupure V2.1 corrige un point subtil : si la fenêtre commence le 1er juillet, l'origine de la première décision est le 30 juin à 18 h. L'heure 18–19, 19–20, ..., 23–00 de la veille ne doit donc pas être une cible d'entraînement, sauf si elle est réellement disponible à 18 h. Dans l'hypothèse opérationnelle retenue, l'intervalle 17–18 se termine exactement à 18 h et est admissible ; 18–19 se termine à 19 h et ne l'est pas.

La V2 initiale filtrait par date et incluait six heures trop récentes. La V2.1 mesure séparément cette correction dans le bras B. Le bras C ajoute ensuite les deux variables historiques hebdomadaires aux modèles.

### Validation : ce que cela veut dire ici

La validation n'est pas le test final. Elle sert à choisir la méthode avant de regarder le test. Les trois fenêtres utilisées sont :

- `2025-07-01` à `2025-09-30` ;
- `2026-01-01` à `2026-03-31` ;
- `2026-04-01` à `2026-06-30`.

Chaque fenêtre produit une MAE. La sélection principale donne le même poids à chaque fenêtre : je moyenne les trois MAE par fenêtre, et je choisis la plus petite moyenne. Une autre colonne peut regrouper toutes les heures ; ce résultat répond à une autre question et ne doit pas être confondu avec la moyenne des fenêtres.

Le test est `2026-07-01` à `2026-09-30`. Il a déjà été examiné dans la V1, donc je le présente comme un trimestre réexaminé et non comme une évaluation indépendante parfaite. La conclusion est plus solide si une nouvelle période complète, gardée à l'écart avant tout réglage, confirme le résultat.

### Ce qui est entraîné et ce qui ne l'est pas

- Ridge, Random Forest et Gradient Boosting sont entraînés avec `fit`.
- La semaine précédente et la moyenne des quatre semaines sont des règles : elles ne possèdent pas de paramètres appris par optimisation.
- Les baselines restent néanmoins indispensables : elles donnent le niveau qu'un modèle doit dépasser pour être utile.
- En V2.1, B et C utilisent les mêmes lignes d'entraînement et d'évaluation dans la comparaison contrôlée. La différence C est donc l'information hebdomadaire donnée aux modèles, pas un changement caché d'échantillon.

## 4. D'où viennent les données et comment elles sont préparées

Les détails de code sont dans [src/freq_urb/data.py](./src/freq_urb/data.py), la provenance dans [sources/SOURCES.md](./sources/SOURCES.md) et [sources/manifest.json](./sources/manifest.json).

### Compteur

La source est l'historique public du compteur Fremont Bridge de la City of Seattle, récupéré via Socrata. Le fichier fournit des timestamps représentant l'heure locale et un comptage horaire. Il ne contient pas une mesure de personnes exposées à une publicité.

La préparation fait ceci :

1. lire les données brutes et conserver la réponse téléchargée ;
2. interpréter les timestamps valides comme des heures locales de Seattle ;
3. convertir ces heures locales en instants UTC avec le fuseau `America/Los_Angeles` ;
4. calculer la fin de l'intervalle de mesure : `measurement_end_utc = timestamp_utc + 1 heure` ;
5. conserver les anomalies de changement d'heure au lieu de les déplacer ou de les fusionner silencieusement ;
6. utiliser l'heure locale seulement pour déterminer le jour cible, l'heure cible et les références hebdomadaires.

Cette séparation évite de comparer deux heures civiles qui correspondent à des instants différents. Les jointures techniques se font sur l'instant UTC ; l'interprétation métier se fait dans le fuseau de Seattle.

### Météo

La météo vient d'un snapshot Open-Meteo conservé dans le dépôt et demandé directement en UTC. Elle a été préparée, normalisée et jointe sur `timestamp_utc` pour vérifier l'alignement hiver/été.

Mais elle n'est pas utilisée dans les modèles finaux V2/V2.1. La raison est méthodologique : le fichier contient une météo réalisée, pas la preuve qu'une prévision météo du lendemain avait été émise et disponible avant 18 h. Utiliser cette météo réalisée aurait donné une information du futur. Pour rester honnête et reproductible, je conserve la météo pour l'audit de fuseaux et je l'exclus du modèle final.

Si le recruteur demande si la météo est inutile : non. Elle pourrait être utile en production, mais il faudrait un historique de prévisions météo archivées, avec l'heure d'émission, et n'utiliser que la dernière prévision disponible avant 18 h.

### SQLite

SQLite sert de stockage local léger pour certaines tables préparées et les contrôles de l'expérience. Ce n'est ni un entrepôt de données industriel ni un modèle de machine learning. Le rôle important ici est de pouvoir retrouver localement les données normalisées, les jointures et les résultats sans dépendre d'un serveur.

### Snapshot et empreinte SHA-256

Un snapshot est une copie figée de la réponse brute récupérée à une date donnée. Le producteur peut modifier ou republier son historique ; le snapshot permet donc de dire exactement quel contenu a servi à l'expérience.

Une empreinte SHA-256 est une courte signature calculée à partir du fichier. Si un seul octet change, l'empreinte change. Elle permet de vérifier que le fichier utilisé aujourd'hui est bien le même que celui déclaré dans le manifeste ; ce n'est pas un chiffrement et cela ne remplace pas la conservation du fichier.

## 5. Les variables utilisées

Les variables finales sont définies dans [src/freq_urb/features.py](./src/freq_urb/features.py). Elles sont calculées depuis les informations disponibles à l'origine de prévision, pas depuis la fin de l'heure cible.

### Variables communes V2

- `target_hour_sin`, `target_hour_cos` : heure cible encodée de manière cyclique ; 23 h et 0 h restent proches mathématiquement ;
- `target_dow_sin`, `target_dow_cos` : jour de la semaine encodé de la même façon ;
- `is_weekend` et `is_holiday` : calendrier ;
- `target_month_sin`, `target_month_cos` : saisonnalité mensuelle ;
- `count_last_completed` : dernier comptage horaire terminé et disponible à 18 h ;
- `count_recent_mean_6h` : moyenne des six dernières heures terminées disponibles ;
- `count_recent_mean_24h` : moyenne des 24 dernières heures terminées disponibles.

### Variables ajoutées dans V2.1 C

- `baseline_last_week` : comptage du même jour de la semaine et de la même heure, une semaine avant ;
- `baseline_four_week_mean` : moyenne des mêmes créneaux quatre, trois, deux et une semaines avant.

Pour mardi 14 juillet 2026 à 21 h, les quatre références sont précisément les 7 juillet, 30 juin, 23 juin et 16 juin 2026, toutes à 21 h locales. Leur moyenne vaut 152,5 ; l'observation finale vaut 154. Cet exemple est vérifiable dans [results/v2/feature_trace_tuesday_21h.csv](./results/v2/feature_trace_tuesday_21h.csv).

La liste avec `lag_24`, `lag_168`, moyenne glissante et météo retardée appartient au protocole historique V1. Elle ne doit pas être présentée comme la liste des variables finales V2.1 : certaines de ces variables étaient construites autour de l'heure cible et pouvaient utiliser des informations indisponibles à 18 h.

## 6. Les trois modèles et leurs paramètres

Les estimateurs sont dans [src/freq_urb/models.py](./src/freq_urb/models.py). Les hyperparamètres sont restés fixes pendant la comparaison V2.1 ; je n'ai pas modifié les paramètres pour retrouver un score particulier.

### Ridge

Ridge est une régression linéaire régularisée. Elle cherche une combinaison pondérée des variables et ajoute une pénalisation `alpha=10.0` sur la taille des coefficients. La pénalisation limite les coefficients trop grands, réduit la sensibilité aux variables corrélées et aide à éviter un ajustement excessif.

Le pipeline standardise d'abord les variables avec `StandardScaler`, puis applique `Ridge(alpha=10.0)`. Le 10 n'est pas une constante universelle : c'est un choix fixé dans ce projet pour obtenir une référence linéaire régularisée. Dans une étude de production, je le choisirais sur une validation imbriquée ou une recherche de paramètres faite uniquement sur les fenêtres d'entraînement/validation.

### Random Forest

La forêt entraîne plusieurs arbres de décision et moyenne leurs prédictions. Les paramètres sont :

```text
n_estimators = 200
max_depth = 20
min_samples_leaf = 2
random_state = 42
n_jobs = -1
```

`max_depth=20` ne signifie pas que l'arbre pose 20 questions prédéfinies. L'algorithme choisit automatiquement, à partir de l'entraînement, des variables et des seuils de séparation ; 20 est seulement la profondeur maximale d'un chemin dans chaque arbre. `min_samples_leaf=2` évite des feuilles trop petites. `random_state=42` rend l'expérience reproductible.

### Gradient Boosting

Le Gradient Boosting construit les arbres successivement. Chaque nouvel arbre cherche à corriger les erreurs résiduelles des précédents, alors qu'une Random Forest entraîne des arbres de façon plus indépendante puis moyenne leurs sorties.

Les paramètres sont :

```text
n_estimators = 250
learning_rate = 0.04
max_depth = 3
min_samples_leaf = 5
loss = "huber"
random_state = 42
```

La perte de Huber est quadratique pour les petites erreurs et se rapproche d'une perte absolue pour les grandes erreurs. Elle donne donc une information précise autour des erreurs normales tout en limitant l'influence d'une pointe exceptionnelle. Elle ne supprime pas les grosses erreurs : elle les rend simplement moins dominantes pendant l'apprentissage.

## 7. Résultats à présenter

Le tableau complet A/B/C est [results/v2_1/abc_selection_summary.csv](./results/v2_1/abc_selection_summary.csv), et le détail par fenêtre est [results/v2_1/abc_scores_by_window.csv](./results/v2_1/abc_scores_by_window.csv).

### Comparaison contrôlée A/B/C

| Bras | Ce qui change | Méthode sélectionnée en validation | MAE moyenne des 3 fenêtres |
| --- | --- | --- | ---: |
| A | V2 publiée | Moyenne des 4 semaines | 34,356 |
| B | A + coupure d'entraînement corrigée | Moyenne des 4 semaines | 34,356 |
| C | B + deux variables hebdomadaires dans les modèles | Gradient Boosting | 32,592 |

Les gagnants des trois fenêtres dans A et B sont respectivement : moyenne des quatre semaines, Random Forest, Random Forest. La règle simple gagne donc une fenêtre et la Random Forest deux ; la règle gagne la moyenne des trois fenêtres grâce à son avance sur la première. Dans C, le Gradient Boosting gagne la moyenne des validations.

### Trimestre réexaminé

Sur les 2 208 créneaux de juillet à septembre 2026 :

| Méthode C | MAE en passages/heure |
| --- | ---: |
| Semaine précédente | 38,703 |
| Moyenne des 4 semaines | 30,947 |
| Ridge enrichi | 34,196 |
| Random Forest enrichie | 32,312 |
| Gradient Boosting enrichi | 32,079 |

La MAE est une erreur moyenne observée sur cette période. Elle signifie ici qu'en moyenne absolue, la prédiction s'écarte de la mesure d'environ le nombre indiqué de passages par heure. Elle peut être beaucoup plus élevée sur une heure de pointe ; une moyenne ne montre pas toute la distribution des erreurs. La RMSE pénaliserait davantage les grosses erreurs, tandis que la MAE est plus lisible dans l'unité métier.

La règle des quatre semaines gagne le trimestre avec 30,947, même si le Gradient Boosting a été sélectionné sur la moyenne des validations avec 32,592. Ce n'est pas contradictoire : la sélection et le test représentent des périodes différentes, et le trimestre a déjà été examiné. Il faut le dire comme une divergence entre sélection statistique et performance sur la période réexaminée, pas comme une preuve que la validation est inutile.

### Comment lire `n_emplacements_communs` et `n_dates_communes`

Dans ce projet il n'y a qu'un site : le Fremont Bridge. `n_emplacements_communs` indique donc le nombre de sites présents à la fois dans les deux séries comparées ; il vaut généralement 1. Dans une étude multi-sites, il permettrait d'éviter de comparer un modèle sur des sites différents.

`n_dates_communes` indique le nombre de dates locales qui contiennent des créneaux valides pour les deux méthodes comparées. Ce n'est pas le nombre total d'heures. Deux méthodes peuvent avoir des couvertures différentes ; c'est pourquoi les tableaux publient également le nombre de créneaux communs et la couverture individuelle.

## 8. Ce que je montre au recruteur en trois minutes

Je n'ouvre pas tout le code. Je prépare trois éléments :

1. **Le graphique** : [figures/v2_1/figure_02_abc_test.png](./figures/v2_1/figure_02_abc_test.png). Phrase : « Voici la comparaison sur le trimestre réexaminé ; la règle des quatre semaines reste meilleure que les modèles enrichis sur cette période. » Relance probable : « Pourquoi l'avoir gardée si le Gradient Boosting gagne en validation ? » Réponse : « La sélection et le trimestre ne sont pas la même période ; je privilégie provisoirement la règle pour sa performance observée, sa maintenance et son interprétabilité, mais je veux une nouvelle période indépendante. »
2. **Le tableau** : [results/v2_1/abc_selection_summary.csv](./results/v2_1/abc_selection_summary.csv). Phrase : « Ce tableau sépare l'effet de la coupure d'entraînement et l'effet de donner aux modèles les références hebdomadaires. » Relance probable : « Que gagne exactement la variante C ? » Réponse : « Elle rend l'information historique directe accessible aux modèles ; le Gradient Boosting passe à 32,592 de moyenne de validation, mais cela ne suffit pas à battre la règle sur le trimestre réexaminé. »
3. **L'exemple daté** : [results/v2/feature_trace_tuesday_21h.csv](./results/v2/feature_trace_tuesday_21h.csv). Phrase : « Pour mardi 14 juillet à 21 h, la décision est prise lundi à 18 h ; les quatre références sont les mêmes créneaux des 7 juillet, 30 juin, 23 juin et 16 juin, soit une moyenne de 152,5, pour une observation finale de 154. » Relance probable : « Comment savez-vous que vous n'avez pas utilisé le futur ? » Réponse : « Chaque variable possède une date source antérieure ou égale à l'origine du 13 juillet à 18 h ; les tests modifient artificiellement les observations postérieures et vérifient que les variables restent inchangées. »

La page autonome [presentation/index.html](./presentation/index.html) permet d'afficher ces éléments sans ouvrir VS Code.

## 9. Réponses courtes aux questions techniques probables

**Pourquoi la moyenne des quatre semaines est-elle une bonne baseline ?**

Elle exploite directement la saisonnalité hebdomadaire attendue : mardi 21 h ressemble souvent davantage aux mardis 21 h récents qu'à l'heure précédente. Elle ne nécessite pas d'entraînement et reste transparente. Elle échoue si un événement ponctuel, une météo extrême, une fermeture ou une rupture de régime rend les quatre semaines atypiques.

**Pourquoi une validation chronologique ?**

Parce qu'en production le futur n'est pas disponible. Un découpage aléatoire mélangerait des heures futures et passées et donnerait une performance trop optimiste. Ici, les variables sont construites autour d'une origine fixe à 18 h.

**Pourquoi la MAE ?**

Elle est exprimée en passages par heure et donne une erreur moyenne facile à expliquer. Elle est moins sensible qu'une RMSE à une journée exceptionnelle, mais elle peut masquer la gravité de quelques très grosses erreurs ; je consulterais aussi les quantiles, les erreurs par heure et les jours difficiles.

**Que compte exactement le capteur ?**

Des passages de vélos détectés par heure à un endroit donné. Un passage n'est ni une personne unique, ni une impression publicitaire : un même cycliste peut être compté plusieurs fois et une personne exposée peut ne pas être comptée par ce capteur.

**Pourquoi le modèle peut-il perdre le trimestre suivant ?**

Les fenêtres peuvent avoir des régimes différents : saison, vacances, événements et distribution des pointes. La validation estime la capacité de généralisation sur les périodes disponibles, mais elle ne garantit pas la performance de chaque trimestre futur.

**Quelle méthode choisir concrètement ?**

Pour un premier usage métier, je choisirais la moyenne des quatre semaines : elle obtient 30,947 sur le trimestre réexaminé, se calcule sans service de modèle et se justifie directement. Avant de l'utiliser, je vérifierais une nouvelle période indépendante, la fraîcheur du compteur, les jours atypiques et la disponibilité d'informations exogènes réellement connues à 18 h.

**Que fait Ridge avec `alpha=10` ?**

Il apprend une relation linéaire, après standardisation, tout en pénalisant les coefficients trop grands. `alpha=10` contrôle le compromis entre ajustement et régularisation ; ce n'est pas une vérité métier et il pourrait être retuné sur des validations séparées.

**L'arbre pose-t-il 20 questions ?**

Non. `max_depth=20` est une limite de profondeur. Les variables et seuils des séparations sont choisis automatiquement à partir de l'entraînement ; ils diffèrent d'un arbre à l'autre dans une forêt.

**Pourquoi Random Forest et Gradient Boosting sont-ils différents ?**

La Random Forest moyenne de nombreux arbres afin de réduire la variance. Le Gradient Boosting construit des arbres successifs qui corrigent progressivement les erreurs ; il peut être plus précis mais aussi plus sensible au réglage et aux changements de distribution.

**Pourquoi ne pas utiliser la météo ?**

Parce que nous n'avons pas prouvé qu'une prévision météo du lendemain, émise avant 18 h, était disponible dans les données archivées. La météo réalisée serait une fuite d'information ; elle est conservée pour l'audit UTC, mais exclue des modèles finaux.

**Quel est le principal risque méthodologique restant ?**

Le test juillet-septembre 2026 a déjà été observé plusieurs fois. Il faut donc considérer sa performance comme une ré-évaluation et réserver une nouvelle période complète avant de conclure définitivement.

## 10. MLOps : ce que je dois savoir et ce qui existe réellement

Le MLOps est l'organisation du cycle de vie d'un modèle : données, entraînement, validation, déploiement, suivi, réaction aux problèmes et nouvelle version. Il ne faut pas dire que ce dépôt utilise Airflow, MLflow, Docker ou Kubernetes : ces outils ne sont pas présents dans le projet.

### Cycle de vie appliqué à ce projet

1. **Collecte** : récupérer le compteur et, séparément, les snapshots météo.
2. **Versionnement** : conserver les réponses brutes, leurs périodes d'extraction et leurs SHA-256.
3. **Préparation** : normaliser les heures, convertir en UTC, traiter les anomalies DST et construire les lignes disponibles à 18 h.
4. **Entraînement** : ajuster les prétraitements et les modèles sur l'historique admissible.
5. **Validation** : comparer trois fenêtres chronologiques et sélectionner selon la moyenne des MAE par fenêtre.
6. **Évaluation** : mesurer sur une période tenue à part, avec la réserve que le trimestre actuel a déjà été réexaminé.
7. **Publication** : pousser code, configuration, prédictions, scores, figures et documentation avec un commit identifiable.
8. **Surveillance** : comparer les nouvelles données et les erreurs réelles aux références historiques.
9. **Réentraînement ou retour arrière** : déclencher une nouvelle expérience seulement selon une règle documentée et conserver l'ancienne version si la nouvelle est moins bonne.

### Quelle dérive surveiller ?

- **Dérive des données** : davantage de valeurs manquantes, changement de fréquence, heures dupliquées, décalage de fuseau ou capteur bloqué ;
- **Dérive des variables** : la distribution des heures, des compteurs récents ou des références hebdomadaires change ;
- **Dérive de la cible** : le nombre réel de passages change de niveau ou de saisonnalité ;
- **Dérive de performance** : la MAE, la RMSE ou l'erreur par heure augmente ;
- **Dérive de relation** : les mêmes variables ne prédisent plus la cible de la même façon, par exemple après une piste fermée ou un événement récurrent.

### Monitoring minimal que je proposerais

À chaque cycle quotidien ou hebdomadaire :

- nombre de lignes reçues et taux de valeurs manquantes ;
- min/max et distribution des timestamps en UTC et en heure locale ;
- détection des doublons et des trous horaires ;
- couverture de la baseline et du modèle ;
- comparaison de la distribution des variables avec une période de référence ;
- MAE et RMSE dès que les observations réelles sont disponibles ;
- MAE par heure, semaine/week-end, jour férié et quantile de fréquentation ;
- comparaison systématique à la moyenne des quatre semaines.

Une alerte ne signifie pas automatiquement « réentraîner ». Je chercherais d'abord la cause : problème de flux, changement de capteur, événement ponctuel ou véritable dérive. Le réentraînement serait déclenché par une règle documentée, par exemple une hausse persistante de l'erreur sur plusieurs semaines et la confirmation que les données sont saines.

### Ce qui manque pour une vraie production

Il faudrait un flux de comptage avec SLA de disponibilité, un historique de prévisions météo avec heure d'émission, un stockage d'artefacts plus robuste, une orchestration planifiée, un registre de modèles, des alertes et une procédure de rollback. Le dépôt fournit déjà les bonnes bases de traçabilité, mais il s'agit encore d'un projet reproductible de portfolio, pas d'un service de prévision exploité 24 h/24.

## 11. Commandes à connaître

Sur Ubuntu, `python` peut ne pas être installé comme alias. Dans ce projet, la commande fiable est :

```bash
cd ~/Documents/freq_urb
.venv/bin/python -m pytest -q
```

Ou, après activation de l'environnement :

```bash
source .venv/bin/activate
python -m pytest -q
```

Pour recalculer les scores depuis les prédictions déjà publiées, sans réentraîner :

```bash
.venv/bin/python scripts/recalculate_scores.py --version v21
```

Pour refaire l'expérience V2.1 :

```bash
.venv/bin/python scripts/run_v21_experiment.py
```

Pour vérifier les artefacts publiés, les commandes et les résultats, commencer par [README.md](./README.md), puis ouvrir [results/v2_1/abc_selection_summary.csv](./results/v2_1/abc_selection_summary.csv) et [RAPPORT_PROJET.md](./RAPPORT_PROJET.md).

## 12. Les trois phrases à retenir

La méthode qui gagne la moyenne des trois validations V2.1 C est le Gradient Boosting enrichi, avec une MAE moyenne de 32,592 passages par heure.

Sur le trimestre juillet-septembre 2026 réexaminé, la moyenne des quatre semaines gagne avec une MAE de 30,947 passages par heure.

Pour une équipe métier, je recommanderais provisoirement la règle des quatre semaines pour sa performance observée et sa simplicité, mais l'incertitude principale est l'absence d'une nouvelle période indépendante et la possibilité d'un changement de régime du compteur.
