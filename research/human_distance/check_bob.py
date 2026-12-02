"""Validate all five distance schedules on a rendered Bob, prior to any training."""
import argparse
import io
import json
from pathlib import Path

import numpy as np
from PIL import Image
from erl.manage import client_for
from erl.motor import MotorClient
from erl.recorder import checked_png
from talos_brain.visual_reach import find_target


def run(instance,out):
    client=client_for(instance)
    assert client.spec()['reach_task']=='talos-human-distance/1.0'
    motor=MotorClient(client); records=[]
    for seed in range(5):
        trans=motor.reset(seed=seed)
        angles=dict(trans['observation']['proprioception']['joints']['angle_deg'])
        trace=[]
        for step in range(8):
            debug=trans['privileged']; wrist=debug['motor']['landmarks_actor_cm']['hand_r']
            with Image.open(io.BytesIO(checked_png(trans['observation']['rgb']))) as img:
                pixel=find_target(img.convert('RGB'))
            trace.append(dict(step=step,wrist=wrist,center=debug['reach_target_actor_cm'],
                              pixel=None if pixel is None else pixel.tolist()))
            if step<7:
                # One still tick, followed by a reproducible open-loop movement.
                if step>=1: angles['right_shoulder_forward']+=3
                angles={n:float(np.clip(angles[n],c['min_deg'],c['limit_deg'])) for c in motor.mapping['channels'] for n in [c['name']]}
                trans=motor.step(angles)
        w=np.array([r['wrist'] for r in trace]); c=np.array([r['center'] for r in trace])
        onset=int(np.flatnonzero(np.linalg.norm(w-w[0],axis=1)>.1)[0])
        jumps=(1+np.flatnonzero(np.linalg.norm(np.diff(c,axis=0),axis=1)>.1)).tolist()
        assert jumps==([onset+seed] if 0<seed<4 else [])
        assert trace[0]['pixel'] is not None
        if jumps:
            j=jumps[0]; np.testing.assert_allclose(c[j]-c[j-1],[10,0,0],atol=1e-4)
            assert trace[j]['pixel'] is not None and trace[j]['pixel']!=trace[j-1]['pixel']
        records.append(dict(seed=seed,onset=onset,jumps=jumps,frames=trace))
    np.testing.assert_allclose(np.subtract(records[4]['frames'][0]['center'],records[0]['frames'][0]['center']),[10,0,0],atol=1e-4)
    out.write_text(json.dumps(records,indent=2));print([(r['seed'],r['onset'],r['jumps']) for r in records])


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--instance',required=True);p.add_argument('--output',type=Path,required=True)
    args=p.parse_args();run(args.instance,args.output)
