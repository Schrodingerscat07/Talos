"""Train with the prepared goal and score the same held-out pairs as the frozen baseline."""
import json
import numpy as np
import matplotlib.pyplot as plt
from .goal_interruption import PAIRS
from .train_controller import BASE, LABELS, fit, human_rows, live, client_for, MotorClient

OUT = BASE/"preview_trained"


def run(output=OUT, trainer=fit, report=None):
    output.mkdir(exist_ok=True)
    records = []
    for pair in PAIRS:
        folder = output/f"hold_{pair[0]}_{pair[1]}"
        folder.mkdir(exist_ok=True)
        weights = trainer(sorted(set(range(1,11))-set(pair)),folder,10,["Circuit"])["Circuit"]
        client = client_for("bob-human-distance")
        assert client.spec()["reach_task"] == "talos-human-distance/1.0"
        motor = MotorClient(client)
        trials = []
        for gate in (None,3):
            conditions = []
            for seed in (0,3):
                trace, target = live(motor,"Circuit",weights,seed,gate,preview_ticks=10)
                np.testing.assert_allclose(target,[1]*10 if seed==0 else [1]*3+[4/3]*7)
                conditions.append(trace)
            trials.append(conditions)
        np.testing.assert_allclose(np.array(trials)[0,:,:4],np.array(trials)[1,:,:4],atol=.001)
        (folder/"traces.json").write_text(json.dumps(trials))
        records.append(trials)
        print("Verified pair",pair,flush=True)
    (report or summarize)(np.array(records))


def summarize(records):
    prior = json.loads((BASE/"preview"/"traces.json").read_text())
    assert prior["pairs"] == [list(p) for p in PAIRS]
    old = np.array(prior["traces"])
    old_extra = old[:,0,1]-old[:,0,0]
    extra = records[:,:,1]-records[:,:,0]
    human = np.array([np.diff(human_rows(list(p),[LABELS[0],LABELS[3]]).mean(axis=0),axis=0)[0] for p in PAIRS])
    scores = {}
    for name,v in [("human",human),("old",old_extra),("trained",extra[:,0]),("interrupted",extra[:,1])]:
        scores[name] = dict(checkpoint=v[:,7].tolist(),rmse=np.sqrt(np.mean((v[:,3:]-human[:,3:])**2,axis=1)).tolist())
    stationary_change = records[:,1,0]-records[:,0,0]
    scores["static_change_400"] = stationary_change[:,7].tolist()
    scores["static_max_abs"] = abs(stationary_change).max()
    (OUT/"scores.json").write_text(json.dumps(scores,indent=2))
    fig,axes = plt.subplots(1,2,figsize=(11,4.5),layout="constrained")
    lines = [[("Human",human),("Previous weights",old_extra),("Preview-trained",extra[:,0]),("Preview-trained, interrupted",extra[:,1])],
             [("Preview-trained",records[:,0,0]),("Preview-trained, interrupted",records[:,1,0])]]
    colors = {"Human":"#25283a","Previous weights":"#997137","Preview-trained":"#117665","Preview-trained, interrupted":"#aa4583"}
    for ax,series in zip(axes,lines):
        for name,curves in series:
            ax.plot(np.arange(11)*100-300,curves.mean(axis=0),"x--" if "interrupted" in name else "o-",ms=4,label=name,color=colors[name])
        ax.axvspan(0,100,color="grey",alpha=.14)
        ax.set_xlabel("Time from jump or matched time (ms)")
        ax.legend(frameon=False,fontsize=8)
    axes[0].set(title="Correction on the withheld 300 ms jump",ylabel="Jump minus stationary displacement (cm)")
    axes[1].set(title="Ordinary reach with a stationary target",ylabel="Wrist displacement (cm)")
    fig.savefig(OUT/"comparison.png",dpi=160)
    print(scores)


if __name__=="__main__":
    run()
