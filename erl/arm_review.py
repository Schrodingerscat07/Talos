"""Scripted left-arm poses and independent checks of rendered skeleton landmarks."""
import math


AXES = ('shoulder_forward', 'shoulder_out', 'shoulder_twist', 'elbow_bend',
        'forearm_turn', 'wrist_bend', 'wrist_radial')


def sequence(mapping):
    channels = {channel['name']: channel for channel in mapping['channels']}
    if set(channels) != set(AXES):
        raise ValueError('Arm review requires the calibrated seven-axis left-arm map')
    neutral = dict.fromkeys(AXES, 0)
    previous = neutral
    poses = []
    for name in AXES:
        channel = channels[name]
        for angle in (channel['limit_deg'], channel['min_deg']):
            poses.append((dict(neutral, **{name: angle}), name.replace('_', ' ')))
            poses.append((neutral, 'Neutral'))
    poses.append((dict(zip(AXES, (30, 35, 20, 50, 25, 15, 10))), 'Combined'))
    poses.append((neutral, 'Neutral'))
    for pose, label in poses:
        steps = max(1, math.ceil(max(abs(pose[k] - previous[k]) for k in AXES) / 10))
        for i in range(1, steps + 1):
            yield {k: previous[k] + (pose[k] - previous[k]) * i / steps for k in AXES}, label
        yield dict(pose), label
        previous = pose


def difference(a, b):
    return tuple(x - y for x, y in zip(a, b))


def unit(v):
    length = math.hypot(*v)
    if length < 1e-8:
        raise ValueError('Degenerate arm landmark geometry')
    return tuple(x / length for x in v)


def dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def cross(a, b):
    x, y, z = a
    u, v, w = b
    return (y*w - z*v, z*u - x*w, x*v - y*u)


def bend(points):
    upper = unit(difference(points['lowerarm_l'], points['upperarm_l']))
    lower = unit(difference(points['hand_l'], points['lowerarm_l']))
    return math.degrees(math.acos(max(-1, min(1, dot(upper, lower)))))


def signed_turn(before, after, axis):
    # Observe the rotation of a transverse hand/forearm marker about the shaft.
    a, b = unit(cross(axis, before)), unit(cross(axis, after))
    return math.degrees(math.atan2(dot(axis, cross(a, b)), dot(a, b)))


def check_landmarks(neutral, points, targets):
    """Return a measured signed movement for isolated poses, reject wrong direction."""
    if set(points) != set(neutral) or any(len(p) != 3 or not all(map(math.isfinite, p)) for p in points.values()):
        raise ValueError('Missing or nonfinite arm landmarks')
    for bone in ('upperarm_l', 'upperarm_r', 'lowerarm_r', 'hand_r'):
        if math.dist(neutral[bone], points[bone]) > 0.05:
            raise ValueError(f'Unexpected motion at fixed landmark {bone}')
    active = [name for name, value in targets.items() if value]
    if not active:
        if max(math.dist(neutral[k], points[k]) for k in neutral) > 0.05:
            raise ValueError('Landmarks did not return to neutral')
        return
    if len(active) != 1:
        return
    name = active[0]
    elbow = 'lowerarm_l'
    wrist = 'hand_l'
    distal = 'middle_01_l'
    forearm = unit(difference(neutral[wrist], neutral[elbow]))
    upper = unit(difference(neutral[elbow], neutral['upperarm_l']))
    along_hand = unit(difference(neutral[distal], neutral[wrist]))
    across_hand = difference(neutral['index_01_l'], neutral['pinky_01_l'])
    palm = unit(cross(across_hand, along_hand))
    radial = unit(cross(along_hand, palm))
    stationary = []
    if name not in ('shoulder_forward', 'shoulder_out'):
        stationary.append(elbow)
    if name in ('forearm_turn', 'wrist_bend', 'wrist_radial'):
        stationary.append(wrist)
    for bone in stationary:
        if math.dist(neutral[bone], points[bone]) > 0.05:
            raise ValueError(f'{name} displaced {bone}')
    if name == 'shoulder_forward':
        movement = points[elbow][0] - neutral[elbow][0]
    elif name == 'shoulder_out':
        movement = neutral[elbow][1] - points[elbow][1]
    elif name == 'shoulder_twist':
        movement = signed_turn(forearm, difference(points[wrist], points[elbow]), upper)
    elif name == 'elbow_bend':
        movement = bend(points) - bend(neutral)
    elif name == 'forearm_turn':
        movement = signed_turn(across_hand, difference(points['index_01_l'], points['pinky_01_l']), forearm)
    else:
        movement = dot(difference(points[distal], neutral[distal]), palm if name == 'wrist_bend' else radial)
    if not math.isfinite(movement) or math.copysign(1, targets[name]) * movement < 0.3:
        raise ValueError(f'{name} commanded {targets[name]:g}°, landmark movement {movement:.3f}')
    return movement
