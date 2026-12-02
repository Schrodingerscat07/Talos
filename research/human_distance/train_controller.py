"""Fit two causal wrist controllers and evaluate actual rendered Bob rollouts."""
import argparse
import csv
import io
import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from PIL import Image
from scipy.optimize import least_squares

from erl.manage import client_for
from erl.motor import MotorClient
from erl.recorder import checked_png
from talos_brain.right_reaches import AXES, S, E, W, NAMES, rotate
from talos_brain.visual_reach import find_target

BASE = Path("runs/human_distance")
OUT = BASE / "first_controller"
LABELS = ["M_M", "M_MtoF_100", "M_MtoF_200", "M_MtoF_300"]
KINDS = ["Circuit", "Generic"]


def controller(kind, p, state, target, wrist):
    # Inputs and outputs are in units of 30 cm. A command is a step displacement.
    a, b = state
    if kind == "Circuit":
        # Parietal goal filtering and prediction corrected by measured wrist feedback.
        goal = a + p[0] * (target - a)
        estimate = b + p[1] * (wrist - b)
        command = p[2] * (goal - estimate) + p[3] * (goal - a) + p[4] * (wrist - b) + p[5]
        command = np.clip(command, -.3, .3)
        return command, (goal, estimate + command)
    # Two recurrent units, shared weights across time, same six fitted scalars.
    a, b = np.tanh([p[0]*a + p[1]*target + p[2]*wrist,
                    p[3]*b + p[4]*a + p[5]*wrist])
    return np.clip(b, -.3, .3), (a, b)


def rollout(kind, weights, delay, preview_ticks=0):
    wrist, state = 0., (0., 0.)
    if preview_ticks:
        assert kind == "Circuit"
        state = (1 - (1 - weights[0])**preview_ticks, 0.)
    trace = [wrist]
    for tick in range(10):
        target = 1 + float(tick >= delay)/3
        delta, state = controller(kind, weights, state, target, wrist)
        wrist += delta
        trace.append(wrist * 30)
    return trace


def human_rows(people, labels):
    data = np.empty((len(people), len(labels), 11))
    data.fill(np.nan)
    for row in csv.DictReader((BASE/"participant_means.csv").open()):
        pid, label, ms = int(row["participant"]), row["condition"], int(row["ms_from_onset"])
        if pid in people and label in labels and ms % 100 == 0:
            data[people.index(pid), labels.index(label), ms//100] = float(row["mean_wrist_cm"])
    assert np.isfinite(data).all()
    return data


def fit(people=tuple(range(1, 9)), output=OUT, preview_ticks=0, kinds=KINDS):
    train = human_rows(list(people), LABELS[:3]).mean(axis=0)
    models = {}
    for kind in kinds:
        def residual(weights):
            curves = np.array([rollout(kind, weights, d, preview_ticks) for d in [99,1,2]])
            error = curves - train
            return np.r_[error.ravel(), (error[1:]-error[0]).ravel()]
        best = None
        for seed in [11,22,33]:
            start = np.random.default_rng(seed).uniform(.05,.8,6)
            bounds = ([0,0,-3,-3,-3,-3],[1,1,3,3,3,3]) if kind=="Circuit" else (-3,3)
            result = least_squares(residual,start,bounds=bounds,max_nfev=500)
            if best is None or result.cost < best.cost:
                best = result
        models[kind] = best.x.tolist()
    (output/"weights.json").write_text(json.dumps(models,indent=2))
    return models


def wrist_position(q):
    return S + rotate(q[:3], AXES[:3], E-S + rotate(q[3:5], AXES[3:5], W-E))


def observe(trans, target_only=False):
    obs = trans["observation"]
    angles = obs["proprioception"]["joints"]["angle_deg"]
    with Image.open(io.BytesIO(checked_png(obs["rgb"]))) as image:
        rgb = image.convert("RGB")
        pixel = find_target(rgb)
        if target_only:
            r, g, b = np.asarray(rgb, dtype=np.int16).transpose(2, 0, 1)
            keep = (r > 60) & (b > 60) & (r > g*1.6+12) & (b > g*1.6+12)
            masked = Image.fromarray(np.where(keep[:,:,None], np.asarray(rgb), 0).astype(np.uint8))
            detected = find_target(masked)
            assert detected is not None
            np.testing.assert_array_equal(detected, pixel)
            pixel = detected
    return np.array([angles[n] for n in NAMES]), pixel


def live(motor, kind, weights, seed, freeze_tick=None, preview_ticks=0, hide_ticks=(), remove_copy_ticks=(), predictions=None):
    trans = motor.reset(seed=seed)
    q, first_pixel = observe(trans)
    assert first_pixel is not None
    channels = {c["name"]:c for c in motor.mapping["channels"]}
    lo,hi = [np.array([channels[n][field] for n in NAMES]) for field in ["min_deg","limit_deg"]]
    def step(q):
        return motor.step(dict(zip(NAMES,np.clip(q,lo,hi).tolist())))
    prepared_goal = 0.
    for _ in range(preview_ticks):
        trans = step(q)
        sensed, pixel = observe(trans)
        np.testing.assert_allclose(sensed, q, atol=.01)
        assert pixel is not None and abs(pixel[1] - first_pixel[1]) < 5
        # The near image class corresponds to one 30 cm unit in this fixture.
        prepared_goal += weights[0] * (1. - prepared_goal)
    q[0] += 1
    trans = step(q)
    q, _ = observe(trans)
    origin = wrist_position(q)
    def marker(t):
        return np.array(t["privileged"]["motor"]["landmarks_actor_cm"]["hand_r"])
    actual = marker(trans)
    state, target = (prepared_goal,0.), 1.
    trace, inputs = [0.], []
    for tick in range(10):
        q, pixel = observe(trans, tick in hide_ticks)
        if pixel is not None and pixel[1] < first_pixel[1]-5:
            target = 4/3
        inputs.append(target)
        wrist = wrist_position(q)
        effective_target = state[0] if tick == freeze_tick else target
        delta,state = controller(kind, weights,state,effective_target,np.linalg.norm((wrist-origin)[:2])/30)
        if tick in remove_copy_ticks:
            state = (state[0], state[1] - delta)
        desired = wrist.copy()
        desired[0] += delta*30
        # Common inverse kinematics maps outward wrist commands to both arm joints.
        def error(pair):
            goal = q.copy()
            goal[[0,3]] = pair
            return np.r_[wrist_position(goal)-desired,.002*(pair-q[[0,3]])]
        previous = q.copy()
        q[[0,3]] = least_squares(error,np.clip(q,lo,hi)[[0,3]],bounds=(lo[[0,3]],hi[[0,3]])).x
        limits = .099 * np.array([channels[n]["rate_deg_s"] for n in NAMES])
        trans = step(np.clip(q,previous-limits,previous+limits))
        trace.append(float(np.linalg.norm((marker(trans)-actual)[:2])))
        if predictions is not None:
            predictions.append(float(state[1]*30 - trace[-1]))
    return trace, inputs


def evaluate(instance, models):
    client = client_for(instance)
    assert client.spec()["reach_task"]=="talos-human-distance/1.0"
    motor = MotorClient(client)
    curves = {}
    for kind in KINDS:
        curves[kind] = [live(motor,kind,models[kind],s) for s in [0,3]]
    (OUT/"rollouts.json").write_text(json.dumps(curves,indent=2))
    humans = human_rows([9,10],[LABELS[0],LABELS[3]])
    human_diff = humans[:,1]-humans[:,0]
    reference = human_diff.mean(axis=0)
    ms = np.arange(11)*100-300
    fig, axes = plt.subplots(1,2,figsize=(11,4.4),layout="constrained")
    axes[0].plot(ms,humans[:,1].mean(axis=0),"o-",label="Human mean",color="#232634")
    axes[1].plot(ms,reference,"o-",label="Human mean",color="#232634")
    for line in human_diff:
        axes[1].plot(ms,line,color="grey",alpha=.4,lw=1)
    scores = {"Human":{"extra_at_400_cm":reference[7]}}
    for kind in KINDS:
        static, jump = curves[kind]
        diff = np.subtract(jump[0],static[0])
        axes[0].plot(ms,jump[0],"o--",label=kind)
        axes[1].plot(ms,diff,"o--",label=kind)
        scores[kind] = dict(extra_at_400_cm=diff[7],post_jump_rmse_cm=np.sqrt(np.mean((diff[3:]-reference[3:])**2)),
                            visual_jump_ticks=[i for i,t in enumerate(jump[1]) if t>1][:1])
    for ax,label in zip(axes,["Wrist displacement (cm)","Extra displacement vs. stationary (cm)"]):
        ax.axvline(0,ls=":",color="grey")
        ax.set(xlabel="Time from scheduled jump (ms)",ylabel=label)
        ax.legend(frameon=False)
    fig.suptitle("Unseen 300 ms jump   |   Bob and held-out participants 9–10")
    fig.savefig(OUT/"comparison.png",dpi=160)
    (OUT/"scores.json").write_text(json.dumps(scores,indent=2))
    print(scores)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--instance",default="bob-human-distance")
    args=parser.parse_args()
    OUT.mkdir(exist_ok=True)
    evaluate(args.instance,fit())


