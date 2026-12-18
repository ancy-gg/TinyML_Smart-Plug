import sys, json, numpy as np, pandas as pd
repo = sys.argv[1]; csv = sys.argv[2]; header = sys.argv[3]
sys.path.insert(0, repo + "/tinyml/trainer")
import tinyml_common as tc
from header_forest import HeaderForest
from sklearn.metrics import confusion_matrix, average_precision_score, roc_auc_score
hf = HeaderForest(header)
feats = hf.feature_order
print("trees", hf.n, "features", feats)
tol = {"mode":sys.argv[4] if len(sys.argv)>4 else "soft_positive","pre_rows":1,"post_rows":3,"soft_neighbor_weight":0.30,"expanded_neighbor_weight":0.70,"hard_negative_ring":2}
df_meta, X, y, groups, w = tc.load_clean_dataset(csv, include_invalid=False, feature_names=feats, arc_tolerance=tol)
print("rows", len(X), "pos", int(y.sum()), "groups", groups.nunique())
sp = tc.make_group_splits(X, y, groups)
tr_full = sp["train_full_idx"]; te = sp["test_idx"]
p = hf.predict_proba(X[feats].to_numpy())
fam_cols = feats[6:12]; conf = X["context_family_confidence"].to_numpy()
oh = X[fam_cols].to_numpy(); fam = np.where(oh.max(1) > 0.5, oh.argmax(1), -1)
thr = np.array([hf.family_thr[f] if (f >= 0 and c >= hf.conf_min) else hf.thr_unknown for f, c in zip(fam, conf)])
def rep(name, idx):
    yt = y.to_numpy()[idx]; pp = p[idx]; pr = (pp >= thr[idx]).astype(int)
    tn, fp, fn, tp = confusion_matrix(yt, pr, labels=[0,1]).ravel()
    rec = tp/(tp+fn) if tp+fn else float('nan'); prec = tp/(tp+fp) if tp+fp else float('nan')
    f1 = 2*prec*rec/(prec+rec) if prec+rec else 0
    ap = average_precision_score(yt, pp) if yt.sum() else float('nan'); auc = roc_auc_score(yt, pp) if 0<yt.sum()<len(yt) else float('nan')
    print(f"{name}: n={len(idx)} pos={int(yt.sum())} tp={tp} fn={fn} fp={fp} tn={tn} recall={rec:.4f} precision={prec:.4f} f1={f1:.4f} fpr={fp/(fp+tn):.5f} AP={ap:.4f} AUC={auc:.4f}")
rep("train_full", tr_full); rep("test", te); rep("all", np.arange(len(X)))
