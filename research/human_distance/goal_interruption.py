"""Five fixed held-out pairs, a one-tick goal freeze, and a time-matched stationary control."""
import json
import numpy as np
import matplotlib.pyplot as plt
from .train_controller import BASE, LABELS, KINDS, fit, human_rows, live, MotorClient, client_for

OUT = BASE / "goal_interruption"
PAIRS = [(i, i+1) for i in range(1, 11, 2)]


def run():
    OUT.mkdir(exist_ok=True)
    records = []
    for pair in PAIRS:
        folder = OUT / f"hold_{pair[0]}_{pair[1]}"
        folder.mkdir(exist_ok=True)
        training = sorted(set(range(1,11))-set(pair))
        models = fit(training, folder)
        client = client_for("bob-human-distance")
        assert client.spec()["reach_task"] == "talos-human-distance/1.0"
        motor = MotorClient(client)
        curves = {}
        for label, kind, freeze in [("Intact","Circuit",None),("Generic","Generic",None),
                                    ("Interrupted","Circuit",3)]:
            curves[label] = []
            for seed in (0,3):
                trace, inputs = live(motor,kind,models[kind],seed,freeze)
                expected = [1.]*10 if seed==0 else [1.]*3+[4/3]*7
                np.testing.assert_allclose(inputs,expected)
                curves[label].append(trace)
        human = human_rows(list(pair),[LABELS[0],LABELS[3]])
        curves["Human"] = human.mean(axis=0).tolist()
        for condition in range(2):
            np.testing.assert_allclose(curves["Intact"][condition][:4],
                                       curves["Interrupted"][condition][:4],atol=.001)
        record = dict(held_out=pair,training=training,curves=curves)
        (folder/"traces.json").write_text(json.dumps(record,indent=2))
        records.append(record)
        print("Verified held-out pair",pair,flush=True)
    summarize(records)


def summarize(records):
    ms = np.arange(11)*100-300
    names = ["Human","Intact","Generic","Interrupted"]
    curves = {name:np.array([r["curves"][name] for r in records]) for name in names}
    correction = {name:arr[:,1]-arr[:,0] for name,arr in curves.items()}
    scores = {}
    for name in names:
        err = correction[name]-correction["Human"]
        scores[name] = dict(extra_400=correction[name][:,7].mean(),
                            rmse_per_pair=np.sqrt(np.mean(err[:,3:]**2,axis=1)).tolist())
    for name, contrast in [("stationary",curves["Interrupted"][:,0]-curves["Intact"][:,0]),
                           ("jump",curves["Interrupted"][:,1]-curves["Intact"][:,1]),
                           ("correction",correction["Interrupted"]-correction["Intact"])]:
        scores[name] = dict(change_400=contrast[:,7].tolist(),mean_change=contrast.mean(axis=0).tolist())
    (OUT/"scores.json").write_text(json.dumps(scores,indent=2))
    fig,axes=plt.subplots(1,3,figsize=(14,4.5),layout="constrained")
    colors=dict(Human="#25293b",Intact="#157768",Generic="#9b6825",Interrupted="#984583")
    for ax, values, keys, title in [
        (axes[0],correction,names[:3],"A   Held-out correction"),
        (axes[1],correction,["Intact","Interrupted"],"B   Response to the jump"),
        (axes[2],{k:v[:,0] for k,v in curves.items()},["Intact","Interrupted"],"C   Stationary target")]:
        for k in keys:
            ax.plot(ms,values[k].mean(axis=0),marker="o",ms=3,label=k,color=colors[k],
                    linestyle="--" if k=="Interrupted" else "-")
        if ax!=axes[0]:
            ax.axvspan(0,100,color="grey",alpha=.15)
        ax.axvline(0,color="gray",lw=.8)
        ax.set(title=title,xlabel="Time from jump or matched time (ms)",
               ylabel="Wrist displacement (cm)" if ax==axes[2] else "Jump minus stationary (cm)")
        ax.legend(frameon=False)
    fig.suptitle("Right-hand reach after a 300 ms target jump  |  Means across five held-out pairs")
    fig.savefig(OUT/"goal_interruption.png",dpi=160)
    print(json.dumps(scores,indent=2))


if __name__=="__main__":
    run()
