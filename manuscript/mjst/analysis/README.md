# Frame-level check of the deployed arc model

`header_forest.py` re-implements the firmware's `arc_rf_predict()` from the generated
header, so the forest that actually runs in v7.8.2 (`include/TinyMLTreeEnsemble_RF.h`,
280 trees, 13 inputs) can be scored offline. No joblib or training report exists for it.

`eval_deployed.py <repo> <arc_training.csv> <header> [none|soft_positive]` loads the data with
the trainer's own `load_clean_dataset`, rebuilds the seed-42 trial-grouped split with
`make_group_splits`, and applies the per-family thresholds. It scores the RF alone, not the
firmware's extra rule gates or leaky scores.

The dataset the deployed model was trained on is the one at commit 1980235 (717 arc-labelled
rows). Extract it with:

    git show 1980235:tinyml/data/gen0/arc_training.csv > arc_1980235.csv

Requires scikit-learn 1.8.0, pandas, numpy.

`event_eval.py` (run from the folder holding `arc_1980235.csv`) scores whole arc episodes on
the exact held-out captures of that split: an episode counts as detected if any frame within
five frames of the mark is flagged. It also counts flagged frames in the arc-free held-out
references. Result on the Apr 15 labels: 9 of 9 episodes, 6 of 3,556 arc-free frames flagged.
