"""Finite observation-only joint feedback diagnostic on the calibrated left arm."""
import argparse
import json
import math
from pathlib import Path

from erl.arm_review import AXES
from erl.manage import client_for
from erl.motor import MotorClient
from .env import encode_motor_observation


def approach_pose(observation, target, max_change=5.0):
    """Move up to max_change degrees per component toward the supplied joint goal."""
    _, readings = encode_motor_observation(observation, AXES)
    commands = {}
    for name, angle in zip(AXES, readings[:len(AXES)]):
        current = float(angle)
        delta = max(-max_change, min(max_change, target[name] - current))
        commands[name] = current + delta
    return commands


def check(instance):
    client = client_for(instance)
    spec = client.spec()
    if spec.get('motor_senses') != 'talos-joint-senses/1.0' or not spec['rgb_available']:
        raise ValueError('A rendered motor-senses instance is required')
    motor = MotorClient(client)
    if {c['name'] for c in motor.mapping['channels']} != set(AXES):
        raise ValueError('Use the isolated seven-channel left-arm map')
    zero = dict.fromkeys(AXES, 0.0)
    goal = dict(zero, shoulder_forward=25.0)
    trials = []
    for start in (-10.0, 10.0):
        motor.reset()
        obs = motor.step(dict(zero, shoulder_forward=start))['observation']
        first = obs['proprioception']['joints']
        if not math.isclose(first['velocity_deg_s']['shoulder_forward'], start / spec['step_seconds'], abs_tol=0.01):
            raise AssertionError('Incorrect movement rate after starting displacement')
        if client.observe()['observation']['proprioception']['joints'] != first:
            raise AssertionError('Reading a sensor changed its sample')
        steps = 0
        while steps < 10:
            commands = approach_pose(obs, goal)
            obs = motor.step(commands)['observation']
            steps += 1
            measured = obs['proprioception']['joints']['angle_deg']
            if all(abs(measured[n] - goal[n]) < 0.01 for n in AXES):
                break
        else:
            raise AssertionError('Did not reach the joint goal')
        held = motor.step(goal)['observation']['proprioception']['joints']
        held_speed = max(map(abs, held['velocity_deg_s'].values()))
        if held_speed > 0.01 or any(abs(held['angle_deg'][n] - goal[n]) >= 0.01 for n in AXES):
            raise AssertionError('Held pose drifted or reports movement')
        trial = dict(episode_id=client.episode, start_deg=start, steps=steps,
                     measured_deg=measured['shoulder_forward'], max_hold_speed_deg_s=held_speed)
        trials.append(trial)
    reset = motor.reset()['observation']['proprioception']['joints']
    if max(map(abs, reset['angle_deg'].values())) > 0.01 or any(reset['velocity_deg_s'].values()):
        raise AssertionError('Reset retained previous episode motion')
    return dict(format='talos-arm-feedback-check/1.0', instance=instance, passed=True,
                target_deg=25, step_seconds=spec['step_seconds'], trials=trials,
                repeated_read=True, hold=True, reset=True, controller='scripted_joint_feedback')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--instance', required=True)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    result = json.dumps(check(args.instance), indent=2, allow_nan=False)
    if args.output:
        with args.output.open('x', encoding='utf-8') as output:
            output.write(result + '\n')
    print(result)
