"""Versioned, opt-in joint pose diagnostic; independent of learned policies."""
from __future__ import annotations

import math
import re

from .client import Client, ProtocolError


def validate_mapping(value):
    if not isinstance(value, dict):
        raise ValueError('Expected motor mapping object')
    multi_axis = value.get('format') == 'talos-motor-map/1.1'
    fields = {'format', 'body_component', 'channels'}
    if multi_axis:
        fields.add('landmarks')
    if set(value) != fields:
        raise ValueError('Invalid motor mapping fields')
    if (not multi_axis and value['format'] != 'talos-motor-map/1.0') or not isinstance(value['body_component'], str) or not value['body_component']:
        raise ValueError('Unsupported motor map or empty component')
    identifier = re.compile(r'[A-Za-z][A-Za-z0-9_]{0,95}')
    if multi_axis:
        points = value['landmarks']
        if (not isinstance(points, list) or len(points) > 64
                or any(not isinstance(p, str) or not identifier.fullmatch(p) for p in points)
                or len({p.lower() for p in points}) != len(points)):
            raise ValueError('Invalid or duplicate motor landmark')
    channels = value['channels']
    if not isinstance(channels, list) or not 1 <= len(channels) <= 64:
        raise ValueError('Expected 1..64 motor channels')
    names, bone_axes = set(), {}
    for c in channels:
        fields = {'name', 'bone', 'axis', 'limit_deg', 'rate_deg_s'}
        if multi_axis and isinstance(c, dict) and 'min_deg' in c:
            fields.add('min_deg')
        if not isinstance(c, dict) or set(c) != fields:
            raise ValueError('Invalid motor channel fields')
        for key in ('name', 'bone'):
            if not isinstance(c[key], str) or not identifier.fullmatch(c[key]):
                raise ValueError(f'Invalid {key}')
        name = c['name'].lower()
        if name in names:
            raise ValueError('Duplicate channel name')
        names.add(name)
        axis = c['axis']
        if not isinstance(axis, list) or len(axis) != 3 or any(type(x) not in (int, float) or not math.isfinite(x) for x in axis):
            raise ValueError('Axis must contain three finite numbers')
        if not math.isclose(sum(x*x for x in axis), 1, rel_tol=0, abs_tol=0.0001):
            raise ValueError('Axis must have unit length')
        prior = bone_axes.setdefault(c['bone'].lower(), [])
        if prior and not multi_axis:
            raise ValueError('Duplicate bone in 1.0 mapping')
        if any(abs(sum(x*y for x, y in zip(axis, other))) > 0.0001 for other in prior):
            raise ValueError('Axes on a shared bone must be orthogonal')
        prior.append(axis)
        for key, maximum in [('limit_deg', 90), ('rate_deg_s', 360)]:
            if type(c[key]) not in (int, float) or not math.isfinite(c[key]) or not 0 < c[key] <= maximum:
                raise ValueError(f'Invalid {key}')
        if 'min_deg' in c and (type(c['min_deg']) not in (float, int) or not -90 <= c['min_deg'] <= 0):
            raise ValueError('Invalid min_deg')
    return value


def valid_target(channel, value):
    return (type(value) in (int, float) and math.isfinite(value)
            and channel.get('min_deg', -channel['limit_deg']) <= value <= channel['limit_deg'])


class MotorClient:
    """Shares the existing episode clock; never retries uncertain mutations."""
    def __init__(self, client: Client):
        self.client = client
        state = client.request('motor')
        if not state.get('ready'):
            raise ProtocolError(f"Motor unavailable: {state.get('error')}")
        self.mapping = validate_mapping(state['mapping'])

    def reset(self, seed=42):
        return self.client.reset(seed)

    def step(self, targets_deg):
        c = self.client
        if c.episode is None or c.index is None or c.uncertain or c.done:
            raise ProtocolError('Reset required before motor commands')
        channels = {item['name']: item for item in self.mapping['channels']}
        if not isinstance(targets_deg, dict) or set(targets_deg) != set(channels):
            raise ValueError('Supply exactly every configured channel')
        for name, value in targets_deg.items():
            if not valid_target(channels[name], value):
                raise ValueError('Motor target outside configured range')
        result = c.request('motor/step', {'format': 'talos-motor-command/1.0',
                                        'episode_id': c.episode, 'expected_step': c.index,
                                        'targets_deg': targets_deg})
        try:
            c.validate_transition(result)
            if result['episode_id'] != c.episode or result['step_index'] != c.index + 1:
                raise ProtocolError('Unexpected motor response ordering')
        except (ValueError, KeyError, ProtocolError):
            c.uncertain = True
            raise
        c.index = result['step_index']
        c.done = result['terminated'] or result['truncated']
        return result
