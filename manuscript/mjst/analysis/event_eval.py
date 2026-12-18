import sys, numpy as np, pandas as pd
repo="C:/Drive/Projects/TinyML_Smart-Plug"; sys.path.insert(0, repo+"/tinyml/trainer")
import tinyml_common as tc
sys.path.insert(0, __import__("os").path.dirname(__file__))
from header_forest import HeaderForest
hf=HeaderForest(repo+"/include/TinyMLTreeEnsemble_RF.h"); feats=hf.feature_order
tol={"mode":"none","pre_rows":1,"post_rows":3,"soft_neighbor_weight":0.3,"expanded_neighbor_weight":0.7,"hard_negative_ring":2}
m,X,y,g,w=tc.load_clean_dataset("arc_1980235.csv",include_invalid=False,feature_names=feats,arc_tolerance=tol)
sp=tc.make_group_splits(X,y,g); test_groups=set(g.iloc[sp["test_idx"]]); print("test groups",sorted(test_groups))
for name,csv in [("apr15 labels","arc_1980235.csv"),("apr20 labels",repo+"/tinyml/data/gen0/arc_training.csv")]:
    d=pd.read_csv(csv,low_memory=False)
    d=d[(d.feat_valid==1)&(d.current_valid==1)] if "current_valid" in d else d[d.feat_valid==1]
    p=hf.predict_proba(d[feats].to_numpy())
    oh=d[feats[6:12]].to_numpy(); fam=np.where(oh.max(1)>0.5,oh.argmax(1),-1); c=d["context_family_confidence"].to_numpy()
    thr=np.array([hf.family_thr[f] if f>=0 and cc>=hf.conf_min else hf.thr_unknown for f,cc in zip(fam,c)])
    d=d.assign(pred=(p>=thr).astype(int))
    grp_key = d["trial_id"].isin(test_groups)
    for scope,dd in [("held-out trials",d[grp_key]),("all trials",d)]:
        ev=fa=nf=fpf=0; tolf=5
        for sid,s in dd.groupby("session_id"):
            yy=s.label_arc.to_numpy(); pp=s.pred.to_numpy()
            if yy.sum()>0:
                # event = run of labelled frames; detected if any pred within +-tolf frames
                idx=np.where(yy==1)[0]; runs=np.split(idx,np.where(np.diff(idx)>tolf)[0]+1)
                for r in runs:
                    nf+=1; lo,hi=max(0,r[0]-tolf),min(len(pp),r[-1]+tolf+1); ev+=int(pp[lo:hi].any())
                far=pp.copy(); 
                for r in runs: far[max(0,r[0]-tolf):r[-1]+tolf+1]=0
                fpf+=int(far.sum())
            else:
                fa+=int(pp.sum())
        nn=dd[dd.groupby("session_id").label_arc.transform("sum")==0]
        print(f"{name} | {scope}: arc events {ev}/{nf} detected; flagged frames in arc-free sessions {fa}/{len(nn)}; flagged frames >5 frames from any arc mark in arc sessions {fpf}")
