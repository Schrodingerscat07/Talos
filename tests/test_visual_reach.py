import base64
import io
import unittest

import numpy as np
from PIL import Image, ImageDraw

from talos_brain.visual_reach import EYE, find_target, hand_position, target_from_pixel
from talos_brain.reach_correction import controller, measure


class VisualReachTests(unittest.TestCase):
    def test_goal_updates_from_new_pixels_and_survives_occlusion(self):
        channels = [dict(name=n, min_deg=-15, limit_deg=65) for n in ('shoulder_forward', 'shoulder_out')]
        tracking = controller(channels, 'tracking')
        frozen = controller(channels, 'initial-only')
        for center, expected in [(60, 60), (61, 60), (78, 78), (None, 78)]:
            frame = Image.new('RGB', (160, 120))
            if center is not None:
                ImageDraw.Draw(frame).ellipse((center-3, 47, center+3, 53), fill=(255, 0, 255))
            png = io.BytesIO()
            frame.save(png, format='PNG')
            rgb = dict(width=160, height=120, encoding='png_base64', data=base64.b64encode(png.getvalue()).decode())
            obs = dict(rgb=rgb, proprioception=dict(look_pitch_deg=-52, joints=dict(
                angle_deg={c['name']: 0 for c in channels})))
            tracking.act(obs)
            frozen.act(obs)
            self.assertEqual(tracking.acquisition_pixel, [expected, 50])
            self.assertEqual(frozen.acquisition_pixel, [60, 50])

    def test_late_relocation_fails_halfway_check(self):
        rows = [dict(hand_cm=[x,0,0], target_cm=[goal,0,0], distance_cm=abs(goal-x))
                for x, goal in [(0,20), (5,20), (10,20), (15,30)]]
        with self.assertRaisesRegex(ValueError, 'halfway'):
            measure(rows, moving=True)

    def test_eye_detector_rejects_noise_and_selects_largest_marker(self):
        frame = Image.new('RGB', (160, 120), (120, 115, 110))
        draw = ImageDraw.Draw(frame)
        draw.point((100, 80), fill=(210, 0, 195))
        self.assertIsNone(find_target(frame))
        draw.ellipse((47, 38, 53, 44), fill=(150, 15, 135))
        np.testing.assert_equal(find_target(frame), [50, 41])

    def test_monocular_reconstruction_on_calibrated_surface(self):
        # Independently observed shoulder-forward endpoint from the previous arm sweep.
        hand = hand_position([65, 0])
        np.testing.assert_allclose(hand, [69.0594, -14.6158, 37.2840], atol=.001)
        pitch = np.radians(-52.)
        direction = hand - EYE
        depth = direction @ [np.cos(pitch), 0, np.sin(pitch)]
        y_up = direction @ [-np.sin(pitch), 0, np.cos(pitch)]
        pixel = [79.5 + 80*direction[1]/depth, 59.5 - 80*y_up/depth]
        np.testing.assert_allclose(target_from_pixel(pixel, -52.), hand, atol=.0001)
