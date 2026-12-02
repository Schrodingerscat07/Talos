"""Offline integrity/ordering checks for motor runs, not human acceptance."""
import argparse
import hashlib
import json
import math
from pathlib import Path
from .client import validate_joint_senses


def check_joint_sample(observation, channels, previous, step_seconds):
    joints = observation['proprioception']['joints']
    validate_joint_senses(joints)
    measured = {channel['name']: channel['measured_axis_delta_deg'] for channel in channels}
    if measured.keys() != joints['angle_deg'].keys():
        raise ValueError('Unexpected joint sensor channel set')
    for name, angle in measured.items():
        speed = 0 if previous is None else (angle - previous[name]) / step_seconds
        if not math.isclose(joints['angle_deg'][name], angle, abs_tol=1e-5):
            raise ValueError('Joint sensor disagrees with evaluated rotation')
        if not math.isclose(joints['velocity_deg_s'][name], speed, abs_tol=1e-4):
            raise ValueError('Joint sensor rate disagrees with successive evaluated rotations')
    return measured


def verify(path):
    path = Path(path).resolve()
    manifest = json.loads((path/'manifest.json').read_text(encoding='utf-8'))
    if manifest.get('format') != 'talos-motor-run/1.0' or manifest.get('status') != 'completed':
        raise ValueError('Expected a completed motor run')
    for name, expected in manifest['files'].items():
        file = (path/name).resolve()
        if not file.is_relative_to(path) or hashlib.sha256(file.read_bytes()).hexdigest() != expected:
            raise ValueError(f'File integrity failure: {name}')
    count=0; episode=None; images=0
    previous_angles = None
    arm = manifest.get('checks', {}).get('isolated_landmark_direction_and_neutral', False)
    if arm:
        from .arm_review import check_landmarks, sequence
        directions = set()
        max_error = max_drift = 0.0
    with (path/'transitions.jsonl').open(encoding='utf-8') as stream:
        for line in stream:
            row=json.loads(line)
            if row['step_index'] != count or (episode and row['episode_id'] != episode):
                raise ValueError('Discontinuous motor episode')
            episode=row['episode_id']
            if (row['motor_action'] is None) != (count == 0):
                raise ValueError('Incorrect reset/action association')
            for image in (row['observation']['rgb'],row['privileged']['observer_rgb']):
                if manifest['files'].get(image['path']) != image['sha256']:
                    raise ValueError('Image missing from integrity manifest')
                images += 1
            channels=row['privileged']['motor']['channels']
            if manifest.get('spec', {}).get('motor_senses'):
                previous_angles = check_joint_sample(row['observation'], channels, previous_angles, manifest['spec']['step_seconds'])
            if count and row['motor_action'] != {c['name']:c['requested_deg'] for c in channels}:
                raise ValueError('Requested target differs from recorded action')
            if arm:
                motor = row['privileged']['motor']
                points = motor['landmarks_actor_cm']
                if count == 0:
                    neutral = points
                    commands = iter(sequence(motor['mapping']))
                else:
                    expected = next(commands, None)
                    if expected != (row['motor_action'], row['label']):
                        raise ValueError('Incomplete or out-of-order left-arm sweep')
                    check_landmarks(neutral, points, row['motor_action'])
                    active = [(k, v) for k, v in row['motor_action'].items() if v]
                    if len(active) == 1:
                        k, v = active[0]
                        directions.add((k, v > 0))
                for c in channels:
                    error = abs(c['measured_axis_delta_deg'] - c['requested_deg'])
                    if not error <= 1:
                        raise ValueError('Evaluated arm pose differs from command')
                    max_error = max(max_error, error)
                max_drift = max(max_drift, *(math.dist(points[k], neutral[k]) for k in ('upperarm_r', 'lowerarm_r', 'hand_r')))
            count+=1
    if count != manifest['frames'] or count<2:
        raise ValueError('Frame count mismatch')
    result = {'status':'passed','frames':count,'images':images,'human_review':'pending'}
    if arm:
        if next(commands, None) is not None or len(directions) != 14:
            raise ValueError('Incomplete left-arm recording')
        result['arm'] = dict(directions=len(directions), max_component_error_deg=max_error,
                             max_opposite_arm_drift_cm=max_drift)
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('run',type=Path)
    print(json.dumps(verify(parser.parse_args().run),indent=2))
