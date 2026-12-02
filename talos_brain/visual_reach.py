"""First-person, stationary-target reach diagnostic for Bob's calibrated left arm."""
import argparse
import base64
from datetime import datetime, timezone
import hashlib
import io
import json
from pathlib import Path
from shutil import copyfile
import uuid

import numpy as np
from PIL import Image, ImageDraw

from erl.arm_review import AXES
from erl.cli import runtime_provenance
from erl.manage import client_for
from erl.motor import MotorClient
from erl.recorder import checked_png


# Neutral rig measurements from the accepted arm sweep. All distances are cm
# in Bob's frame. Rotations are the two mapped shoulder axes in that frame.
SHOULDER = np.array([10.15587, -18.13141, 55.20500])
NEUTRAL_HAND = np.array([10.33982, -9.63322, -60.02860])  # from shoulder to middle knuckle
ROTATION_AXES = np.array([[0., -0.95454316, 0.29807272], [-0.99988331, 0.00455353, 0.01458218]])
EYE = np.array([10., 0., 77.])
DRIVEN = ('shoulder_forward', 'shoulder_out')
RADIUS_CM = 3.0
STEPS = 14


def find_target(image):
    """Find the largest contiguous magenta patch in the native eye image."""
    red, green, blue = np.asarray(image, dtype=np.int16).transpose(2, 0, 1)
    mask = (red > 60) & (blue > 60) & (red > green * 1.6 + 12) & (blue > green * 1.6 + 12)
    height, width = mask.shape
    best = []
    for y, x in zip(*np.nonzero(mask)):
        if not mask[y, x]:
            continue
        patch = [(int(x), int(y))]
        mask[y, x] = False
        for cx, cy in patch:
            for nx, ny in ((cx-1, cy), (cx+1, cy), (cx, cy-1), (cx, cy+1)):
                if 0 <= nx < width and 0 <= ny < height and mask[ny, nx]:
                    mask[ny, nx] = False
                    patch.append((nx, ny))
        if len(patch) > len(best):
            best = patch
    if len(best) < 6:
        return None
    points = np.array(best)
    return (points.min(axis=0) + points.max(axis=0)) / 2


def hand_position(angles, reach_vector=NEUTRAL_HAND):
    vector = np.deg2rad(angles) @ ROTATION_AXES
    theta = np.linalg.norm(vector)
    if theta < 1e-9:
        return SHOULDER + reach_vector
    axis = vector / theta
    return (SHOULDER + reach_vector * np.cos(theta) + np.cross(axis, reach_vector) * np.sin(theta)
            + axis * (axis @ reach_vector) * (1 - np.cos(theta)))


def target_from_pixel(pixel, pitch_deg):
    # 160x120 pinhole, 90-degree horizontal FOV. For this constrained task the
    # hand and target lie on the same shoulder-centered sphere. The eye is inside it.
    pitch = np.deg2rad(pitch_deg)
    forward = np.array([np.cos(pitch), 0., np.sin(pitch)])
    up = np.array([-np.sin(pitch), 0., np.cos(pitch)])
    ray = forward + (pixel[0]-79.5)/80 * np.array([0., 1., 0.]) - (pixel[1]-59.5)/80 * up
    ray /= np.linalg.norm(ray)
    offset = EYE - SHOULDER
    along = ray @ offset
    distance = -along + np.sqrt(along**2 + NEUTRAL_HAND @ NEUTRAL_HAND - offset @ offset)
    return EYE + distance * ray


class ReachController:
    def __init__(self, channels, *, track_target=False, max_step_deg=8.):
        self.goal = None
        self.acquisition_pixel = None
        self.track_target = track_target
        self.max_step_deg = max_step_deg
        self.limits = np.array([[c['min_deg'], c['limit_deg']] for name in DRIVEN
                                for c in channels if c['name'] == name])

    def reach_vector(self, joint_angles):
        return NEUTRAL_HAND

    def act(self, observation, vision=True):
        proprio = observation['proprioception']
        angles = np.array([proprio['joints']['angle_deg'][n] for n in DRIVEN])
        if vision and (self.goal is None or self.track_target):
            with Image.open(io.BytesIO(checked_png(observation['rgb']))) as eye:
                pixel = find_target(eye.convert('RGB'))
            # A hand covering the stationary sphere can shift its visible centroid slightly.
            if pixel is not None and (self.goal is None or np.linalg.norm(pixel - self.acquisition_pixel) > 3.):
                self.acquisition_pixel = pixel.tolist()
                self.goal = target_from_pixel(pixel, proprio['look_pitch_deg'])
        command = dict.fromkeys(AXES, 0.)
        if self.goal is not None:
            reach_vector = self.reach_vector(proprio['joints']['angle_deg'])
            hand = hand_position(angles, reach_vector)
            jacobian = np.column_stack([(hand_position(angles + increment, reach_vector) - hand) / 0.1
                                        for increment in np.eye(2) * 0.1])
            delta = np.linalg.lstsq(jacobian, self.goal - hand, rcond=None)[0]
            new_angles = np.clip(angles + np.clip(delta, -self.max_step_deg, self.max_step_deg), *self.limits.T)
            command.update(zip(DRIVEN, new_angles.tolist()))
        return command


def save_frame(folder, trial, transition, command, hand_bone='middle_01_l'):
    debug = transition['privileged']
    hand = debug['motor']['landmarks_actor_cm'][hand_bone]
    target = debug.get('reach_target_actor_cm')
    error = None if target is None else float(np.linalg.norm(np.subtract(hand, target)))
    step = transition['step_index']
    record = dict(trial=trial, episode=transition['episode_id'], step=step, command=command,
                  hand_cm=hand, target_cm=target, distance_cm=error)
    record['proprioception'] = transition['observation']['proprioception']
    for key, rgb, size in [('eye', transition['observation']['rgb'], (160,120)),
                           ('observer', debug['observer_rgb'], (640,480))]:
        png = checked_png(rgb, size)
        name = f'{trial}-{step:02}-{key}.png'
        (folder/'frames'/name).write_bytes(png)
        record[key] = name
        record[key+'_sha256'] = hashlib.sha256(png).hexdigest()
    return record


def save_replay(folder, trial, frames):
    slides = []
    for row in frames:
        slide = Image.new('RGB', (640,270), '#20262e')
        for i, key in enumerate(('eye', 'observer')):
            with Image.open(folder/'frames'/row[key]) as image:
                slide.paste(image.resize((320,240)), (320*i,0))
        draw = ImageDraw.Draw(slide)
        distance = row['distance_cm']
        score = 'No target' if distance is None else f'Hand to center: {distance:.1f} cm'
        draw.text((8,247), f"Bob's eye  |  step {row['step']}", fill='white')
        draw.text((328,247), 'Observer  |  '+score, fill='white')
        slides.append(slide.quantize(256, method=Image.Quantize.MAXCOVERAGE))
    slides[0].save(folder/(trial+'.gif'), save_all=True, append_images=slides[1:],
                   loop=0, duration=[700] + [160]*(len(slides)-2) + [1000], disposal=2)


def prepare_run(instance, runs, task, policy_name, axes=AXES):
    client = client_for(instance)
    spec = client.spec()
    motor = MotorClient(client)
    if (spec.get('reach_task') != task or not spec['rgb_available']
            or set(c['name'] for c in motor.mapping['channels']) != set(axes)
            or spec['configuration']['avatar']['eye_offset_cm'] != EYE.tolist()):
        raise ValueError('Launch the calibrated rendered Bob reach fixture')
    folder = runs/(datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'_'+uuid.uuid4().hex[:8])
    (folder/'frames').mkdir(parents=True)
    provenance = runtime_provenance(instance)
    provenance['policy'] = policy_name
    bundle = provenance['source_bundle']
    copyfile(bundle['path'], folder/'source.zip')
    bundle['path'] = 'source.zip'
    return spec, motor, folder, provenance


def run(instance, runs):
    spec, motor, folder, provenance = prepare_run(instance, runs, 'talos-left-hand-reach/1.0',
                                                   'scripted_monocular_left_hand_reach_v1')
    results = []
    with (folder/'frames.jsonl').open('x', encoding='utf-8') as log:
        for site in range(5):
            conditions = ('vision', 'blind') if site < 4 else ('blank',)
            for condition in conditions:
                trial = f'{condition}-{site+1}'
                policy = ReachController(motor.mapping['channels'])
                transition = motor.reset(seed=site)
                frames = []
                command = None
                for step in range(STEPS+1):
                    row = save_frame(folder, trial, transition, command)
                    log.write(json.dumps(row, allow_nan=False)+'\n')
                    frames.append(row)
                    if step < STEPS:
                        command = policy.act(transition['observation'], vision=condition != 'blind')
                        transition = motor.step(command)
                log.flush()
                distances = [row['distance_cm'] for row in frames]
                has_target = all(d is not None for d in distances)
                stayed = all(np.linalg.norm(np.subtract(row['hand_cm'], frames[0]['hand_cm'])) < .1
                             for row in frames)
                if condition == 'vision':
                    passed = (has_target and policy.goal is not None and distances[0] > RADIUS_CM
                              and max(distances[-3:]) <= RADIUS_CM)
                elif condition == 'blind':
                    passed = has_target and stayed and min(distances) > RADIUS_CM
                else:
                    passed = all(d is None for d in distances) and stayed and policy.goal is None
                results.append(dict(trial=trial, passed=bool(passed), pixel=policy.acquisition_pixel,
                                    initial_cm=distances[0], final_cm=distances[-1],
                                    tail_cm=distances[-3:], first_inside_step=next(
                                        (i for i,d in enumerate(distances) if d is not None and d <= RADIUS_CM), None)))
                if condition == 'vision':
                    save_replay(folder, trial, frames)
    summary = dict(format='talos-visual-reach-test/1.0', passed=all(r['passed'] for r in results),
                   radius_cm=RADIUS_CM, step_seconds=spec['step_seconds'], results=results,
                   config=spec['configuration'], motor_map=motor.mapping,
                   assistance=['stationary magenta sphere', 'known shoulder-centered reach surface',
                               'calibrated monocular eye and shoulder kinematics', 'ideal joint feedback',
                               'scripted inverse kinematics, other five axes held neutral'],
                   learning=False, provenance=provenance)
    (folder/'results.json').write_text(json.dumps(summary, indent=2, allow_nan=False), encoding='utf-8')
    print(json.dumps(dict(run=str(folder.resolve()), results=results, passed=summary['passed']), indent=2))
    return summary['passed']


def verify(folder):
    """Replay decisions from saved eye frames and angles. Independently recompute the 3-D score."""
    summary = json.loads((folder/'results.json').read_text(encoding='utf-8'))
    rows = [json.loads(line) for line in (folder/'frames.jsonl').read_text(encoding='utf-8').splitlines()]
    trials = [f'{condition}-{site}' for site in range(1, 5) for condition in ('vision', 'blind')] + ['blank-5']
    if ([r['trial'] for r in summary['results']] != trials or len(rows) != len(trials)*(STEPS+1)
            or summary['radius_cm'] != RADIUS_CM):
        raise ValueError('Unexpected trial design or frame count')
    if hashlib.sha256((folder/'source.zip').read_bytes()).hexdigest() != summary['provenance']['source_bundle']['sha256']:
        raise ValueError('Source archive hash mismatch')
    sites = []
    for index, trial in enumerate(trials):
        group = rows[index*(STEPS+1):(index+1)*(STEPS+1)]
        policy = ReachController(summary['motor_map']['channels'])
        target = group[0]['target_cm']
        distances = []
        command = None
        for step, row in enumerate(group):
            if (row['trial'] != trial or row['step'] != step or row['target_cm'] != target
                    or row['command'] != command or row['episode'] != group[0]['episode']):
                raise ValueError(f'Inconsistent trajectory or unreproducible command in {trial} step {step}')
            for view in ('eye', 'observer'):
                data = (folder/'frames'/row[view]).read_bytes()
                if hashlib.sha256(data).hexdigest() != row[view+'_sha256']:
                    raise ValueError(f'Changed {view} image in {trial}')
                if view == 'eye':
                    rgb = dict(width=160, height=120, encoding='png_base64', data=base64.b64encode(data).decode())
            if step < STEPS:
                obs = dict(rgb=rgb, proprioception=row['proprioception'])
                command = policy.act(obs, vision=not trial.startswith('blind'))
            if target is not None:
                distance = float(np.linalg.norm(np.subtract(row['hand_cm'], target)))
                if abs(distance-row['distance_cm']) > 1e-6:
                    raise ValueError(f'Incorrect recorded distance in {trial}')
                distances.append(distance)
        result = summary['results'][index]
        if policy.acquisition_pixel != result['pixel']:
            raise ValueError(f'Incorrect target acquisition record in {trial}')
        if trial.startswith('vision'):
            if not distances or target in sites or distances[0] <= RADIUS_CM or max(distances[-3:]) > RADIUS_CM:
                raise ValueError(f'Visible reach failed in {trial}')
            sites.append(target)
        else:
            if any(np.linalg.norm(np.subtract(row['hand_cm'], group[0]['hand_cm'])) >= .1 for row in group):
                raise ValueError(f'Unexpected movement in {trial}')
            if trial.startswith('blind') and (target != sites[-1] or min(distances) <= RADIUS_CM):
                raise ValueError(f'Unmatched or successful blind trial in {trial}')
            if trial.startswith('blank') and (target is not None or policy.goal is not None):
                raise ValueError('False detection in blank trial')
        if distances and (result['initial_cm'] != distances[0] or result['tail_cm'] != distances[-3:]
                          or result['final_cm'] != distances[-1]):
            raise ValueError(f'Incorrect summary distances in {trial}')
    return dict(trials=len(trials), independent_positions=len(sites), frames=len(rows), images=2*len(rows))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--instance')
    mode.add_argument('--verify', type=Path)
    parser.add_argument('--runs', type=Path, default=Path('runs/visual_reach'))
    args = parser.parse_args()
    if args.verify:
        print(json.dumps(verify(args.verify), indent=2))
    else:
        raise SystemExit(0 if run(args.instance, args.runs) else 1)
