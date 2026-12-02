"""Test the existing five frozen circuit fits after one second of visual preview."""
import json
import matplotlib.pyplot as plt
import numpy as np
from .goal_interruption import PAIRS, OUT as PRIOR
from .train_controller import BASE, MotorClient, client_for, live


def run():
    out = BASE/"preview"
    out.mkdir(exist_ok=True)
    client = client_for("bob-human-distance")
    assert client.spec()["reach_task"] == "talos-human-distance/1.0"
    motor = MotorClient(client)
    records = []
    for a,b in PAIRS:
        weights = json.loads((PRIOR/f"hold_{a}_{b}"/"weights.json").read_text())["Circuit"]
        results = []
        for gate in (None,3):
            conditions = []
            for seed in (0,3):
                trace, target = live(motor,"Circuit",weights,seed,gate,preview_ticks=10)
                np.testing.assert_allclose(target,[1]*10 if seed==0 else [1]*3+[4/3]*7)
                conditions.append(trace)
            results.append(conditions)
        np.testing.assert_allclose(np.array(results)[0,:,:4],np.array(results)[1,:,:4],atol=.001)
        records.append(results)
    (out/"traces.json").write_text(json.dumps(dict(pairs=PAIRS,preview_ticks=10,traces=records),indent=2))
    curves = np.array(records)
    stationary = curves[:,:,0]
    extra = curves[:,:,1]-stationary
    fig, axes = plt.subplots(1,2,figsize=(10,4),layout="constrained")
    for ax,values,title in zip(axes,[stationary,extra],["Stationary target","Extra reach caused by the jump"]):
        for i,name in enumerate(["Intact","Goal update interrupted"]):
            ax.plot(np.arange(11)*100-300,values[:,i].mean(axis=0),"o-" if i==0 else "x--",label=name)
        ax.axvspan(0,100,color="grey",alpha=.16)
        ax.set(title=title,xlabel="Time from jump or matched time (ms)",ylabel="Wrist displacement (cm)")
        ax.legend(frameon=False)
    fig.suptitle("Bob after a 1 s target preview   |   Five frozen circuit fits")
    fig.savefig(out/"preview.png",dpi=160)
    for v in [stationary,extra]:
        diff=v[:,1]-v[:,0]
        print(v[:,:,7].mean(axis=0),diff[:,7],abs(diff).max(),diff.mean(axis=0))
if __name__=="__main__":
    run()
