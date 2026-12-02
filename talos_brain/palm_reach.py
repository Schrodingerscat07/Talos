"""Reach the same visible sphere with opposite forearm roll cues on Bob's left hand."""
import argparse
import base64
import hashlib
import json
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from erl.arm_review import signed_turn
from .visual_reach import NEUTRAL_HAND, RADIUS_CM, SHOULDER, ReachController, prepare_run, save_frame


ELBOW = np.array([9.71760054, -26.68178778, 27.82340650])
WRIST = np.array([18.21442518, -26.65858480, 3.37028064])
FOREARM = (WRIST - ELBOW) / np.linalg.norm(WRIST - ELBOW)
KNUCKLE_OFFSET = SHOULDER + NEUTRAL_HAND - WRIST
LANDMARKS = ('lowerarm_l', 'hand_l', 'index_01_l', 'middle_01_l', 'pinky_01_l')
CUES = (0, -40, 40)
STEPS = 18


class PalmReach(ReachController):
    def __init__(self, channels, cue):
        super().__init__(channels)
        self.cue = cue

    def reach_vector(self, joint_angles):
        # The middle knuckle is slightly off the forearm's long axis. Compensate
        # at the shoulder as the forearm rotates about its measured neutral shaft.
        angle = math.radians(joint_angles['forearm_turn'])
        offset = (KNUCKLE_OFFSET * math.cos(angle) + np.cross(FOREARM, KNUCKLE_OFFSET) * math.sin(angle)
                  + FOREARM * (FOREARM @ KNUCKLE_OFFSET) * (1 - math.cos(angle)))
        return WRIST - SHOULDER + offset

    def act(self, observation):
        command = super().act(observation)
        if self.goal is not None:
            current = observation['proprioception']['joints']['angle_deg']['forearm_turn']
            command['forearm_turn'] = current + float(np.clip(self.cue-current, -8., 8.))
        return command


def frame_axes(row):
    points = row['landmarks_cm']
    wrist = np.array(points['hand_l'])
    across = np.subtract(points['index_01_l'], points['pinky_01_l'])
    normal = np.cross(across, points['middle_01_l'] - wrist)
    shaft = wrist - points['lowerarm_l']
    if min(np.linalg.norm(normal), np.linalg.norm(shaft)) < 1e-8:
        raise ValueError('Degenerate palm or forearm landmarks')
    return across, shaft / np.linalg.norm(shaft), normal / np.linalg.norm(normal)


def score(trials):
    target = trials[0][0]['target_cm']
    if target is None:
        raise ValueError('Missing target')
    for rows in trials.values():
        if (rows[0]['distance_cm'] <= RADIUS_CM
                or math.dist(rows[0]['hand_cm'], trials[0][0]['hand_cm']) > .1):
            raise ValueError('Expected a matched start outside the target')
        for row in rows:
            if row['target_cm'] != target or row['hand_cm'] != row['landmarks_cm']['middle_01_l']:
                raise ValueError('Changed target or inconsistent hand landmark')
            if not math.isclose(math.dist(row['hand_cm'], target), row['distance_cm'], abs_tol=1e-8):
                raise ValueError('Inconsistent hand-to-target distance')
    held = []
    for step in range(STEPS-2, STEPS+1):
        reference, shaft, _ = frame_axes(trials[0][step])
        normals, rolls = [], []
        for cue in CUES[1:]:
            across, _, normal = frame_axes(trials[cue][step])
            rolls.append(signed_turn(reference, across, shaft))
            normals.append(normal)
        separation = math.degrees(math.acos(float(np.clip(normals[0] @ normals[1], -1., 1.))))
        positions = [trials[c][step]['hand_cm'] for c in CUES[1:]]
        held.append(dict(roll_deg=rolls, palm_separation_deg=separation,
                         endpoint_spacing_cm=math.dist(*positions),
                         target_errors_cm=[math.dist(trials[c][step]['hand_cm'], target) for c in CUES]))
    passed = all(max(s['target_errors_cm']) <= RADIUS_CM and s['endpoint_spacing_cm'] <= 1.
                 and s['palm_separation_deg'] >= 65.
                 and all(abs(actual-cue) <= 5. for actual, cue in zip(s['roll_deg'], CUES[1:]))
                 for s in held)
    return dict(target_cm=target, passed=passed, held_samples=held)


def render(folder, site, trials):
    slides = []
    for step in range(STEPS+1):
        slide = Image.new('RGB', (640, 364), '#19232b')
        draw = ImageDraw.Draw(slide)
        for side, cue in enumerate(CUES[1:]):
            row = trials[cue][step]
            x = side * 320
            with Image.open(folder/'frames'/row['observer']) as image:
                slide.paste(image.crop((155, 133, 475, 453)), (x, 21))
            draw.text((x+8, 3), f'Left hand   |   {cue:+d} degree roll cue', fill='white')
            draw.text((x+8, 344), f"Middle knuckle to center   {row['distance_cm']:.2f} cm", fill='white')
        slides.append(slide.quantize(256, method=Image.Quantize.MAXCOVERAGE))
    slides[0].save(folder/f'site-{site}.gif', save_all=True, append_images=slides[1:], loop=0,
                   disposal=2, duration=[500]+[150]*(STEPS-1)+[1100])


def evaluate(groups):
    scores = [score(trials) for trials in groups]
    if len({tuple(s['target_cm']) for s in scores}) != 4:
        raise ValueError('Expected four distinct target sites')
    return scores


def run(instance, runs):
    spec, motor, folder, provenance = prepare_run(instance, runs, 'talos-left-hand-reach/1.0', 'scripted_palm_reach_v1')
    groups = []
    with (folder/'frames.jsonl').open('x', encoding='utf-8') as log:
        for site in range(4):
            trials = {}
            for cue in CUES:
                name = f'site-{site+1}-roll-{cue}'
                policy = PalmReach(motor.mapping['channels'], cue)
                trans = motor.reset(seed=site)
                rows = trials[cue] = []
                command = None
                for step in range(STEPS+1):
                    row = save_frame(folder, name, trans, command)
                    geometry = trans['privileged']['motor']['landmarks_actor_cm']
                    row['landmarks_cm'] = {bone: geometry[bone] for bone in LANDMARKS}
                    rows.append(row)
                    log.write(json.dumps(row, allow_nan=False)+'\n')
                    if step < STEPS:
                        command = policy.act(trans['observation'])
                        trans = motor.step(command)
                log.flush()
            groups.append(trials)
            render(folder, site+1, trials)
    scores = evaluate(groups)
    report = dict(format='talos-palm-reach/1.0', passed=all(s['passed'] for s in scores), sites=scores,
                  cues_deg=CUES, motor_map=motor.mapping, step_seconds=spec['step_seconds'], provenance=provenance,
                  assistance=['scripted roll cue', 'calibrated monocular reach surface and forearm geometry',
                              'ideal joint feedback', 'two shoulder axes and forearm rotation'], learning=False)
    (folder/'results.json').write_text(json.dumps(report, indent=2, allow_nan=False), encoding='utf-8')
    print(json.dumps(dict(run=str(folder.resolve()), passed=report['passed'],
                          endpoints=[s['held_samples'][-1] for s in scores]), indent=2))
    return report['passed']


def verify(folder):
    report = json.loads((folder/'results.json').read_text(encoding='utf-8'))
    if (report['format'] != 'talos-palm-reach/1.0' or report['cues_deg'] != list(CUES)
            or hashlib.sha256((folder/'source.zip').read_bytes()).hexdigest() != report['provenance']['source_bundle']['sha256']):
        raise ValueError('Incorrect experiment or source bundle')
    groups = []
    with (folder/'frames.jsonl').open(encoding='utf-8') as stream:
        for site in range(4):
            trials = {}
            for cue in CUES:
                policy = PalmReach(report['motor_map']['channels'], cue)
                rows = trials[cue] = []
                command = None
                for step in range(STEPS+1):
                    row = json.loads(next(stream))
                    if (row['trial'] != f'site-{site+1}-roll-{cue}' or row['step'] != step
                            or row['command'] != command or (rows and row['episode'] != rows[0]['episode'])):
                        raise ValueError('Unexpected trajectory or controller decision')
                    for view in ('eye', 'observer'):
                        data = (folder/'frames'/row[view]).read_bytes()
                        if hashlib.sha256(data).hexdigest() != row[view+'_sha256']:
                            raise ValueError('Image checksum mismatch')
                        if view == 'eye':
                            rgb = dict(encoding='png_base64', width=160, height=120, data=base64.b64encode(data).decode())
                    if step < STEPS:
                        command = policy.act(dict(rgb=rgb, proprioception=row['proprioception']))
                    rows.append(row)
                if policy.goal is None:
                    raise ValueError('Trial never acquired the visual target')
            groups.append(trials)
        if next(stream, None) is not None:
            raise ValueError('Unexpected trailing samples')
    scores = evaluate(groups)
    if scores != report['sites'] or not all(s['passed'] for s in scores) or not report['passed']:
        raise ValueError('Palm reach failed or reported scores differ')
    return dict(passed=True, sites=len(scores), trials=12, frames=12*(STEPS+1))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--instance')
    mode.add_argument('--verify', type=Path)
    parser.add_argument('--runs', type=Path, default=Path('runs/palm_reach'))
    args = parser.parse_args()
    if args.verify:
        print(json.dumps(verify(args.verify)))
    else:
        raise SystemExit(0 if run(args.instance, args.runs) else 1)
