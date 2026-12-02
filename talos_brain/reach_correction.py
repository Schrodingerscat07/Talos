"""Test and replay corrections to a single displacement during a reach."""
import argparse
import base64
import hashlib
import io
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from erl.recorder import checked_png
from erl.arm_review import AXES
from .visual_reach import find_target, RADIUS_CM, ReachController, prepare_run, save_frame


TASK = 'talos-left-hand-reach-shift/1.0'
RIGHT_TASK = 'talos-right-hand-reach-shift/1.0'
STEPS = 25
CONDITIONS = ('tracking', 'initial-only')


class RightCorrection:
    def __init__(self, channels, condition):
        self.channels = {c['name']: c for c in channels}
        self.tracking = condition == 'tracking'
        self.acquisition_pixel = None
        self.pose = np.zeros(7)

    def act(self, observation):
        from .right_reaches import NAMES, plane_goal, joint_goal
        proprio = observation['proprioception']
        if self.tracking or self.acquisition_pixel is None:
            with Image.open(io.BytesIO(checked_png(observation['rgb']))) as image:
                pixel = find_target(image.convert('RGB'))
            if pixel is not None and (self.acquisition_pixel is None or
                                      np.linalg.norm(pixel-self.acquisition_pixel) > 3.):
                self.acquisition_pixel = pixel.tolist()
                goal = plane_goal(pixel, proprio['look_pitch_deg'])
                self.pose = joint_goal(goal, 2, 0., self.channels)
        angles = np.array([proprio['joints']['angle_deg'][n] for n in NAMES])
        return dict(zip(NAMES, (angles+np.clip(self.pose-angles,-4.,4.)).tolist()))


def controller(channels, condition, right=False):
    if right:
        return RightCorrection(channels, condition)
    return ReachController(channels, track_target=condition == 'tracking', max_step_deg=4.)


def distance(a, b):
    return float(np.linalg.norm(np.subtract(a, b)))


def measure(rows, moving):
    hands = np.array([r['hand_cm'] for r in rows])
    targets = np.array([r['target_cm'] for r in rows])
    errors = np.linalg.norm(hands - targets, axis=1)
    if (not np.isfinite(errors).all() or
            not np.allclose(errors, [r['distance_cm'] for r in rows], rtol=0, atol=1e-6)):
        raise ValueError('Recorded hand-to-target distance is inconsistent')
    changes = np.flatnonzero(np.any(np.diff(targets, axis=0), axis=1)) + 1
    if len(changes) != int(moving):
        raise ValueError('Unexpected number of target displacements')
    result = dict(start=targets[0].tolist(), end=targets[-1].tolist(), final_cm=float(errors[-1]),
                  held=bool(max(errors[-3:]) <= RADIUS_CM))
    if not moving:
        return result
    jump = int(changes[0])
    remaining = np.linalg.norm(hands - targets[0], axis=1)
    crossed = np.flatnonzero(remaining <= float(remaining[0]) / 2)
    if not len(crossed) or crossed[0] != jump or min(remaining[:jump+1]) <= RADIUS_CM:
        raise ValueError('Target did not move on the first halfway crossing of an unfinished reach')
    inside = np.flatnonzero(errors[jump:] <= RADIUS_CM)
    result.update(jump_step=jump, fraction_completed=float(1 - remaining[jump]/remaining[0]),
                  shift_cm=distance(targets[0], targets[-1]), old_final_cm=float(remaining[-1]),
                  entry_steps=int(inside[0]) if len(inside) else None)
    return result


def score_pair(tracking, fixed):
    follow = measure(tracking, moving=True)
    locked = measure(fixed, moving=True)
    jump = follow['jump_step']
    if (follow['start'] != locked['start'] or follow['end'] != locked['end']
            or jump != locked['jump_step']):
        raise ValueError('The paired trials saw different physical target schedules')
    difference = np.array([r['hand_cm'] for r in tracking]) - np.array([r['hand_cm'] for r in fixed])
    shift = np.subtract(follow['end'], follow['start'])
    advantage = (difference - difference[jump]) @ (shift / np.linalg.norm(shift))
    correction = np.flatnonzero(advantage[jump+1:] > 1.)
    pixels = [r['aim_pixel'] for r in tracking]
    old_pixel = pixels[jump-1]
    acquired = next((i for i in range(jump, len(pixels)) if pixels[i] is not None
                     and old_pixel is not None and distance(pixels[i], old_pixel) > 5.), None)
    before = float(np.max(np.linalg.norm(difference[:jump+1], axis=1)))
    passed = (before < 1. and acquired is not None and bool(len(correction)) and follow['held']
              and max(r['distance_cm'] for r in tracking[-3:]) <= RADIUS_CM
              and all(distance(r['hand_cm'], locked['start']) <= RADIUS_CM for r in fixed[-3:])
              and locked['final_cm'] > RADIUS_CM and locked['entry_steps'] is None)
    return dict(passed=passed, tracking=follow, initial_only=locked, pre_jump_difference_cm=before,
                visual_update_steps=acquired-jump if acquired is not None else None,
                correction_steps=int(correction[0])+1 if len(correction) else None)


def comparison(folder, number, tracking, fixed, jump):
    slides = []
    for step, pair in enumerate(zip(tracking, fixed)):
        slide = Image.new('RGB', (640, 305), '#19232b')
        draw = ImageDraw.Draw(slide)
        for column, (row, label) in enumerate(zip(pair, ('Live visual correction', 'Original aim only'))):
            left = 320 * column
            with Image.open(folder/'frames'/row['eye']) as eye:
                slide.paste(eye.resize((320, 240)), (left, 25))
            draw.text((left+8, 6), label, fill='white')
            draw.text((left+8, 273), f"Hand to target  {row['distance_cm']:.1f} cm", fill='white')
        phase = 'Original target' if step < jump else 'Target shifted'
        draw.text((8,289), f'{step/10:.1f} simulated s  |  {phase}', fill='#f1bbfa')
        # Preserve the small, saturated sphere when reducing a textured frame to 256 colors.
        slides.append(slide.quantize(256, method=Image.Quantize.MAXCOVERAGE))
    durations = [140] * len(slides)
    durations[0], durations[jump], durations[-1] = 700, 700, 1000
    slides[0].save(folder/f'correction-{number}.gif', save_all=True, append_images=slides[1:],
                   duration=durations, loop=0, disposal=2)


def render_comparisons(folder, scores, groups):
    for i, pair in enumerate(scores['pairs'], 1):
        comparison(folder, i, groups[f'tracking-{i}'], groups[f'initial-only-{i}'], pair['tracking']['jump_step'])


def schedule():
    for seed in range(5):
        for condition in CONDITIONS if seed < 4 else ('tracking',):
            yield seed, condition, f'{condition}-{seed+1}'


def summarize(groups):
    pairs = [score_pair(groups[f'tracking-{i}'], groups[f'initial-only-{i}']) for i in range(1, 5)]
    schedules = {(tuple(p['tracking']['start']), tuple(p['tracking']['end'])) for p in pairs}
    left_right = {np.sign(p['tracking']['end'][1] - p['tracking']['start'][1]) for p in pairs[:2]}
    if len(schedules) != 4 or pairs[0]['tracking']['start'] != pairs[1]['tracking']['start'] or left_right != {-1, 1}:
        raise ValueError('Expected four distinct shifts, including opposite directions from a shared start')
    catch = measure(groups['tracking-5'], moving=False)
    stable = groups['tracking-5']
    catch['stable_aim'] = all(r['aim_pixel'] == stable[0]['aim_pixel'] for r in stable)
    return dict(passed=all(p['passed'] for p in pairs) and catch['held'] and catch['stable_aim'],
                pairs=pairs, stationary_control=catch)


def run(instance, root, right=False):
    from .right_reaches import NAMES
    task = RIGHT_TASK if right else TASK
    spec, motor, folder, provenance = prepare_run(instance, root, task, 'scripted_visual_reach_correction_v1', NAMES if right else AXES)
    groups = {}
    with (folder/'frames.jsonl').open('x', encoding='utf-8') as stream:
        for seed, condition, name in schedule():
            policy = controller(motor.mapping['channels'], condition, right)
            transition = motor.reset(seed=seed)
            rows = groups[name] = []
            command = None
            for step in range(STEPS + 1):
                row = save_frame(folder, name, transition, command, 'middle_01_r' if right else 'middle_01_l')
                command = policy.act(transition['observation'])
                row['aim_pixel'] = policy.acquisition_pixel
                rows.append(row)
                stream.write(json.dumps(row, allow_nan=False)+'\n')
                if step < STEPS:
                    transition = motor.step(command)
            stream.flush()
    scores = summarize(groups)
    render_comparisons(folder, scores, groups)
    report = dict(format=task, step_seconds=spec['step_seconds'], radius_cm=RADIUS_CM, scores=scores,
                  motor_map=motor.mapping, config=spec['configuration'], provenance=provenance, learning=False,
                  assistance=['magenta marker on known horizontal plane' if right else 'magenta marker on calibrated shoulder-centered surface', 'calibrated monocular eye',
                              'scripted right-arm inverse kinematics with ideal joint feedback' if right else 'two-axis scripted inverse kinematics with ideal joint feedback',
                              '4 degrees per axis per tick', 'retain aim during occlusion and within 3 pixels'])
    (folder/'results.json').write_text(json.dumps(report, indent=2, allow_nan=False), encoding='utf-8')
    print(json.dumps(dict(run=str(folder.resolve()), **scores), indent=2))
    return scores['passed']


def verify(folder, render=False):
    report = json.loads((folder/'results.json').read_text(encoding='utf-8'))
    if (report['format'] not in (TASK, RIGHT_TASK) or report['radius_cm'] != RADIUS_CM or report['step_seconds'] != .1
            or hashlib.sha256((folder/'source.zip').read_bytes()).hexdigest() != report['provenance']['source_bundle']['sha256']):
        raise ValueError('Unexpected fixture, timing or source archive')
    groups = {}
    with (folder/'frames.jsonl').open(encoding='utf-8') as stream:
        for _, condition, name in schedule():
            policy = controller(report['motor_map']['channels'], condition, report['format'] == RIGHT_TASK)
            rows = groups[name] = []
            command = None
            for step in range(STEPS + 1):
                row = json.loads(next(stream))
                if (row['trial'] != name or row['step'] != step or row['command'] != command
                        or (rows and row['episode'] != rows[0]['episode'])):
                    raise ValueError(f'Command or trajectory mismatch in {name} at {step}')
                for view in ('eye', 'observer'):
                    png = (folder/'frames'/row[view]).read_bytes()
                    if hashlib.sha256(png).hexdigest() != row[view+'_sha256']:
                        raise ValueError(f'Changed {view} image in {name}')
                    if view == 'eye':
                        rgb = dict(width=160, height=120, encoding='png_base64', data=base64.b64encode(png).decode())
                command = policy.act(dict(rgb=rgb, proprioception=row['proprioception']))
                if policy.acquisition_pixel != row['aim_pixel']:
                    raise ValueError(f'Visual decision mismatch in {name} at {step}')
                rows.append(row)
        if next(stream, None) is not None:
            raise ValueError('Unexpected extra frames')
    scores = summarize(groups)
    if scores != report['scores'] or not scores['passed']:
        raise ValueError('Incorrect summary or failed correction checks')
    if render:
        render_comparisons(folder, scores, groups)
    return dict(trials=len(groups), frames=sum(map(len, groups.values())), passed=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--instance')
    mode.add_argument('--verify', type=Path)
    mode.add_argument('--render', type=Path, help='Verify the recorded inputs and regenerate comparison GIFs')
    parser.add_argument('--runs', type=Path, default=Path('runs/reach_correction'))
    parser.add_argument('--right', action='store_true', help='Run the right-hand correction fixture')
    args = parser.parse_args()
    if args.verify or args.render:
        print(json.dumps(verify(args.verify or args.render, render=args.render is not None), indent=2))
    else:
        raise SystemExit(0 if run(args.instance, args.runs, args.right) else 1)
