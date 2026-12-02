import copy
import json
from pathlib import Path
import unittest

from erl.arm_review import AXES, check_landmarks, sequence
from erl.motor import valid_target, validate_mapping
from erl.motor_verify import check_joint_sample


class MotorMappingTests(unittest.TestCase):
    def setUp(self):
        self.mapping = json.loads((Path(__file__).resolve().parents[1] / 'configs/motor_metahuman_hand_v1.json').read_text())

    def test_template(self):
        validate_mapping(self.mapping)

    def test_invalid_axis(self):
        for axis in ([0, 0, 0], [0, True, 0], [0, float('nan'), 1], [0, 0, 2]):
            with self.subTest(axis=axis), self.assertRaises(ValueError):
                m = copy.deepcopy(self.mapping)
                m['channels'][0]['axis'] = axis
                validate_mapping(m)

    def test_duplicate_binding(self):
        self.mapping['channels'][1]['bone'] = self.mapping['channels'][0]['bone'].upper()
        with self.assertRaises(ValueError):
            validate_mapping(self.mapping)

    def test_extra_fields(self):
        self.mapping['channels'][0]['unknown'] = 1
        with self.assertRaises(ValueError):
            validate_mapping(self.mapping)

    def test_invalid_limits(self):
        for value in (-1, True, 91, float('inf')):
            with self.subTest(value=value), self.assertRaises(ValueError):
                m = copy.deepcopy(self.mapping)
                m['channels'][0]['limit_deg'] = value
                validate_mapping(m)

    def test_alternate_avatar_component(self):
        self.mapping['body_component'] = 'MyBody'
        self.mapping['channels'][0]['bone'] = 'my_index_joint'
        validate_mapping(self.mapping)


class ArmMappingTests(unittest.TestCase):
    def setUp(self):
        path = Path(__file__).resolve().parents[1] / 'configs/motor_bob_left_arm_v1_1.json'
        self.arm = json.loads(path.read_text())

    def test_whole_body_map_preserves_the_other_bindings(self):
        configs = Path(__file__).resolve().parents[1] / 'configs'
        old = json.loads((configs / 'motor_metahuman_combined_v1.json').read_text())
        combined = validate_mapping(json.loads((configs / 'motor_bob_combined_v1_1.json').read_text()))
        arm_bones = {c['bone'] for c in self.arm['channels']}
        expected = [c for c in old['channels'] if c['bone'] not in arm_bones] + self.arm['channels']
        self.assertEqual(len(expected), 59)
        self.assertEqual({c['name']: c for c in combined['channels']}, {c['name']: c for c in expected})
        self.assertEqual(combined['landmarks'], self.arm['landmarks'])

    def test_sweep_reaches_both_limits_and_exercises_combined_pose(self):
        arm = validate_mapping(self.arm)
        channels = {c['name']: c for c in arm['channels']}
        previous = dict.fromkeys(AXES, 0)
        isolated = {name: set() for name in AXES}
        combined = False
        for targets, _ in sequence(arm):
            self.assertEqual(set(targets), set(AXES))
            for name, value in targets.items():
                self.assertTrue(valid_target(channels[name], value))
                self.assertLessEqual(abs(value - previous[name]), channels[name]['rate_deg_s'] * 0.1)
            active = [k for k, value in targets.items() if value]
            if len(active) == 1:
                name = active[0]
                isolated[name].add(targets[name])
            combined |= len(active) == len(AXES)
            previous = targets
        self.assertTrue(combined)
        self.assertFalse(any(previous.values()))
        for name, c in channels.items():
            self.assertTrue({c['min_deg'], c['limit_deg']} <= isolated[name])
            self.assertFalse(valid_target(c, c['min_deg'] - 0.001))

    def test_rejects_collinear_axes_and_duplicate_landmarks(self):
        a, b = self.arm['channels'][:2]
        for sign in (-1, 1):
            b['axis'] = [sign * x for x in a['axis']]
            with self.assertRaisesRegex(ValueError, 'orthogonal'):
                validate_mapping(self.arm)
        self.arm['landmarks'].append(self.arm['landmarks'][0].upper())
        with self.assertRaisesRegex(ValueError, 'landmark'):
            validate_mapping(self.arm)

    def test_asymmetric_limit_must_include_neutral(self):
        for invalid in (-91, 1, False, float('nan')):
            self.arm['channels'][0]['min_deg'] = invalid
            with self.assertRaisesRegex(ValueError, 'min_deg'):
                validate_mapping(self.arm)

    def test_landmarks_detect_opposite_arm_drift(self):
        neutral = dict.fromkeys(self.arm['landmarks'], (0, 0, 0))
        moved = dict(neutral, hand_r=(0, 0, 0.2))
        with self.assertRaisesRegex(ValueError, 'hand_r'):
            check_landmarks(neutral, moved, dict.fromkeys(AXES, 0))

    def test_sensor_verification_uses_measured_angles_and_previous_sample(self):
        channels = [dict(name='elbow_bend', measured_axis_delta_deg=2.0, requested_deg=3.0)]
        sample = dict(format='talos-joint-senses/1.0', angle_deg={'elbow_bend': 2.0},
                      velocity_deg_s={'elbow_bend': 10.0})
        obs = dict(proprioception=dict(joints=sample))
        self.assertEqual(check_joint_sample(obs, channels, {'elbow_bend': 1.0}, 0.1), {'elbow_bend': 2.0})
        sample['angle_deg']['elbow_bend'] = 3.0
        with self.assertRaisesRegex(ValueError, 'rotation'):
            check_joint_sample(obs, channels, {'elbow_bend': 1.0}, 0.1)
        sample['angle_deg']['elbow_bend'] = 2.0
        with self.assertRaisesRegex(ValueError, 'rate'):
            check_joint_sample(obs, channels, None, 0.1)


if __name__ == '__main__':
    unittest.main()
