"""Reproduce the figure from Figshare 13377506 v2, Dist_Pert/P*/Trajectories.mat."""
import argparse
import csv
import hashlib
import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from scipy.io import loadmat

TIMES = np.arange(0, 1001, 10)
DELAYS = [100, 200, 300]
LABELS = ['M_N','M_NM','M_M','M_MF','M_F'] + [
    f'M_{a}to{b}_{d}' for i,a in enumerate(['N','NM','M','MF','F'])
    for b in ['N','NM','M','MF','F'][i+1:] for d in DELAYS]
SELECT = ['M_M'] + [f'M_MtoF_{d}' for d in DELAYS]


def analyze(root, out):
    out.mkdir(parents=True,exist_ok=True)
    means, counts, hashes = [], [], {}
    for i in range(1,11):
        path = root/f'P{i}.mat'
        if not path.exists(): path = root/f'P{i}'/'Trajectories.mat'
        hashes[path.parent.name+'/'+path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
        mat = loadmat(path,squeeze_me=True,variable_names=['Resampled','Final_Object_Position','__function_workspace__'])
        labels = mat['__function_workspace__'].tobytes().decode('utf-16le',errors='ignore')
        assert ''.join(LABELS) in labels and 'Time (ms)Wrist-X (cm)Wrist-Y (cm)' in labels
        curves, ns = [], []
        for label in SELECT:
            index = LABELS.index(label)
            trials = []
            for a in mat['Resampled'][index]:
                t,xy = a[:,0],a[:,1:3]
                use = (t>=0)&(t<=1000)
                assert np.array_equal(t[use],TIMES) and np.isfinite(xy[use]).all()
                trials.append(np.linalg.norm(xy[use]-xy[t==0],axis=1))
            curves.append(np.mean(trials,axis=0))
            ns.append(len(trials))
        means.append(curves)
        counts.append(ns)
    m = np.array(means)
    colors = ['#25334a','#00766b','#a94b04','#79509c']
    fig, axes = plt.subplots(1,2,figsize=(11,4.7),layout='constrained')
    for i,label in enumerate(['Stayed at 30 cm']+[f'Jump at {d} ms' for d in DELAYS]):
        axes[0].plot(TIMES,m[:,i].mean(axis=0),label=label,color=colors[i],lw=2)
    axes[0].set(xlabel='Time from movement onset (ms)',ylabel='Wrist travel (cm)',title='A   Wrist movement from the start')
    axes[0].legend(frameon=False,fontsize=9)
    rng=np.random.default_rng(2026)
    picks=rng.integers(0,10,(5000,10))
    stats={}
    for i,d in enumerate(DELAYS,1):
        use=(TIMES>=d-100)&(TIMES<=d+600)
        diff=(m[:,i]-m[:,0])[:,use]
        x=TIMES[use]-d
        lo,hi=np.percentile(diff[picks].mean(axis=1),[2.5,97.5],axis=0)
        axes[1].fill_between(x,lo,hi,color=colors[i],alpha=.13)
        axes[1].plot(x,diff.mean(axis=0),color=colors[i],lw=2)
        stats[d]={str(ms):float(diff[:,x==ms].mean()) for ms in [0,200,400,600]}
    axes[1].axvline(0,color='#566',ls='--',lw=1)
    axes[1].axhline(0,color='#566',lw=.7)
    axes[1].set(xlabel='Time from scheduled target jump (ms)',ylabel='Extra wrist travel vs. stationary trials (cm)',title='B   Correction relative to the 30 cm control')
    for ax in axes: ax.spines[['top','right']].set_visible(False);ax.grid(axis='y',alpha=.15)
    fig.suptitle('Human right-hand reaches when the target moves 10 cm farther',fontsize=16)
    fig.savefig(out/'human_correction.png',dpi=165)
    with (out/'participant_means.csv').open('w',newline='') as f:
        w=csv.writer(f);w.writerow(['participant','condition','trials','ms_from_onset','mean_wrist_cm'])
        for p in range(10):
            for j,label in enumerate(SELECT):
                w.writerows((p+1,label,counts[p][j],t,v) for t,v in zip(TIMES,m[p,j]))
    summary=dict(condition_order=SELECT,trials=np.sum(counts,axis=0).tolist(),extra_cm=stats,source_sha256=hashes)
    (out/'summary.json').write_text(json.dumps(summary,indent=2))
    print(summary['trials'],stats)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('input',type=Path);p.add_argument('output',type=Path)
    a=p.parse_args();analyze(a.input,a.output)
