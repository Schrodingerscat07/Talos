"""Finite rendered actuator acceptance test. Does not train or run a brain."""
from __future__ import annotations

import argparse
from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import time
import uuid

from .client import Action, ProtocolError
from .cli import runtime_provenance
from .manage import client_for
from .motor import MotorClient
from .recorder import checked_png


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def checks(client, motor):
    zero = {c['name']: 0 for c in motor.mapping['channels']}
    motor.reset()
    def rejected(payload, code):
        before = client.request('motor')
        try:
            client.request('motor/step', payload)
        except ProtocolError as exc:
            assert f'HTTP {code}:' in str(exc), str(exc)
        else:
            raise AssertionError('Invalid motor command was accepted')
        after = client.request('motor')
        assert before == after, 'Rejected command changed state'
    base = {'format': 'talos-motor-command/1.0', 'episode_id': client.episode,
            'expected_step': client.index, 'targets_deg': zero}
    key = next(iter(zero))
    for value in (True, 1000):
        bad = deepcopy(base); bad['targets_deg'][key] = value
        rejected(bad, 400)
    bad = deepcopy(base); bad['targets_deg']['unknown'] = 0; rejected(bad, 400)
    bad = deepcopy(base); bad['expected_step'] = 1; rejected(bad, 409)
    motor.reset()
    base.update(episode_id=client.episode, expected_step=client.index)
    bad = deepcopy(base); bad['targets_deg'][key] = motor.mapping['channels'][0]['limit_deg']; rejected(bad, 400)
    try:
        client.step(Action())
    except ProtocolError as exc:
        assert 'HTTP 409:' in str(exc)
    else:
        raise AssertionError('Navigation and motor both own the clock')
    motor.reset()
    targets = dict(zero); targets[key] = 10
    moved = motor.step(targets)['privileged']['motor']
    time.sleep(0.4)
    held = client.request('motor')
    assert moved == held, 'Pose did not persist between engine ticks'
    reset = motor.reset()['privileged']['motor']
    assert all(abs(c['measured_axis_delta_deg']) < 1 for c in reset['channels']), reset
    return {'invalid_boolean': True, 'invalid_range': True, 'unknown_channel': True,
            'stale_step': True, 'rate_limit': True, 'exclusive_control': True,
            'persistence': True, 'neutral_reset': True}


def write_report(path, frames, *, arm=False):
    data = json.dumps(frames).replace('<', '\\u003c')
    template = '''<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Talos · Hand control</title><style>
body{margin:0;background:#f6f8fb;color:#233148;font:16px system-ui,sans-serif}
main{max-width:1000px;margin:40px auto;padding:0 22px}h1{font-size:32px;margin:8px 0}
.muted{color:#607087}section{background:white;border:1px solid #dde4ee;border-radius:16px;padding:20px;margin:20px 0}
img{width:100%;max-width:640px;display:block;margin:auto;border-radius:10px}
button{background:#e7eefb;color:#244168;border:0;border-radius:8px;padding:10px 18px;cursor:pointer}
input{width:100%;margin:20px 0}table{width:100%;border-collapse:collapse}td,th{text-align:left;padding:10px 5px;border-bottom:1px solid #edf0f5}
@media(max-width:600px){main{margin:20px auto}table{font-size:13px}section{padding:12px}}
</style><main><span class="muted">TALOS / MOTOR INTERFACE / M1a</span>
<h1>Finger & wrist control</h1><p class="muted">Recorded Unreal movement. Scripted commands, fixed idle pose, no learning or grasp physics. Human review pending.</p>
<section><img id="frame" alt="Unreal close-up of the controlled hand"><input aria-label="Recorded frame" id="scrub" type="range" min="0" step="1" value="0">
<button id="play">Play</button> <span id="caption"></span></section>
<section><table><thead><tr><th>Channel</th><th>Requested</th><th>Measured</th></tr></thead><tbody id="values"></tbody></table>
<p class="muted">Degrees relative to the captured neutral pose. Inspect finger direction, wrist deformation and neutral reset. Counts of bones do not imply verified controls.</p></section></main>
<script>const frames=DATA;const slider=document.querySelector('#scrub');slider.max=frames.length-1;
function draw(){const f=frames[Number(slider.value)];document.querySelector('#frame').src=f.image;document.querySelector('#caption').textContent=`${f.label} · frame ${f.step}`;
const rows=document.querySelector('#values');rows.replaceChildren();for(const c of f.channels){const tr=document.createElement('tr');for(const v of [c.name,c.requested_deg.toFixed(1)+'°',c.measured_axis_delta_deg.toFixed(1)+'°']){const td=document.createElement('td');td.textContent=v;tr.append(td)}rows.append(tr)}}
let timer;slider.oninput=draw;document.querySelector('#play').onclick=()=>{if(timer){clearInterval(timer);timer=null;document.querySelector('#play').textContent='Play'}else{document.querySelector('#play').textContent='Pause';timer=setInterval(()=>{slider.value=(Number(slider.value)+1)%frames.length;draw()},180)}};draw();</script></html>'''
    upper=frames and any(c['bone']=='head' for c in frames[0]['channels'])
    lower=frames and any(c['bone']=='pelvis' for c in frames[0]['channels'])
    stage='M1d' if lower else ('M1c' if upper else ('M1b' if frames and len(frames[0]['channels'])>2 else 'M1a'))
    if lower: template=template.replace('Finger & wrist control','Lower-body joint control').replace('Hand control','Lower-body control').replace('Unreal close-up of the controlled hand','Unreal full-body pose diagnostic').replace('Inspect finger direction, wrist deformation and neutral reset.', 'Inspect hips, knees, ankles, toes and neutral return. Foot contact and balance are not constrained in this pose test.')
    if upper: template=template.replace('Finger & wrist control','Upper-body joint control').replace('Hand control','Upper-body control').replace('Unreal close-up of the controlled hand','Unreal view of the controlled avatar').replace('Inspect finger direction, wrist deformation and neutral reset.', 'Inspect shoulders, elbows, spine, neck, head and neutral reset.')
    if arm:
        stage = 'Left arm'
        template = (template.replace('Finger & wrist control', 'Left arm · seven movements')
                    .replace('Hand control', 'Left arm control')
                    .replace('Unreal close-up of the controlled hand', 'Bob moving his left arm')
                    .replace('Inspect finger direction, wrist deformation and neutral reset.',
                             'Inspect each movement, the combined pose and the return to neutral.'))
        template = template.replace('<section><img', '<section><label>Jump to a pose <select id="pose"></select></label><img')
        template = template.replace('let timer;', """
const poses = document.querySelector('#pose');
for (let i = 0; i < frames.length; i++) {
  const f = frames[i];
  if (i + 1 < frames.length && frames[i + 1].label === f.label) continue;
  if (f.label === 'Neutral' && i !== 0 && i !== frames.length - 1) continue;
  const active = f.channels.filter(c => c.requested_deg !== 0);
  const amount = active.length === 1 ? ' (' + active[0].requested_deg + '°)' : '';
  poses.add(new Option(f.label + amount + ' · frame ' + i, i));
}
poses.onchange = () => { slider.value = poses.value; draw(); };
let timer;""")
    if frames and 'ego' in frames[0]:
        template = template.replace('<img id="frame"', '<div class="views"><figure><figcaption>Bob’s first-person input · 160 × 120</figcaption><img id="ego" alt="Bob’s view"></figure><figure><figcaption>Observer view</figcaption><img id="frame"')
        template = template.replace('><input aria-label="Recorded frame"', '></figure></div><input aria-label="Recorded frame"')
        template = template.replace('</style>', '.views{display:grid;grid-template-columns:1fr 1fr;gap:12px}.views figure{margin:12px 0}.views figcaption{margin:4px 0}#ego{image-rendering:pixelated}@media(max-width:600px){.views{grid-template-columns:1fr}}</style>')
        template = template.replace("document.querySelector('#frame').src=f.image;", "document.querySelector('#frame').src=f.image;document.querySelector('#ego').src=f.ego;")
        template = template.replace('<th>Measured</th>', '<th>Policy angle</th><th>Policy rate</th>')
        template = template.replace("c.measured_axis_delta_deg.toFixed(1)+'°'", "f.joints.angle_deg[c.name].toFixed(1)+'°',f.joints.velocity_deg_s[c.name].toFixed(1)+'°/s'")
    (path/'report.html').write_text(template.replace('M1a',stage).replace('DATA', data), encoding='utf-8')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--instance', default='bob-motor')
    parser.add_argument('--runs', type=Path, default=Path('runs/motor'))
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--sweep-all', action='store_true', help='Isolate every configured channel then combine finger joints')
    mode.add_argument('--arm-sweep', action='store_true', help='Check calibrated left arm rotations and anatomical landmark movement')
    parser.add_argument('--combined-deg', type=float, default=10, help='Magnitude of the final combined pose sweep')
    args = parser.parse_args()
    client = client_for(args.instance)
    spec = client.spec()
    if not spec.get('ready') or not spec.get('rgb_available'):
        raise RuntimeError('A ready rendered motor instance is required')
    motor = MotorClient(client)
    arm_commands = []
    if args.arm_sweep:
        from .arm_review import check_landmarks, sequence as arm_sequence
        arm_commands = list(arm_sequence(motor.mapping))
        if spec['max_steps'] < len(arm_commands):
            raise ValueError('Profile horizon too short for arm sweep')
    if not args.sweep_all and not args.arm_sweep and [c['name'] for c in motor.mapping['channels']] != ['left_index_proximal', 'left_wrist']:
        raise RuntimeError('This finite acceptance sequence requires the two-channel hand template')
    path = args.runs/(datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'_'+uuid.uuid4().hex[:8])
    (path/'frames').mkdir(parents=True)
    provenance = runtime_provenance(args.instance)
    provenance.update(policy='scripted_motor_acceptance_v1', learning=False,
                      assistance=['frozen supplied idle pose', 'local joint offsets', 'avatar post-process', 'LOD0'])
    if spec.get('motor_senses'):
        provenance['assistance'].extend(['downward first-person camera, selected body and avatar clothing visible',
                                         'ideal evaluated joint angles and 0.1-second finite differences'])
    source = Path(provenance['source_bundle']['path'])
    (path/'source.zip').write_bytes(source.read_bytes())
    provenance['source_bundle']['path'] = 'source.zip'
    manifest = {'format': 'talos-motor-run/1.0', 'status': 'running', 'human_review': 'pending',
                'spec': spec, 'provenance': provenance}
    def save_manifest():
        (path/'manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    save_manifest()
    frames=[]
    previous_angles = None
    neutral_landmarks = {}
    try:
        manifest['checks'] = checks(client, motor)
        (path/'rig.json').write_text(json.dumps(client.request('rig'), indent=2))
        with (path/'transitions.jsonl').open('w', encoding='utf-8') as stream:
            def record(transition, targets, label):
                nonlocal previous_angles
                row=deepcopy(transition)
                for holder, key, prefix, size in [(row['observation'],'rgb','ego',(160,120)),
                                                  (row['privileged'],'observer_rgb','hand',(640,480))]:
                    png=checked_png(holder[key],size)
                    name=f"frames/{prefix}_{row['step_index']:04d}.png"
                    (path/name).write_bytes(png)
                    holder[key]={'path':name,'sha256':hashlib.sha256(png).hexdigest()}
                row['motor_action']=targets; row['label']=label
                stream.write(json.dumps(row,allow_nan=False)+'\n'); stream.flush()
                state = row['privileged']['motor']
                channels=state['channels']
                frames.append({'step':row['step_index'],'image':row['privileged']['observer_rgb']['path'],
                               'label':label,'channels':channels})
                if spec.get('motor_senses'):
                    from .motor_verify import check_joint_sample
                    previous_angles = check_joint_sample(row['observation'], channels, previous_angles, spec['step_seconds'])
                    frames[-1].update(ego=row['observation']['rgb']['path'], joints=row['observation']['proprioception']['joints'])
                for c in channels:
                    if not abs(c['measured_axis_delta_deg']-c['requested_deg'])<=1:
                        raise AssertionError(f"Pose mismatch: {c}")
                if args.arm_sweep:
                    points = state['landmarks_actor_cm']
                    if targets is None:
                        neutral_landmarks.update(points)
                    else:
                        check_landmarks(neutral_landmarks, points, targets)
            record(motor.reset(),None,'Neutral')
            for targets, label in arm_commands:
                record(motor.step(targets), targets, label)
                # At the negative endpoint a further degree is within the rate
                # budget but must fail the asymmetric position limit atomically.
                channel = motor.mapping['channels'][0]
                if targets[channel['name']] == channel['min_deg'] and 'asymmetric_limit' not in manifest['checks']:
                    before = client.request('motor')
                    invalid = dict(targets)
                    invalid[channel['name']] -= 1
                    try:
                        client.request('motor/step', dict(format='talos-motor-command/1.0', episode_id=client.episode,
                                                          expected_step=client.index, targets_deg=invalid))
                    except ProtocolError as exc:
                        if 'HTTP 400:' not in str(exc):
                            raise
                    else:
                        raise AssertionError('Native adapter accepted a target below the minimum')
                    if client.request('motor') != before:
                        raise AssertionError('Rejected arm target changed motor state')
                    manifest['checks']['asymmetric_limit'] = True
            if args.sweep_all:
                zero={c['name']:0 for c in motor.mapping['channels']}
                for name in zero:
                    for value in (10,0,-10,0):
                        targets=dict(zero); targets[name]=value
                        for _ in range(2): record(motor.step(targets),targets,name)
                for value in (args.combined_deg,0,-args.combined_deg,0):
                    targets={name:(0 if name.endswith('_wrist') else value) for name in zero}
                    for _ in range(2): record(motor.step(targets),targets,'Combined configured joints')
            sequence=[]
            for v in [10,20,30,20,10,0,-10,-20,-30,-20,-10,0]:
                sequence.extend([(v,0,'Index finger')]*3)
            for v in [10,20,25,15,5,0,-10,-20,-25,-15,-5,0]:
                sequence.extend([(0,v,'Wrist')]*3)
            for v in [10,20,10,0]:
                sequence.extend([(v,v,'Combined')]*3)
            for finger,wrist,label in ([] if args.sweep_all or args.arm_sweep else sequence):
                targets={'left_index_proximal':finger,'left_wrist':wrist}
                record(motor.step(targets),targets,label)
        manifest['status']='completed'
        manifest['checks']['evaluated_pose_matches_targets']=True
        if spec.get('motor_senses'):
            manifest['checks']['policy_angles_and_rates_match_measurements'] = True
        if args.arm_sweep:
            manifest['checks']['isolated_landmark_direction_and_neutral'] = True
            manifest['checks']['opposite_arm_stayed_fixed'] = True
    except BaseException as exc:
        manifest.update(status='failed',error=str(exc))
        raise
    finally:
        manifest['frames']=len(frames)
        write_report(path,frames,arm=args.arm_sweep) if frames else None
        manifest['files']={p.relative_to(path).as_posix():digest(p) for p in sorted(path.rglob('*')) if p.is_file() and p.name != 'manifest.json'}
        save_manifest()
    print(json.dumps({'run':str(path.resolve()),'frames':len(frames),'checks':manifest['checks']},indent=2))


if __name__ == '__main__':
    main()
