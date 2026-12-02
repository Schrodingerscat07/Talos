# Human reach correction study 01
Recorded 25 November 2026, after descriptive inspection of the human cohort and before fitting any controller. This is a dated project prediction record. An independent confirmation would require new data.

## Question and experimental unit

When a grasp target recedes during a reach, can a circuit model predict how the wrist trajectory changes, and which experimental interference changes that response? A participant is the independent unit. Repeated reaches from one person share that person's anatomy and movement habits. More trials improve that person's estimated curve; they do not create more people.

## Reading the human result

In everyday language, compare two reaches that set off for the same object. In one, the object stays put. In the other, it moves farther away while the hand is travelling. Subtract the normal travel distance from the jump-trial distance at the same time. Positive values mean that the wrist has travelled farther on the jump trials. The two observations come from different trials, so their difference is an estimate of what the jump changed.

Technically, use Furmanek et al., Figshare 13377506 v2, Full_Dataset/Dist_Pert/P1 through P10, Trajectories.mat. The analysis selects M_M (stationary middle) and the three M_MtoF conditions. Medium denotes object size; middle and far denote distance. We verify the published MATLAB labels in each participant file. For each trial compute sqrt((X-X0)^2+(Y-Y0)^2) from the two horizontal wrist-marker coordinates, where zero is the exported movement-onset sample. This is straight-line displacement from the start, not cumulative path length. Distances are in cm. All selected traces cover 0–1000 ms on the exported 10 ms grid. Use the authors' processed trajectories; no additional smoothing or time warping. Their original optical acquisition was 75 Hz. Interpolation to 100 Hz produces a common grid, without increasing the original temporal information.

Average trials within person and condition, then average the ten people equally. Subtract each person's stationary mean from their jump mean. Align the difference to the scheduled jump by subtracting 100, 200 or 300 ms from movement time. Give stationary controls the corresponding comparison time. The shaded bands are pointwise 95% participant-bootstrap intervals (5,000 draws, seed 2026): repeatedly draw ten entire participants with replacement and recompute the mean. They describe uncertainty in the average at each plotted time, not the range of individual reactions or a simultaneous significance test. Differences already present at jump time and the processing of the event clock make a first crossing of zero an unreliable estimate of neural latency. The underlying start switch and manually corrected trajectory onset can differ. Scheduled target timing is not a measurement of display latency.

## Bob's task and scope of comparison

The reference task places a 5.5 cm wide, 8 cm high, 2.5 cm deep virtual block at 30 cm, then moves it to 40 cm at 100, 200 or 300 ms after movement onset. Include stationary 30 and 40 cm controls. Bob's fixture measures horizontal distance from the initial thumb/index distal-bone midpoint along the avatar's forward direction and raises the center by half the block height. At reset his right elbow is bent and his arm is held in a reproducible start pose. His wrist marker is the hand-bone origin. His onset proxy is the first sample displaced more than 1 mm from the initial wrist. A one-tick delay is 100 ms. The smoke test uses identical scripted commands to isolate the timing and geometry of the fixture. Its movements are not human imitation scores.

The human participants sat at a table, released a switch and closed thumb and index finger around a virtual object. Bob currently has a different starting posture, monoscopic vision, an ideal joint sensor, a coarse motor clock, and no matched peg, calibrated skin-marker offsets, table support, pinch detection or grasp termination. The fixture reproduces the transport perturbation subset. Before claiming a quantitative cross-species or human/Bob latency match: register the human marker frame to Bob, reproduce the supported starting pose, match onset and endpoint definitions, instrument actual presentation time and reduce Bob's physics/sensor interval (suggested engineering target 10 ms or finer with a convergence check). Do not interpolate a 100 ms controller trace and call that a finer experiment.

## Predictions locked before training

Use identical sensory inputs, action limits, participant splits, budget and delays for a generic recurrent network and a structured network. A recurrent network keeps a learned memory between samples. The structured model restricts which signals each component receives. Only the scorer can see the simulator's exact target and skeletal coordinates. The existing scripted IK controller is an engineering baseline. Inverse kinematics means computing joint settings for a desired hand position. Behavioral agreement by itself cannot identify a unique circuit.

| Candidate and simple meaning | Information route and intervention | Prediction and potential falsifier |
|---|---|---|
| Posterior parietal goal update: “Where should my hand go now?” | Visual goal and estimated hand position feed a recurrent task-error representation. Briefly interrupt its outgoing update around a jump; use a sham interruption and a matched interruption on stationary trials. | Larger delay/reduction of jump-minus-static wrist displacement with goal interruption than sham, with a smaller effect on ordinary stationary reaches. An equal global slowdown would weaken the selective goal-update account. |
| Cerebellar state prediction: “Where has my own hand got to?” | A forward model receives an efference copy (a copy of the outgoing command) and predicts future proprioception (joint position and motion sense). During a brief visual hand occlusion keep the target visible. Remove the command copy, keeping the rest of the architecture intact. | Relative to the intact model, hand-state errors and signed directional errors should grow with movement during the gap, including on stationary-target trials. A selective effect only when the target jumps, with no occlusion-by-command-copy interaction, would weaken this account. A separate across-trial visual-offset/removal experiment would test adaptation and aftereffects. |
| Motor cortex and downstream feedback: “Which joints must work together?” | Compare a recurrent output network receiving cross-joint feedback with a size-matched network restricted to independent joints. Later apply an elbow torque pulse while the target remains still. | Cross-joint feedback should better predict a coordinated shoulder response and early shoulder/elbow muscle activity. Equal prediction by independent-joint controllers weakens the proposed role. Bob needs inertial arm dynamics and muscle or torque actuators for this test. Virtual target jumps alone cannot settle it. |

An ablation is a controlled removal or interruption of a model component. It is a hypothesis test, not a literal recreation of a brain injury or stimulation experiment. A sham keeps the experimental procedure while leaving the tested signal available. The three circuit functions can coexist; compare the pattern of effects across tasks. The public dataset supplies movement and EMG (electrical activity associated with muscle activation), not recordings from these three brain regions or the proposed disruption trials. EMG can constrain motor output; it cannot assign the computation to one brain area.

## Evaluation before fitting

Primary descriptive outcome: paired extra wrist displacement at 400 ms after the scheduled jump. Secondary outcomes: whole-curve error in cm, peak wrist speed and its timing, and extra travel at 200 and 600 ms. Fit participants separately from validation participants; use nested leave-one-participant-out evaluation, with preprocessing and hyperparameter selection inside training folds. Hold out the 300 ms jump from fitting for a timing-generalization test. The human summary here already includes all ten people and all three timings; these tests assess prediction on withheld examples, not blind discovery. Reserve new intervention data for genuine confirmation. Report per-person results, multiple initialization seeds, uncertainty, and all failed predictions. Preregister a latency estimator and check sensitivity to filtering and onset alignment before reporting reaction times.

## Reproduction

Obtain Full_Dataset.zip, version 2, from [the public deposit](https://doi.org/10.6084/m9.figshare.13377506.v2). Extract the Dist_Pert participant directories and run:

    python research/human_distance/analyze.py <Dist_Pert-directory> runs/human_distance

The figure, participant-level CSV and summary with SHA-256 source fingerprints are written there. The original study and authors' code explain acquisition and processing. [Study](https://pmc.ncbi.nlm.nih.gov/articles/PMC8782875/) · [Processing code](https://github.com/tuniklab/scientific-data)

Build the Unreal adapter, then use the existing calibrated right-arm profile:

    python -m erl.manage launch --profile local/bob_right_arm_reach.json --instance bob-human-distance --port 8792 --offscreen --motor-map configs/motor_bob_right_arm_v1_1.json --motor-senses --human-distance
    python -m erl.cli wait --instance bob-human-distance --wait-seconds 420
    python -m research.human_distance.check_bob --instance bob-human-distance --output runs/human_distance/bob_fixture.json
    python -m erl.manage stop --instance bob-human-distance

## Circuit evidence

[Human parietal perturbation during target updating](https://pubmed.ncbi.nlm.nih.gov/10448222/) · [Human cerebellar perturbation during state estimation](https://pubmed.ncbi.nlm.nih.gov/18044990/) · [Multi-joint fast feedback in primates](https://www.nature.com/articles/nature10436). The table states proposed model predictions informed by these experiments.

## Observed human benchmark

The analysis included 716 stationary reaches and 128, 128 and 127 outward-jump reaches across ten participants. Values below are paired participant means in cm. Each column uses time since the scheduled jump.

| Jump after onset | At jump | 200 ms later | 400 ms later | 600 ms later |
|---|---:|---:|---:|---:|
| 100 ms | -0.08 | -0.72 | 0.68 | 5.27 |
| 200 ms | -0.34 | -0.41 | 1.88 | 6.69 |
| 300 ms | -0.87 | -0.81 | 2.27 | 7.25 |

For the 200 ms condition, a value of 1.88 cm at +400 ms means that 600 ms into the reach the wrist was on average 1.88 cm farther from its starting point than on stationary trials. At equal time after the jump the three conditions are at different stages of the reach. Comparing their heights alone cannot establish which stimulus evoked the fastest response.

[Rendered plot](../../runs/human_distance/human_correction.png) · [Participant curves](../../runs/human_distance/participant_means.csv) · [Numerical summary and input hashes](../../runs/human_distance/summary.json)
