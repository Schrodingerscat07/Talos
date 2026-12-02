"""Right-arm reaches with four independent cues and a room-fixed visual target."""
import argparse
from datetime import datetime, timezone
import io
import hashlib
import json
from pathlib import Path
from shutil import copyfile
import uuid

import numpy as np
from PIL import Image
from scipy.optimize import least_squares, brentq
from scipy.spatial.transform import Rotation

from erl.cli import runtime_provenance
from erl.arm_review import signed_turn
from erl.config import ROOT
from erl.manage import client_for
from erl.motor import MotorClient
from erl.recorder import checked_png
from .visual_reach import EYE, find_target, save_frame, save_replay

NAMES = tuple('right_'+n for n in ('shoulder_forward','shoulder_out','shoulder_twist',
                                    'elbow_bend','forearm_turn','wrist_bend','wrist_radial'))
CUES = {1:12., 2:20., 4:35., 6:15.}
WORLD_TARGET = np.array([64.,-23.,115.])
CAL = json.loads((ROOT/'configs/bob_right_arm_calibration.json').read_text())
AXES = np.array(CAL['axes'])
S, E, W, K = np.array(CAL['points'])


def rotate(angles, axes, point):
    return Rotation.from_rotvec(np.deg2rad(angles @ axes)).apply(point)


def position(q):
    hand = rotate(q[5:], AXES[5:], K-W)
    forearm = rotate(q[3:5], AXES[3:5], W-E+hand)
    return S + rotate(q[:3], AXES[:3], E-S+forearm)


def stance(profile):
    q = np.array([0.,12.,0.,15.,0.,0.,0.])
    def height(angle):
        q[0] = angle
        return position(q)[2]-26.
    q[0] = brentq(height, 0, 65)
    profile['world']['spawn_cm'] = (WORLD_TARGET-position(q)).round(5).tolist()
    profile['id'] = 'bob_right_arm_reach'
    return profile


def goal_from_eye(obs):
    with Image.open(io.BytesIO(checked_png(obs['rgb']))) as eye:
        pixel = find_target(eye.convert('RGB'))
    if pixel is None:
        raise ValueError('Right hand target was not visible from rest')
    return plane_goal(pixel, obs['proprioception']['look_pitch_deg'])


def plane_goal(pixel, pitch_deg):
    pitch = np.deg2rad(pitch_deg)
    x,y = (pixel-np.array([79.5,59.5]))/80
    ray = np.array([np.cos(pitch)+y*np.sin(pitch), x, np.sin(pitch)-y*np.cos(pitch)])
    return EYE + ray*((26.-EYE[2])/ray[2])


def joint_goal(goal, index, cue, channels):
    # Solve from the image ray and supplied height. The cue is a hard constraint.
    free = [i for i in (0,1,3,5) if i != index]
    def vector(x):
        q = np.zeros(7)
        q[index] = cue
        q[free] = x
        return q
    start = np.array([45.,12.,0.,15.,0.,0.,0.])[free]
    low, high = [[channels[NAMES[i]][field] for i in free] for field in ('min_deg','limit_deg')]
    def residual(x):
        return np.r_[position(vector(x))-goal, .008*(x-start)]
    return vector(least_squares(residual,start,bounds=(low,high)).x)


def isolated_direction(index, rows):
    before, after = [{b:np.array(v) for b,v in r['landmarks_cm'].items()} for r in rows[:2]]
    upper = before['lowerarm_r']-before['upperarm_r']
    lower = before['hand_r']-before['lowerarm_r']
    if index == 1:
        return float(after['lowerarm_r'][1]-before['lowerarm_r'][1])
    if index == 2:
        return signed_turn(lower, after['hand_r']-after['lowerarm_r'], -upper/np.linalg.norm(upper))
    across = before['index_01_r']-before['pinky_01_r']
    if index == 4:
        return signed_turn(across, after['index_01_r']-after['pinky_01_r'], -lower/np.linalg.norm(lower))
    along = K-W
    radial = across - along*(along@across)/(along@along)
    return float((after['middle_01_r']-before['middle_01_r']) @ radial / np.linalg.norm(radial))


def run(instance):
    client = client_for(instance)
    spec = client.spec()
    motor = MotorClient(client)
    channels = {c['name']:c for c in motor.mapping['channels']}
    if set(channels)!=set(NAMES) or spec.get('reach_task')!='talos-right-hand-reach/1.0':
        raise ValueError('Expected isolated rendered right-arm fixture')
    folder = ROOT/'runs/right_reaches'/(datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'_'+uuid.uuid4().hex[:8])
    (folder/'frames').mkdir(parents=True)
    provenance = runtime_provenance(instance)
    provenance['policy'] = 'scripted_right_arm_visual_ik'
    copyfile(provenance['source_bundle']['path'], folder/'source.zip')
    provenance['source_bundle']['path'] = 'source.zip'
    results = {}
    with (folder/'frames.jsonl').open('x') as stream:
        for index,cue in CUES.items():
            name = NAMES[index]
            trans = motor.reset(seed=1)
            q_goal = joint_goal(goal_from_eye(trans['observation']), index, cue, channels)
            command = None
            rows = []
            for step in range(22):
                row = save_frame(folder,name,trans,command,'middle_01_r')
                marks = trans['privileged']['motor']['landmarks_actor_cm']
                row['landmarks_cm'] = marks
                row['world_target_cm'] = (np.array(row['target_cm'])+trans['privileged']['position_cm']).tolist()
                rows.append(row)
                stream.write(json.dumps(row,allow_nan=False)+'\n')
                if step < 21:
                    # The first step isolates the cue before the shoulder starts aiming.
                    target = q_goal.copy()
                    if step == 0:
                        target[:] = 0.
                        target[index] = cue
                    angles = row['proprioception']['joints']['angle_deg']
                    actual = np.array([angles[n] for n in NAMES])
                    values = actual + np.clip(target-actual,-6.,6.)
                    command = dict(zip(NAMES,values.tolist()))
                    trans = motor.step(command)
            stream.flush()
            held = rows[-3:]
            measured = held[-1]['proprioception']['joints']['angle_deg'][name]
            quiet = max(abs(rows[1]['proprioception']['joints']['angle_deg'][n]) for n in NAMES if n!=name)
            drift = max(np.linalg.norm(np.subtract(r['landmarks_cm'][b],rows[0]['landmarks_cm'][b]))
                        for b in ('upperarm_l','lowerarm_l','hand_l') for r in rows)
            direction = isolated_direction(index, rows)
            passed = bool(direction > .3 and quiet<.1 and drift<.1 and rows[0]['distance_cm']>3 and
                          all(np.linalg.norm(np.subtract(r['world_target_cm'],WORLD_TARGET))<.01 for r in rows) and
                          all(r['distance_cm']<=3 and abs(r['proprioception']['joints']['angle_deg'][name]-cue)<.1 for r in held))
            results[name] = dict(passed=passed, measured_deg=measured, cue_deg=cue, error_cm=held[-1]['distance_cm'],
                                 left_arm_drift_cm=float(drift), other_axes_on_isolated_step_deg=quiet,
                                 isolated_displacement=direction, displacement_unit='deg' if index in (2,4) else 'cm')
            save_replay(folder,name,rows)
    (folder/'results.json').write_text(json.dumps(dict(results=results,provenance=provenance,
        assistance=['known horizontal target plane','calibrated right-arm kinematics','scripted joint cues']),indent=2))
    print(folder,json.dumps(results,indent=2))
    return all(r['passed'] for r in results.values())


def verify(folder):
    rows = [json.loads(s) for s in (folder/'frames.jsonl').read_text().splitlines()]
    report = json.loads((folder/'results.json').read_text())
    assert len(rows)==88 and hashlib.sha256((folder/'source.zip').read_bytes()).hexdigest()==report['provenance']['source_bundle']['sha256']
    for index,cue in CUES.items():
        name = NAMES[index]
        trial = [r for r in rows if r['trial']==name]
        assert [r['step'] for r in trial]==list(range(22)) and trial[0]['distance_cm']>3
        assert len({r['episode'] for r in trial})==1 and isolated_direction(index,trial)>.3
        for r in trial:
            for view in ('eye','observer'):
                assert hashlib.sha256((folder/'frames'/r[view]).read_bytes()).hexdigest()==r[view+'_sha256']
            dist = np.linalg.norm(np.subtract(r['landmarks_cm']['middle_01_r'],r['target_cm']))
            assert abs(dist-r['distance_cm'])<1e-6 and np.linalg.norm(r['world_target_cm']-WORLD_TARGET)<.01
            if r['step']>=19:
                assert dist<=3 and abs(r['proprioception']['joints']['angle_deg'][name]-cue)<.1
        assert report['results'][name]['passed']
    print('Verified four isolated directions, four held reaches, 88 samples and 176 image hashes.')


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--instance')
    parser.add_argument('--prepare-profile',type=Path)
    parser.add_argument('--output',type=Path)
    parser.add_argument('--verify',type=Path)
    args = parser.parse_args()
    if args.verify:
        verify(args.verify)
    elif args.prepare_profile:
        args.output.write_text(json.dumps(stance(json.loads(args.prepare_profile.read_text())),indent=2))
    else:
        raise SystemExit(0 if run(args.instance) else 1)
