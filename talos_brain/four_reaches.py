"""Isolated joint cues during repeated reaches to the same stationary sphere."""
import argparse
import json
from pathlib import Path

import numpy as np
from scipy.spatial.transform import Rotation

from .palm_reach import ELBOW, WRIST
from .visual_reach import (DRIVEN, NEUTRAL_HAND, ROTATION_AXES, SHOULDER, ReachController,
                           prepare_run, save_frame, save_replay)

# Axes in Bob's frame from the neutral pose in the calibrated arm sweep.
MOVES = {
    'shoulder_twist': (20., [-.01527660, -.29803794, -.95443177], SHOULDER),
    'elbow_bend': (15., [.63671304, -.73889010, .22054009], ELBOW),
    'wrist_bend': (25., [.95273059, .18612947, .24012547], WRIST),
    'wrist_radial': (15., [.14684786, -.97402619, .17236210], WRIST),
}


def position(angles, name, angle):
    _, axis, pivot = MOVES[name]
    rot = angles @ ROTATION_AXES
    reach = NEUTRAL_HAND
    extra = np.asarray(axis) * angle
    if name == 'shoulder_twist':
        rot = rot + extra
    else:
        distal = SHOULDER + reach - pivot
        reach = pivot - SHOULDER + Rotation.from_rotvec(np.radians(extra)).apply(distal)
    return SHOULDER + Rotation.from_rotvec(np.radians(rot)).apply(reach)


def run(instance):
    _, motor, folder, provenance = prepare_run(instance, Path('runs/four_reaches'),
        'talos-left-hand-reach/1.0', 'scripted_isolated_reach')
    results = {}
    common_target = None
    with (folder/'frames.jsonl').open('x') as log:
        for name, (cue, _, _) in MOVES.items():
            policy = ReachController(motor.mapping['channels'])
            trans = motor.reset(seed=1)
            frames = []
            cmd = None
            for step in range(21):
                row = save_frame(folder, name, trans, cmd)
                measured = row['proprioception']['joints']['angle_deg']
                row['measured_deg'] = measured[name]
                if common_target is None:
                    common_target = row['target_cm']
                assert common_target is not None and row['target_cm'] == common_target
                frames.append(row)
                log.write(json.dumps(row)+'\n')
                if step == 20:
                    break
                cmd = policy.act(trans['observation'])
                if policy.goal is None:
                    raise ValueError('No visible target')
                angles = np.array([measured[n] for n in DRIVEN])
                hand = position(angles, name, measured[name])
                jac = np.column_stack([(position(angles+d, name, measured[name])-hand)/.1 for d in .1*np.eye(2)])
                delta = np.linalg.lstsq(jac, policy.goal-hand, rcond=None)[0]
                cmd.update(zip(DRIVEN, np.clip(angles+np.clip(delta,-8,8), *policy.limits.T).tolist()))
                cmd[name] = measured[name]+float(np.clip(cue-measured[name],-6,6))
                trans = motor.step(cmd)
            held = frames[-3:]
            quiet = max(abs(v) for row in frames for n,v in row['proprioception']['joints']['angle_deg'].items()
                        if n not in (*DRIVEN,name))
            passed = (frames[0]['distance_cm'] > 3 and quiet < .1 and
                      all(r['distance_cm'] <= 3 and abs(r['measured_deg']-cue)<.1 for r in held))
            results[name] = dict(passed=passed, cue_deg=cue, measured_deg=held[-1]['measured_deg'],
                                 distance_cm=held[-1]['distance_cm'], other_axis_motion_deg=quiet)
            save_replay(folder,name,frames)
    report = dict(results=results,target_cm=common_target,provenance=provenance,learning=False)
    (folder/'results.json').write_text(json.dumps(report,indent=2))
    print(folder, json.dumps(results,indent=2))
    return all(r['passed'] for r in results.values())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--instance', required=True)
    raise SystemExit(0 if run(parser.parse_args().instance) else 1)
