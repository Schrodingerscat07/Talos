import json
import unittest

import numpy as np

from erl.config import ROOT
from erl.motor import validate_mapping
from talos_brain.right_reaches import CUES, NAMES, WORLD_TARGET, isolated_direction, joint_goal, position, stance


class RightReachTests(unittest.TestCase):
    def test_forearm_turn_angle_is_independent_of_bone_length(self):
        t = np.radians(6.)
        before = dict(upperarm_r=[0,0,-10],lowerarm_r=[0,0,0],hand_r=[0,0,25],
                      pinky_01_r=[0,0,26], index_01_r=[2,0,26])
        after = dict(before, index_01_r=[2*np.cos(t),-2*np.sin(t),26])
        self.assertAlmostEqual(isolated_direction(4,[dict(landmarks_cm=p) for p in (before,after)]),6.)

    def test_combined_map_retains_all_other_channels(self):
        def load(name):
            return validate_mapping(json.loads((ROOT/'configs'/name).read_text()))['channels']
        older = load('motor_bob_combined_v1_1.json')
        right = load('motor_bob_right_arm_v1_1.json')
        both = load('motor_bob_bilateral_v1_1.json')
        retained = [c for c in older if c['name'] not in ('right_upper_arm','right_elbow','right_wrist')]
        self.assertEqual(both, retained+right)
        self.assertEqual(len(both),63)
        self.assertEqual(tuple(c['name'] for c in right),NAMES)

    def test_right_target_reachable_with_each_cue_held(self):
        spawn = stance({'world':{}})['world']['spawn_cm']
        target = WORLD_TARGET-spawn
        motor = json.loads((ROOT/'configs/motor_bob_right_arm_v1_1.json').read_text())
        channels = {c['name']:c for c in motor['channels']}
        for index,cue in CUES.items():
            pose = joint_goal(target,index,cue,channels)
            self.assertEqual(pose[index],cue)
            self.assertLess(np.linalg.norm(position(pose)-target),.1)
