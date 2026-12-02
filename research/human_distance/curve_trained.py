"""Correction shape and timing experiment, evaluated at Bob's 100 ms resolution."""
import json
import numpy as np
import matplotlib.pyplot as plt
from scipy.optimize import least_squares
from . import preview_trained as baseline
from .train_controller import BASE, LABELS, human_rows, rollout
from .goal_interruption import PAIRS

OUT = BASE/"curve_trained"
MS = np.arange(11)*100-300


def fit_curve(people, folder, preview_ticks, kinds):
    human = human_rows(people,LABELS[:3]).mean(axis=0)
    def residual(p):
        curves = np.array([rollout("Circuit",p,d,preview_ticks) for d in (99,1,2)])
        err = curves-human
        pieces = [.5*err[0]]
        for i in (1,2):
            difference = (err[i]-err[0])[i:]
            pieces.extend([difference,2*np.diff(difference)])
        return np.concatenate(pieces)
    old = json.loads((baseline.OUT/folder.name/"weights.json").read_text())["Circuit"]
    starts = [old]+[np.random.default_rng(seed).uniform(.05,.8,6) for seed in (11,22,33)]
    fits = [least_squares(residual,start,bounds=([0,0,-3,-3,-3,-3],[1,1,3,3,3,3]),max_nfev=500) for start in starts]
    model = {"Circuit":min(fits,key=lambda r:r.cost).x.tolist()}
    (folder/"weights.json").write_text(json.dumps(model))
    return model


def halfway(curve):
    # Descriptive rise timing on the recorded grid, independent of overall amplitude.
    after = curve[3:] - curve[3]
    assert after[-1]>0
    return int(np.flatnonzero(after >= .5*after[-1])[0]*100)


def report(records):
    old = np.array([json.loads((baseline.OUT/f"hold_{a}_{b}"/"traces.json").read_text()) for a,b in PAIRS])
    human = np.array([np.diff(human_rows(list(pair),[LABELS[0],LABELS[3]]).mean(axis=0),axis=0)[0] for pair in PAIRS])
    def correction(arr):
        return arr[:,:,1]-arr[:,:,0]
    data = {"Human":human,"Previous":correction(old)[:,0],"Whole curve":correction(records)[:,0],"Interrupted":correction(records)[:,1]}
    scores = {}
    for name,v in data.items():
        scores[name] = dict(rmse=np.sqrt(np.mean((v[:,3:]-human[:,3:])**2,axis=1)).tolist(),
                            half_ms=[halfway(c) for c in v],extra400=v[:,7].tolist())
    static = records[:,1,0]-records[:,0,0]
    scores["static_max_abs_cm"] = abs(static).max(axis=1).tolist()
    (OUT/"scores.json").write_text(json.dumps(scores,indent=2))
    fig,axes=plt.subplots(1,3,figsize=(14,4.4),layout="constrained")
    for name,v in data.items():
        axes[0].plot(MS,v.mean(axis=0),"o-",ms=3,label=name)
    axes[0].set(title="Held-out 300 ms jump",xlabel="Time from jump (ms)",ylabel="Extra wrist displacement (cm)")
    for name in ("Human","Previous","Whole curve"):
        axes[1].plot(range(5),scores[name]["half_ms"],"o--" if name=="Human" else "x-",label=name)
    axes[1].set(title="Time to half the observed rise",ylabel="Time from jump (ms)",xlabel="Held-out participants",xticks=range(5),xticklabels=[f"{a}–{b}" for a,b in PAIRS])
    for pair,c in zip(PAIRS,static):
        axes[2].plot(MS,c,label=f"{pair[0]}–{pair[1]}")
    axes[2].set(title="Interruption on stationary reaches",xlabel="Time from matched event (ms)",ylabel="Interrupted minus intact wrist travel (cm)")
    for ax in [axes[0],axes[2]]:
        ax.axvspan(0,100,color="grey",alpha=.12)
    for ax in axes: ax.legend(frameon=False,fontsize=8)
    fig.savefig(OUT/"comparison.png",dpi=160)
    print(json.dumps(scores))


if __name__=="__main__":
    baseline.run(OUT,fit_curve,report)
