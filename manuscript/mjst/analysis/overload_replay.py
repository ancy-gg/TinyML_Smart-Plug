# Replays the Apr 16 overload recordings (Firebase ml_logs/sess_<id>, downloaded read-only as ol_<id>.json in the working folder)
# through the 60 s continuous timer (v7.7.6) and the score rule described in the paper (v7.7.7+).
import json,io,pandas as pd,numpy as np,glob,sys
def load(f):
    j=json.load(open(f)); chunks=sorted(j.values(),key=lambda c:c["chunk_seq"]); hdr=None; rows=[]
    for c in chunks:
        L=c["csv"].strip().split("\n")
        if L[0].startswith("abs_irms"): hdr=L[0]; L=L[1:]
        rows+=L
    return pd.read_csv(io.StringIO(hdr+"\n"+"\n".join(rows))).sort_values("uptime_ms").reset_index(drop=True)
def score_sim(t_ms,i,trip_a=14.5,clr=14.1,step=10000,trip=6):
    avg=None; last=None; high=False; since=None; score=0
    for t,x in zip(t_ms,i):
        if avg is None: avg=x; last=t
        else:
            dt=min(t-last,250); avg+= (x-avg)*min(max(dt/1000,0),1); last=t
        hn = (avg>=trip_a) if not high else not (avg<=clr)
        if since is None or hn!=high: since=t; high=hn
        else:
            el=t-since
            if el>=step:
                s=el//step; score=min(max(score+(s if high else -s),0),6); since+=s*step
        if score>=trip: return t
    return None
def timer_sim(t_ms,i,trip_a=14.5,need=60000):
    since=None
    for t,x in zip(t_ms,i):
        if x>=trip_a:
            if since is None: since=t
            if t-since>=need: return t
        else: since=None
    return None
for f in sorted(glob.glob("ol_*.json")):
    df=load(f); t=df.uptime_ms.values.astype(float); i=df.i_rms.values
    on=i>1.0; t0=t[on][0]
    loaded=df[on]
    # find relay trip: last time current >1 A then drop to ~0 while session continues
    s=score_sim(t,i); tm=timer_sim(t,i)
    first145=t[i>=14.5][0] if (i>=14.5).any() else None
    print(f"{f[3:16]} loaded: mean={loaded.i_rms.mean():.2f} peak={i.max():.2f} V={loaded.v_rms.mean():.1f} load_on_s={(t[on][-1]-t0)/1000:.1f}  timer60_trip={((tm-t0)/1000 if tm else None)}  score_trip={((s-t0)/1000 if s else None)}  first>=14.5 at {((first145-t0)/1000 if first145 else None)}")
