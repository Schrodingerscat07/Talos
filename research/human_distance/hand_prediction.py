"""Factorial visual hand masking and command-copy ablation in five frozen fits."""
import json
import numpy as np
import matplotlib.pyplot as plt
from .train_controller import BASE, live, client_for, MotorClient
from .goal_interruption import PAIRS

OUT = BASE/"hand_prediction"
GAP = (3,4,5)


def run():
    OUT.mkdir(exist_ok=True)
    motor = MotorClient(client_for("bob-human-distance"))
    fits = []
    for a,b in PAIRS:
        weights = json.loads((BASE/"curve_trained"/f"hold_{a}_{b}"/"weights.json").read_text())["Circuit"]
        rows = []
        for seed in (0,3):
            for hide in (False,True):
                for remove in (False,True):
                    errors = []
                    wrist, target = live(motor,"Circuit",weights,seed,preview_ticks=10,
                        hide_ticks=GAP if hide else (),remove_copy_ticks=GAP if remove else (),predictions=errors)
                    np.testing.assert_allclose(target,[1]*10 if seed==0 else [1]*3+[4/3]*7)
                    rows.append([wrist,[0]+errors])
        fits.append(rows)
        (OUT/f"pair_{a}_{b}.json").write_text(json.dumps(rows))
        print("Verified",a,b,flush=True)
    data = np.array(fits).reshape(5,2,2,2,2,11)
    visibility = abs(data[:,:,0]-data[:,:,1]).max()
    diff = data[:,:,1,1,0]-data[:,:,1,0,0]
    np.testing.assert_allclose(diff[:,:,:4],0,atol=.001)
    print("visibility max",visibility,"end gap reach difference",diff[:,:,6].tolist(),
          "absolute prior error gap",np.abs(data[:,:,1,:,1,4:7]).mean(axis=(0,3)).tolist(),flush=True)
    fig,axes=plt.subplots(1,3,figsize=(14,4.5),layout="constrained")
    x=np.arange(11)*100
    for j,title in enumerate(["Stationary target","Target jumps at 300 ms"]):
        for pair,curve in zip(PAIRS,diff[:,j]):
            axes[j].plot(x,curve,label=f"{pair[0]}–{pair[1]}")
        axes[j].set(title=title,ylabel="Wrist change without command copy (cm)")
    for i,label in enumerate(["Copy available","Copy removed"]):
        axes[2].plot(x[1:],abs(data[:,1,1,i,1,1:]).mean(axis=0),label=label)
    axes[2].set(title="Wrist prediction on jump trials",ylabel="Mean absolute prediction error (cm)")
    for ax in axes:
        ax.axvspan(300,600,color="gray",alpha=.15)
        ax.set_xlabel("Time from reach onset (ms)")
        ax.legend(frameon=False,fontsize=8)
    fig.savefig(OUT/"reach.png",dpi=160)


if __name__=="__main__":
    run()
