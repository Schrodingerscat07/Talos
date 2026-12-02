# Phases and human verification gates

2026-11-25 automated checkpoint. In rendered run `20261124T193533Z_fd3a8818`,
Bob corrected all four right-hand reaches by the next 0.1 s sample. He entered
the relocated sphere 0.4–0.6 s after the jump and held within 0.26–1.92 cm of
its center. The four original-aim controls missed the new center by 10.68–20.22 cm.
The stationary control held its aim. All nine trials replayed offline.
Human review is pending. [Comparison replay](../runs/right_correction/20261124T193533Z_fd3a8818/correction-3.gif)

2026-11-25 human decision. The owner accepted the right-arm control replay
`20261124T170607Z_8124ac73` and requested right-hand correction trials before
the planned human-movement imitation work.

2026-11-24 automated checkpoint. The new bilateral map has 63 body and hand
channels, including seven on each arm. All four additional right-arm axes
passed isolated-direction and held-reach checks in the rendered simulator.
Human review of this increment is pending.
[Right-arm calibration, measurements and replays](BODY_CONTROL_CHECKLIST.md#right-arm-calibration-and-reach-test)

2026-11-24 human decision. The owner approved the four isolated left-arm
reaches in `20261124T143645Z_96f48288` and requested seven-axis right-arm
parity with separate rendered reach tests for the four additional controls.

2026-11-24 human decision. The owner accepted the paired palm-orientation replay
`20261124T142417Z_50242bf6` with “looks good” and requested isolated reaches
using shoulder twist, elbow bend, wrist bend and sideways wrist motion.

2026-11-24 automated checkpoint. Bob reached four stationary targets with
opposite left-forearm roll cues. At each site the two palm orientations were
78.3–78.8° apart across the four sites, with the paired middle-knuckle
endpoints 1.23 mm apart. All twelve trials, including neutral references,
passed offline verification. Human review of the orientation replays is pending.
[Measurements and replays](BODY_CONTROL_CHECKLIST.md#reaching-the-same-target-with-two-palm-orientations)

2026-11-24 automated checkpoint. In four paired trials, Bob corrected his
left-hand reach when the target jumped 12.2–26.7 cm. His hand diverged toward
the new location on the next 0.1 s simulation step and finished 0.21–0.57 cm
from its center. The original-aim controls reached the old site. Replaying the
recorded eye images and joint readings reproduced the commands. Human review
of the new correction replays is pending.
[Correction trials and replays](BODY_CONTROL_CHECKLIST.md#correction-during-a-left-hand-reach)

2026-11-24 human decision. The owner reviewed stationary reach recording
`20261123T211646Z_0ab4a8a0`, said “looks good,” and requested a test of
left-hand correction when the visible target moves halfway through a reach.

2026-11-24 automated checkpoint. Bob reached four stationary visible targets with
his left middle knuckle in 0.5–0.8 simulated seconds. Final center errors were
0.21–0.57 cm. All four matched vision-disabled trials and the blank-scene trial
held the starting pose. The offline check reproduced the recorded commands
from saved policy inputs. Human review of the reach replays is pending.
[Trial design, measurements and replays](BODY_CONTROL_CHECKLIST.md#visually-guided-left-hand-reaching)

2026-11-24 human decision. The owner reviewed the left-arm feedback and
first-person replay `20261123T210753Z_85e1deb1`, said “looks good,” and
requested a test of reaching toward a visible target with the left hand.

2026-11-24 automated checkpoint. Bob's controller can read measured angles and
rates on seven left-arm axes, and its first-person camera shows the hand and
outfit during a forward raise. The rendered sweep passed all 13 live checks.
A scripted controller used joint feedback to reach 25° from two starting
angles and hold the pose. Human review of the new first-person view is pending.
[Replay, trial results and reproduction steps](BODY_CONTROL_CHECKLIST.md#left-arm-feedback-and-first-person-vision)

2026-11-23 human decision. After reviewing the left-arm increment, the owner
replied “everything looks good.” This records a visual PASS for the seven
scripted left-arm movements in `20261123T161753Z_88be2909`. The recording
identifies adapter SHA-256 `559cd64acf553d9501956550c45c1387549ec2fab5f7cc325c1edc033afca13c`.
The next increment is measured joint feedback and first-person hand visibility.

2026-11-23: automated verification completed for the seven-axis left-arm pose
increment and its integration into the combined body and face map. Human
visual review is pending. See the [left-arm recording and measurements](BODY_CONTROL_CHECKLIST.md#left-arm-implementation-and-review).

2026-11-11 human decision: owner replied "pass" to the M3a combined-control
replay `20261111T151237Z_e13cab57`. M3a accepted within its recorded scripted
pose-control scope (55 body/hand bindings, 19 facial bindings with selected
combined expressions). This does not accept physical balance/grasping, learned
movement, other avatars or the remaining M3 features. Capture-time artifacts
remain unchanged; this dated entry records subsequent human acceptance.

2026-11-11: owner said "pass next", authorizing M3a after the accepted M2b
lighting replay. Synchronized 55-channel body/hand and 19-channel facial
control now has rendered evidence in `20261111T151237Z_e13cab57`:
53 frames/265 images, 15 live checks and offline integrity passed. 36 Python
tests passed. Human M3a review is pending; this does not complete all of M3.
See COMBINED_CONTROL.md for API, source provenance, limits and walkthrough.

2026-11-05 human decision: owner replied "pass" to the improved-lighting M2b
replay `20261104T185232Z_04caa652`. M2b accepted within the recorded isolated
facial-control scope. Residual eye shadow and uncalibrated gaze angles remain
limitations; alternate avatars/LODs and integrated body/face control are not
accepted by this decision. Historical capture-time artifacts stay unchanged.

2026-11-05 owner requested improved lighting rather than accepting M2b.
Camera-aligned front fills were built and recorded in
`20261104T185232Z_04caa652` (209 frames, 418 images). Nine live checks and
offline integrity passed; five facial Python tests passed. Brighter facial
detail is visible, with residual eye-socket shadow. M2b human PASS remains
pending; no subsequent control phase has started.

2026-11-05 M2b checkpoint: 16 isolated gaze/brow/lip-corner/cheek bindings have
rendered run `20261104T183311Z_d6e96d81` (209 frames, 418 images), nine live
checks and offline integrity passed. Five facial Python tests passed. Human
review pending; shadowed horizontal gaze, alternate views/LODs and combined
body/face control remain unverified. No human acceptance is inferred.

2026-11-04 human decision: owner replied "pass" to M2a facial replay
`20261104T135916Z_8185e4fc` (independent left/right blinks and jaw opening).
M2a accepted within its recorded diagnostic scope. Dark facial lighting and
unverified side views/alternate LODs remain limitations. Remaining expressions,
gaze and integrated body/face control are not covered by this acceptance.

2026-11-04 human decision: owner replied "pass" to M1d lower-body run
`20261104T062514Z_75733614`. M1d accepted within its diagnostic pose-control
limits. Proceeding to M2a independent blinks and jaw; facial review is pending.

2026-11-04 human decision: owner replied "ok proceed pass" to M1c upper-body
run `20261104T060427Z_d4c5cd80`. M1c accepted. Proceeding to M1d lower-body
pose controls; physical balance/locomotion and M1d human review remain pending.

2026-11-04 human decision: owner replied "pass move to other details" to M1b.
Both recorded hand sweeps are accepted. Proceeding to M1c isolated upper-body
joint control; its human review remains pending.

2026-10-30 human decision: owner replied "pass" to the rendered M1a finger/wrist
demonstration (`20261029T201927Z_77f6e55f`). M1a is accepted. Proceeding to M1b
individual finger-joint sweeps on both hands; M1b human review is pending.

## Current motor-control increment

On 2026-10-29 the owner requested detailed body, individual-finger and facial
control before further brain development. The implementation sequence and
acceptance checks are in [MOTOR_CONTROL.md](MOTOR_CONTROL.md). Initial live rig
discovery is verified structurally; this does not pass an actuator or visual
gate. Body/hand, facial and integrated-control demonstrations each need human
review before advancing to the next motor milestone. Earlier phase acceptance
is not inferred from this new work request.

2026-10-30: the owner explicitly authorized proceeding from M0 with a reusable
mapping for future MetaHumans. M1a (left index proximal joint and wrist) now has
rendered automated evidence and a recorded human walkthrough. Its human visual
PASS was subsequently supplied by the owner (see the decision above);
full hands/body/face require their own verification.

Each phase produces runnable artifacts, automated evidence, known limitations, a human walkthrough, and an explicit pass/fail decision. Automated checks alone never approve a phase. Later features must not begin until the human accepts the preceding gate. Passing a gate reduces risk; it does not guarantee that later integration cannot expose problems. New failures reopen affected gates.

## Phase 1 — Simulation and research interfaces

Deliver: isolated Unreal harness; configurable avatar; bounded movement and look actions; collision; first-person RGB/proprioception/contact observations; reset/step/observe/spec; seeded room variation; ordered experiment records; image integrity checks; portable visual report.

Automated gate:
- C++ module compiles against the installed engine.
- Bob's generated Blueprint class loads and spawns in the live engine.
- Reset returns a fresh episode and zero step; repeated seed/action sequences repeat the supplied kinematic trajectory.
- No input means no kinematic body drift. Collisions stop translation.
- Invalid actions, stale steps, and old episode IDs cannot advance the environment.
- Episode horizon is enforced. Transport uncertainty requires a reset.
- Rendered mode returns valid 160x120 PNGs. NullRHI checks are explicitly structural only.
- Records contain matching actions/observations, seed, protocol, source fingerprint, timestamps, specification, checksums, and completion/failure status.
- Privileged diagnostic positions are kept outside the policy observation.

Human walkthrough:
1. View Bob in the research room; confirm it is the intended avatar and inspect geometry, feet placement, clothing, and rig appearance.
2. Run the scripted diagnostic. Confirm forward/backward/turn/strafe/look behavior and wall contact visually.
3. Inspect report.html: scrub frames, compare the first-person view with the trajectory, and check action/contact changes.
4. Confirm that movement is supplied kinematic control; learned locomotion and interaction are not claimed.
5. Report pass or fail with observed defects. Ask the human explicitly; never infer approval from silence.

Phase status: AUTOMATED CHECKS COMPLETE; READY FOR HUMAN VERIFICATION. Human approval: PENDING. See STATUS.md for the exact run and evidence.

## Phase 2 — Research tasks and extensibility

The human requested a world/animation increment before the remaining task-system work. Current subphase **2A** is the small home, courtyard and workshop, supplied idle/directional gait, a rendered tour and light replay interface. Its human visual gate is in WORLD.md. Continuation authorization and the uncompleted detailed Phase 1 human checklist are recorded in GATE_DECISIONS.md. Passing 2A does not complete Phase 2 or authorize training.

Subphase **2B**, after human acceptance of 2A, adds actual interaction, configurable tasks/rewards, evaluation splits and the extensibility checks below.

Deliver: configurable task/reset/reward/termination providers; physical or explicitly assisted object interaction; multiple tasks; train/validation/test layouts; avatar replacement example; versioned configuration; observation/action compatibility tests. Publish clear supplied-control boundaries.

Human gate: swap an avatar or task without rewriting the client; inspect an interaction and reward trace; confirm no hidden engine state enters observations. Approve the tasks and evaluation split before training.

## Phase 3 — Learning baseline

Deliver: recurrent model-free RL baseline; observation-only policy interface; checkpoints; resumable training; fixed and adaptive evaluation modes; multi-seed metrics; random and scripted baselines. Record any pretraining and demonstrations.

Human gate: inspect unseen-layout trials and learning curves; compare trained, untrained, and scripted behavior; confirm training/evaluation separation and budget reporting.

## Phase 4 — Episodic memory experiment

Deliver: bounded memory and retrieval interface; baseline-matched capacity/interaction comparisons; delayed-observation tasks; retrieval visualizations; memory ablations.

Human gate: inspect remembered events and counterexamples; confirm gains require useful memory rather than extra information or a larger budget.

## Phase 5 — Predictive learning experiment

Deliver: action-conditioned latent world model; uncertainty/calibration diagnostics; planning or imagined-policy-training experiment; predictive-model ablations; unexpected-world-change tests.

Human gate: compare predictions against actual outcomes and inspect failures. Accept the experimental design before interpreting gains as a contribution.

## Phase 6 — Continual learning and contribution

Deliver: sequential task learning; replay/consolidation ablations; forgetting/transfer measures; repeated runs and uncertainty; one clearly isolated candidate contribution; negative results and compute costs.

Human gate: review retention and transfer on held-out tasks, confounds, and baseline fairness. Claims must follow evidence.

## Phase 7 — Reusable research release

Deliver: clean-machine installation test; pinned supported engine/runtime versions; example policy/task/avatar adapters; API/version migration rules; benchmark configurations; reproducibility report; dependency/license inventory; contribution guide; sanitized example run.

Human gate: have another researcher follow the guide and reproduce a reference result. Explicitly approve any publication or external release. Bob's MetaHuman content and personal likeness are not included in a source-only release; asset permissions must be assessed separately.

## Gate decision record

Record the phase, exact build/source fingerprint, artifact/run path, automated results, reviewer, review date, PASS/FAIL, limitations accepted, and requested fixes. A reviewer must be human for human-verification fields. Keep decisions append-only. Reopen a passed phase when interface, physics, sensor, or dependency changes invalidate its evidence.
