A = published V2; B = corrected training cutoff with V2 features; C = corrected cutoff plus weekly baseline features. B and C use identical training and evaluation rows in each window.
The V2.1 controlled predictions are in predictions_bc.csv.gz. The immutable A predictions remain in ../v2/predictions_final.csv.gz. Recalculate B/C scores with: python scripts/recalculate_scores.py --version v21
