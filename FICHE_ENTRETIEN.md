# Fiche d'entretien — défendre la V2 en deux minutes

## Réponse orale de deux minutes

« La décision préparée est prise à 18:00 à Seattle : prévoir, pour le lendemain, le nombre de vélos détectés à chaque heure sur le Fremont Bridge. Le compteur donne un nombre de passages dans un intervalle horaire ; ce n'est pas directement une audience, car il ne distingue ni les individus ni la visibilité d'une publicité.

J'ai donc associé toutes les heures d'une journée au même `forecast_origin`, 18:00 la veille. À cet instant, je connais le calendrier de demain, les quatre mêmes créneaux des semaines précédentes et les comptages terminés, mais pas les observations de demain ni la météo réalisée de demain. La source publique Seattle étant mensuelle, j'ai explicitement simulé un flux opérationnel où le comptage 17:00–18:00 devient disponible à 18:00.

J'ai comparé deux règles simples et trois modèles sur les mêmes lignes : le créneau de la semaine précédente, la moyenne du même créneau des quatre semaines précédentes, Ridge, Random Forest et Gradient Boosting. La sélection est faite sur trois fenêtres chronologiques ; la période juillet–septembre 2026 est conservée comme test ré-examiné de la V1, pas comme une nouvelle période indépendante.

La V2.1 apporte une comparaison contrôlée : avec la coupure corrigée et les deux baselines hebdomadaires données aux modèles, le Gradient Boosting gagne la validation moyenne avec 32,592 passages par heure, devant la forêt à 32,738 et la moyenne des quatre semaines à 34,356. Sur le trimestre juillet-septembre 2026 déjà examiné, la moyenne des quatre semaines gagne avec 30,947, devant le Gradient Boosting à 32,079 et la forêt à 32,312. Je recommanderais donc la règle simple pour une première décision métier, en expliquant clairement que cette recommandation de maintenance est distincte du gagnant statistique de la validation. »

## Questions techniques probables

### Que compte le capteur ?

Il compte les vélos détectés par les boucles inductives sur les cheminements du pont, agrégés sur une heure. Un même cycliste peut repasser, le capteur ne mesure pas l'identité, le temps de regard ni la visibilité d'une publicité : je parle donc de passages détectés, pas de personnes exposées.

### Pourquoi comparer aussi la moyenne des quatre semaines ?

La semaine précédente respecte le calendrier mais peut être atypique ; la moyenne des quatre mêmes créneaux réduit l'influence d'une seule semaine anormale. Elle est une baseline exigeante et explicable, mais elle perd sa couverture si l'une des quatre observations manque ; cette couverture est publiée séparément.

### Qu'est-ce qui est réellement connu à 18:00 ?

Pour prévoir mardi 21:00, l'origine est lundi 18:00. J'utilise le calendrier de mardi, les mêmes créneaux jusqu'au mardi précédent, et l'historique du compteur terminé à lundi 18:00 ; je n'utilise ni lundi 21:00, ni mardi matin, ni une météo réalisée après lundi 18:00.

### Pourquoi ne pas utiliser la météo ?

L'archive Open-Meteo donne une heure valide, mais pas l'heure d'émission de la prévision correspondante. Sans cette origine, je ne peux pas démontrer qu'une température du lendemain était connue à 18:00 ; je préfère donc une V2 sans météo future plutôt qu'une variable qui fuit le futur.

### Pourquoi les dates et les fuseaux sont-ils importants ?

La source Seattle est un timestamp flottant sans offset. Je l'interprète comme heure locale, convertis les lignes valides en UTC pour les jointures, et marque comme non utilisables les `02:00` inexistantes au printemps et les `01:00` ambigus à l'automne ; je ne les déplace pas arbitrairement.

### Comment les modèles ont-ils été évalués ?

Chaque validation entraîne sur les dates antérieures à sa fenêtre et prédit une fenêtre ultérieure : juillet–septembre 2025, janvier–mars 2026, puis avril–juin 2026. La sélection utilise la moyenne des MAE de ces trois fenêtres ; juillet–septembre 2026 a déjà été inspecté dans la V1 et reste donc un test ré-examiné, sans réglage dessus.

### Pourquoi la méthode qui gagne en validation peut-elle perdre le trimestre suivant ?

Une validation mesure plusieurs régimes passés, alors que le trimestre suivant peut contenir une saisonnalité, des événements ou des ruptures différentes. Ici, le Gradient Boosting enrichi gagne la moyenne des trois validations, mais la moyenne des quatre semaines obtient 30,947 contre 32,079 sur juillet-septembre 2026 ; ce trimestre a déjà été examiné et ne doit pas être présenté comme une preuve indépendante.

### Que choisiriez-vous concrètement et que vérifieriez-vous avant de l'utiliser ?

Je commencerais par la moyenne des quatre semaines, car elle gagne le trimestre observé et reste explicable sans déploiement de modèle. Avant usage, je vérifierais la latence réelle du compteur, les événements et travaux, la couverture des quatre références, les erreurs par heure et jours fériés, puis je comparerais sur un trimestre futur gelé avant toute décision.

### Que disent exactement les résultats ?

Dans A, la moyenne des quatre semaines a une MAE moyenne de validation de 34,356 et la forêt 36,662 ; B corrige la coupure et donne 36,473 à la forêt ; C donne les deux références aux modèles et le Gradient Boosting descend à 32,592. Sur le trimestre réexaminé, C obtient 32,079 pour le Gradient Boosting, tandis que la moyenne des quatre semaines reste meilleure à 30,947 : la conclusion est « l'information hebdomadaire aide le modèle, mais elle ne justifie pas encore de remplacer la règle simple ».

### Où la méthode se trompe-t-elle ?

Les pointes restent difficiles : à 17:00, la MAE de la règle retenue est 81,174 sur 92 dates. Les jours fériés sont encore plus incertains : seulement trois dates sont observées et la MAE est 75,403, légèrement pire que la semaine précédente à 75,069 ; sans événements ni travaux, je ne transforme pas ce constat en explication causale.

### Que pourrait décider une équipe métier ?

Elle peut préparer des créneaux à vérifier, dimensionner une collecte ou comparer des niveaux de fréquentation attendus la veille. Elle ne peut pas déduire une audience publicitaire : il manque la visibilité, les profils, les événements, les travaux, l'inventaire des faces et un coût métier des erreurs.

## Trois éléments à ouvrir en démonstration

1. [Journée ordinaire du 21 août 2026](figures/v2/figure_01_ordinary_day.png). Phrase : « La règle retenue suit correctement la forme de cette journée, avec une MAE de 24,448 sur 24 créneaux. » Relance probable : « Est-ce un exemple choisi après avoir vu les résultats ? » Réponse : « Oui, il est défini comme la journée complète la plus proche de la MAE médiane ; la table des journées et la règle de sélection sont publiées. »

2. [Tableau A/B/C](results/v2_1/abc_scores_by_window.csv). Phrase : « C sélectionne le Gradient Boosting en validation à 32,592, mais la moyenne des quatre semaines gagne le trimestre réexaminé à 30,947 contre 32,079. » Relance probable : « Peut-on refaire les scores sans le modèle ? » Réponse : « Oui, les prédictions B/C sont exportées et les baselines sont recalculables ; la commande de contrôle V2 reste `python scripts/recalculate_scores.py`. »

3. [Journée difficile du 6 juillet 2026](figures/v2/figure_02_difficult_day.png). Phrase : « Même la règle retenue atteint 108,917 de MAE sur cette journée atypique ; la moyenne globale ne doit pas masquer ce risque. » Relance probable : « Quelle variable manque ? » Réponse : « Un journal daté des événements, travaux et incidents, ainsi qu'un flux opérationnel du capteur ; la météo future n'est pas ajoutée sans heure d'émission. »

## Trois puces de CV prêtes à copier

- Construit une prévision horaire de passages sur le compteur du Fremont Bridge avec un protocole disponible à 18:00 la veille, une normalisation des timestamps locaux en UTC et un traitement explicite des anomalies de changement d'heure.
- Comparé deux baselines explicables, une Ridge, une Random Forest et un Gradient Boosting sur trois fenêtres de validation chronologique ; avec les baselines hebdomadaires fournies aux modèles, le Gradient Boosting a obtenu la meilleure MAE moyenne de validation, 32,59 passages par heure.
- Publié les prédictions A/B/C, les coupures d'entraînement, les dates sources, les requêtes SQL/SQLite de préparation, les figures et les tests `pytest` ; sur 2 208 créneaux réexaminés, la moyenne des quatre semaines atteint une MAE de 30,95 contre 32,08 pour le Gradient Boosting enrichi.

Outils effectivement utilisés : Python, pandas, NumPy, scikit-learn, Matplotlib, requests, `holidays`, SQLite/SQL, pytest et Git. SQLite sert à matérialiser la table horaire d'audit ; il n'est pas présenté comme un moteur de production.
