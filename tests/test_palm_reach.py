import math
import unittest

from talos_brain.palm_reach import CUES, STEPS, score


def sample(angle, height):
    x, y = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    hand = [0, 0, height]
    return dict(target_cm=[0,0,10], hand_cm=hand, distance_cm=abs(10-height), landmarks_cm={
        'lowerarm_l': [0,0,height-4], 'hand_l': [0,0,height-2], 'middle_01_l': hand,
        'index_01_l': [x,y,height], 'pinky_01_l': [-x,-y,height]})


class PalmReachTests(unittest.TestCase):
    def test_position_alone_cannot_pass_opposite_cues(self):
        trials = {cue: [sample(0,0)] + [sample(cue,10) for _ in range(STEPS)] for cue in CUES}
        self.assertTrue(score(trials)['passed'])
        trials[-40] = trials[40]
        self.assertFalse(score(trials)['passed'])

    def test_both_orientations_must_hold_the_target(self):
        trials = {cue: [sample(0,0)] + [sample(cue,10) for _ in range(STEPS)] for cue in CUES}
        trials[40][-2] = sample(40,14)
        self.assertFalse(score(trials)['passed'])
