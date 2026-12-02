# Bob's body control checklist for human motor research

Research proposal, 23 November 2026. The first question is whether Bob can learn to see a target, move a limb toward it, sense where the limb actually went, and correct the movement. Later experiments can ask whether he coordinates his eyes, hands, posture and steps in ways that predict measured human behavior.

## What the fly studies give us

Google Research, Janelia and collaborators reconstructed the wiring of a male fruit fly's brain and nerve cord, encompassing 166,691 neurons. In separate work, Shiu and colleagues used fly wiring and a neuron model to predict responses to sensory stimulation and tested specific predictions about feeding circuits. The part we can adopt is the experimental method. Choose a behavior, specify how sensation drives action, change one input and compare the model's response with an animal or human measurement. [Male fly wiring study](https://research.google/pubs/sexual-dimorphism-in-the-complete-connectome-of-the-drosophila-male-central-nervous-system/) · [Fly sensory circuit study](https://doi.org/10.1038/s41586-024-07763-9)

The Harvard and Google human reconstruction covers about one cubic millimeter of temporal cortex. It cannot supply the wiring for Bob's vision, spinal cord and arm. A feasible aim for Talos is a **human-inspired model of sensorimotor learning**. Claims about human brain mechanisms would need independent neural evidence as well as agreement with human behavior. [Human cortex reconstruction](https://research.google/pubs/a-connectomic-study-of-a-petascale-fragment-of-human-cerebral-cortex/)

## Baseline before the left-arm increment

Bob has 55 single-axis body and hand bindings and 19 facial curves. They work together over a frozen idle pose. His existing navigation policy uses four separate commands with supplied walking animations. The policy sees first-person RGB and a few movement signals. His avatar is hidden from that camera, measured joint rotations are privileged diagnostics, and the facial readback measures animation curves. The current 0.1-second command interval also limits which timing differences we can measure. [Combined control](COMBINED_CONTROL.md) · [Observation and action protocol](PROTOCOL.md)

## Left arm implementation and review

The owner visually accepted the left-arm sweep on 23 November 2026 with
“everything looks good.” The pending status below describes capture time.

The first movement increment adds seven independent components on Bob's left arm. The table gives signed offsets in degrees from his supplied idle. The rendered test swept each component to both endpoints. It also applied a simultaneous seven-component pose. These are calibrated test ranges for this avatar and idle clip.

| Positive movement | Rig bone | Tested offsets |
|---|---|---|
| Raise arm forward | Upper arm | −25° to +65° |
| Raise arm sideways | Upper arm | −12° to +70° |
| Twist about shoulder-to-elbow axis | Upper arm | −30° to +30° |
| Bend elbow | Forearm | −15° to +75° |
| Turn palm about elbow-to-wrist axis | Forearm | −45° to +45° |
| Bend wrist toward palm | Hand | −35° to +35° |
| Bend wrist toward thumb | Hand | −25° to +20° |

The neutral elbow bend measured 26.3°. Calibration uses the observed centers of the shoulder, elbow, wrist and knuckles. The 1.1 map specifies mutually perpendicular local axes on each bone. The adapter adds their rotation vectors and applies the resulting quaternion once per bone. A lower bound named `min_deg` can be set independently of the positive bound `limit_deg`. The new whole-body map replaces three left-arm bindings with these seven and retains the other 52 bindings. The original 1.0 map remains available to clients using its channel names. [Arm map](../configs/motor_bob_left_arm_v1_1.json) · [Whole-body map](../configs/motor_bob_combined_v1_1.json)

The left-arm recording is `runs/left_arm/20261123T161753Z_88be2909/report.html`. Its 156 commands plus reset produced 157 frames and 314 images. Twelve live checks passed. The maximum component error was under 0.001° and the right shoulder, elbow and wrist stayed fixed within measurement precision. The replay's pose selector, image decoding for all 17 choices, and playback worked in Chrome. The observer camera frames the arm. The measurements and landmarks are privileged diagnostics. Policy proprioception, hand visibility in the policy camera, reaching under load and learning are subsequent work. Human visual review is pending.

The synchronized run is `runs/arm_combined/20261123T162255Z_4751f7e3/report.html`. Fifteen live checks passed for the 59 body and hand channels plus 19 face channels, including one clock tick per accepted command and atomic rejection of an invalid command. Its 53 frames and 265 images passed offline verification. On the same native build, the original 55-channel motor map and 19-channel face map completed the 53-frame sequence in a separate headless instance. All 60 Python tests passed. These results concern scripted pose control on Bob's calibrated idle.

To reproduce on this workstation, build with `scripts/build.ps1` and launch with the private Bob profile. For a different avatar or idle clip, recalibrate the map. The named control instances use separate ports and should be stopped after capture.

```powershell
.\scripts\launch.ps1 -Instance bob-arm -Port 8777 -Profile local/bob_face_expression_review.json -MotorMap configs/motor_bob_left_arm_v1_1.json -Offscreen
python -m erl.cli wait --instance bob-arm --wait-seconds 420
python -m erl.motor_demo --instance bob-arm --arm-sweep --runs runs/left_arm
python -m erl.motor_verify runs/left_arm/<run-id>
python -m erl.manage stop --instance bob-arm
```

## Left-arm feedback and first-person vision

On 24 November 2026, the rendered seven-axis sweep passed 13 live checks. Each step exposed seven measured angle offsets and seven rates to the controller. The saved sweep verified offline across 157 frames and 314 images, with zero measured displacement of the opposite arm. Chrome decoded both views at all 17 selectable poses and played the sequence. The Unreal adapter built successfully, all 63 Python tests passed, and a live observation passed the wire schema.

In two separate trials, a scripted controller read the joint angles and moved the forward shoulder axis toward a supplied 25° goal. It reached 25.000° in seven 0.1-second steps from −10° and three from +10°. All seven measured rates were zero on hold. Repeated reads preserved the sample and reset cleared the preceding pose and motion. The controller used joint feedback alone for its decisions. An image-guided reach and learning remain open experiments.

The local replay is `runs/arm_senses/20261123T210753Z_85e1deb1/report.html`. Select **shoulder forward (+65°)** or **Combined** to see the left hand and sleeve in the first-person image alongside the observer view. The torso fills the lower part of the eye view and can hide the resting hand. Human review of this camera setup is pending. The separate feedback measurements are in `local/arm-feedback-clothed-20261124.json`.

```powershell
.\scripts\launch.ps1 -Instance bob-arm-senses -Port 8783 -Profile local/bob_face_expression_review.json -MotorMap configs/motor_bob_left_arm_v1_1.json -MotorSenses -Offscreen
python -m erl.cli wait --instance bob-arm-senses --wait-seconds 420
python -m erl.motor_demo --instance bob-arm-senses --arm-sweep --runs runs/arm_senses
python -m erl.motor_verify runs/arm_senses/<run-id>
python -m talos_brain.motor_feedback --instance bob-arm-senses
python -m erl.manage stop --instance bob-arm-senses
```

The owner accepted the first-person replay on 24 November 2026 and requested a left-hand target reach test.

## Visually guided left-hand reaching

Bob starts each trial with the arm at rest. A scripted controller detects a magenta sphere in the 160 × 120 first-person image and remembers its location. Depth comes from the known reach surface for the extended arm and the calibrated eye position. The controller estimates the hand position from the two measured shoulder angles and updates its command every 0.1 s. It holds the other five axes at neutral. This uses an idealized body model calibrated from the earlier neutral rig measurement. It covers stationary targets on one surface. The task tests geometric reaching without grasp or contact forces.

The independent scorer measures the distance in 3-D between the target center and Bob’s left middle knuckle. Success requires the knuckle to be within 3 cm for the last three samples. Each of the four target positions has a matched trial with the controller’s visual input disabled. A fifth scene has no sphere and keeps vision active to test false detections. The seed and evaluator’s geometry are unavailable to the controller.

Run `runs/visual_reach/20261123T211646Z_0ab4a8a0` passed all nine rendered trials. Each replay shows the policy camera on the left and the observer camera on the right. Times below are simulated.

| Target | Initial distance | Final distance | First entry | Replay |
|---|---:|---:|---:|---|
| 1 | 38.34 cm | 0.31 cm | 0.5 s | [Target 1](../runs/visual_reach/20261123T211646Z_0ab4a8a0/vision-1.gif) |
| 2 | 53.53 cm | 0.30 cm | 0.7 s | [Target 2](../runs/visual_reach/20261123T211646Z_0ab4a8a0/vision-2.gif) |
| 3 | 61.92 cm | 0.57 cm | 0.8 s | [Target 3](../runs/visual_reach/20261123T211646Z_0ab4a8a0/vision-3.gif) |
| 4 | 46.66 cm | 0.21 cm | 0.6 s | [Target 4](../runs/visual_reach/20261123T211646Z_0ab4a8a0/vision-4.gif) |

All four vision-disabled trials held the starting pose. The blank scene triggered no detection or reach. The offline check reproduced commands from recorded policy inputs, recomputed distances and verified 270 image hashes across 135 samples. Both blank and visible live responses passed the wire schema. The Unreal build and 65 Python tests passed. Human visual review of the reaches is pending.

```powershell
.\scripts\launch.ps1 -Instance bob-left-reach -Port 8784 -Profile local/bob_face_expression_review.json -MotorMap configs/motor_bob_left_arm_v1_1.json -MotorSenses -ReachTarget -Offscreen
python -m erl.cli wait --instance bob-left-reach --wait-seconds 420
python -m talos_brain.visual_reach --instance bob-left-reach
python -m talos_brain.visual_reach --verify runs/visual_reach/<run-id>
python -m erl.manage stop --instance bob-left-reach
```

## Correction during a left-hand reach

The owner accepted the stationary reach replay on 24 November 2026. In the follow-up, the sphere changes position on the first 0.1-second step when the left middle knuckle has closed half the initial distance to the original target. The steps are discrete, so the sampled hand can be slightly beyond 50% when the jump appears. The controller sees the jump through Bob’s 160 × 120 eye image. It receives no jump flag, seed or target coordinates.

Four paired trials use the same starts and displacements for two controllers. One keeps observing the sphere, retaining its latest aim if the hand occludes it. The other uses only the original sighting. Both use the same calibrated reach surface, joint feedback, inverse kinematics and 4° maximum per-axis step. Two trials start at the same location and jump in opposite directions. A ninth trial keeps the target stationary with live tracking enabled.

The scorer checks the first halfway crossing against the hand trajectory. It measures a physical correction when the live-tracking hand gains more than 1 cm over the matched original-aim hand along the direction of the target jump, relative to their separation at the jump. Success requires the tracking hand to stay within the 3 cm sphere in the last three samples and the original-aim hand to finish at the old site.

In rendered run `20261123T212612Z_10f07e0a`, the paired hands followed identical paths through the jump. The target moved when the hand had closed 52.6–56.3% of the original distance. In all four pairs Bob updated his aim on the first image showing the jump and made a measurable correction on the next 0.1 s step. All times below are simulated.

| Target sites | Target displacement | Time from jump to entry | Final distance with tracking | Final distance with original aim | Comparison |
|---|---:|---:|---:|---:|---|
| 2 → 3 | 14.63 cm | 0.8 s | 0.57 cm | 14.76 cm | [Replay 1](../runs/reach_correction/20261123T212612Z_10f07e0a/correction-1.gif) |
| 2 → 4 | 12.25 cm | 0.4 s | 0.21 cm | 12.15 cm | [Replay 2](../runs/reach_correction/20261123T212612Z_10f07e0a/correction-2.gif) |
| 3 → 4 | 26.72 cm | 0.6 s | 0.21 cm | 26.88 cm | [Replay 3](../runs/reach_correction/20261123T212612Z_10f07e0a/correction-3.gif) |
| 4 → 3 | 26.72 cm | 0.9 s | 0.57 cm | 26.77 cm | [Replay 4](../runs/reach_correction/20261123T212612Z_10f07e0a/correction-4.gif) |

The stationary control kept its aim and finished 0.30 cm from the center. Offline verification reproduced commands and aim updates, recomputed scores across 234 samples, and checked 468 image hashes. The Unreal build, all 67 Python tests, and offline verification of the earlier stationary run passed. These trials test a scripted response to one sudden displacement on a calibrated surface. Human visual review of this increment is pending.

```powershell
.\scripts\launch.ps1 -Instance bob-reach-shift -Port 8785 -Profile local/bob_face_expression_review.json -MotorMap configs/motor_bob_left_arm_v1_1.json -MotorSenses -ShiftReachTarget -Offscreen
python -m erl.cli wait --instance bob-reach-shift --wait-seconds 420
python -m talos_brain.reach_correction --instance bob-reach-shift
python -m talos_brain.reach_correction --verify runs/reach_correction/<run-id>
python -m erl.manage stop --instance bob-reach-shift
```

## Reaching the same target with two palm orientations

Each of the four stationary spheres is reached from rest with three supplied forearm-roll cues: neutral, −40° and +40°. The controller finds the sphere in the eye image. It uses measured shoulder and forearm angles to keep the left middle knuckle on target as the palm turns. The calibrated neutral elbow, wrist and knuckle positions account for the knuckle's small offset from the forearm axis.

The evaluator measures signed roll from the direction between the little-finger and index-finger knuckles, relative to the same target's neutral-roll reach. It also computes the angle between the two palm normals using the wrist and knuckles. For the final three samples, each knuckle must be within 3 cm of the target, the two cued endpoints must be within 1 cm of one another, each measured roll must be within 5° of its cue, and the palm normals must differ by at least 65°.

Rendered run `20261124T142417Z_50242bf6` passed at all four sites. The table shows the last held sample. At each site the two endpoints were 1.23 mm apart. Across both roll cues, the middle knuckle finished 0.10–0.63 cm from the target center.

| Site | Measured negative roll | Measured positive roll | Angle between palms | Replay |
|---|---:|---:|---:|---|
| 1 | −39.82° | +39.45° | 78.54° | [Site 1](../runs/palm_reach/20261124T142417Z_50242bf6/site-1.gif) |
| 2 | −39.91° | +39.41° | 78.59° | [Site 2](../runs/palm_reach/20261124T142417Z_50242bf6/site-2.gif) |
| 3 | −39.78° | +39.25° | 78.30° | [Site 3](../runs/palm_reach/20261124T142417Z_50242bf6/site-3.gif) |
| 4 | −40.00° | +39.52° | 78.78° | [Site 4](../runs/palm_reach/20261124T142417Z_50242bf6/site-4.gif) |

The test used the existing Unreal build. Offline verification reproduced the commands and landmark scores for all 12 trials and checked 456 image hashes. All 69 Python tests passed. Human visual review of the paired palm orientations is pending.

To reproduce, launch the existing rendered left-arm fixture with `-MotorSenses -ReachTarget`, then run `python -m talos_brain.palm_reach --instance <name>`. Use `python -m talos_brain.palm_reach --verify <run-directory>` to replay the recorded image and joint inputs and recompute the landmark scores.

## Right-arm calibration and reach test

The bilateral motor map replaces the old single-axis right shoulder, elbow and wrist bindings with seven calibrated channels. It preserves the other 56 channels, for 63 total. The isolated right-arm map uses the same seven bindings. Both maps derive their axes from the right-side skeleton in Bob’s neutral pose. [Bilateral map](../configs/motor_bob_bilateral_v1_1.json) · [Right arm](../configs/motor_bob_right_arm_v1_1.json)

The right-arm fixture uses the same stationary sphere at room coordinates (64, −23, 115) cm as the four left-arm trials. Bob starts 17.90 cm forward and 51.80 cm to the side of the left-arm stance. Each trial isolates its test channel on the first step, checks the direction of a skeletal landmark, and holds the cue while the other aiming joints position the hand. The controller estimates the goal from the first-person image and the known height of the target plane. Scoring uses the actual right middle knuckle, with a 3 cm position tolerance and a 0.1° joint tolerance for the final three samples. The left shoulder, elbow and wrist are monitored for drift.

The rendered run `20261124T170607Z_8124ac73` passed all four trials. The first 6° isolated command moved the elbow outward 2.91 cm in the sideways shoulder trial, rotated the measured limb landmarks 6.00° in each twist trial, and moved the middle knuckle 0.90 cm toward the thumb side in the wrist trial. The opposite arm had zero measured drift. Offline verification checked all 88 samples and 176 image hashes.

| Right-side control | Held angle | Final target error | Replay |
|---|---:|---:|---|
| Sideways shoulder raise | 12° | 2.12 mm | [Shoulder raise](../runs/right_reaches/20261124T170607Z_8124ac73/right_shoulder_out.gif) |
| Shoulder twist | 20° | 2.12 mm | [Shoulder twist](../runs/right_reaches/20261124T170607Z_8124ac73/right_shoulder_twist.gif) |
| Forearm rotation | 35° | 2.12 mm | [Forearm rotation](../runs/right_reaches/20261124T170607Z_8124ac73/right_forearm_turn.gif) |
| Wrist bend toward thumb | 15° | 2.13 mm | [Wrist bend](../runs/right_reaches/20261124T170607Z_8124ac73/right_wrist_radial.gif) |

```powershell
python -m talos_brain.right_reaches --prepare-profile local/bob_face_expression_review.json --output local/bob_right_arm_reach.json
.\scripts\launch.ps1 -Instance bob-right-reach -Port 8789 -Profile local/bob_right_arm_reach.json -MotorMap configs/motor_bob_right_arm_v1_1.json -MotorSenses -ReachTarget -Offscreen
python -m erl.cli wait --instance bob-right-reach --wait-seconds 420
python -m talos_brain.right_reaches --instance bob-right-reach
python -m talos_brain.right_reaches --verify runs/right_reaches/<run-id>
python -m erl.manage stop --instance bob-right-reach
```

## Voluntary movement inventory

### Right-hand correction during a reach

From the calibrated right-hand stance, the center target is the same sphere used in the stationary trials. Two destinations lie 4 cm closer and 10 cm to either side at the same height. Four paired trials cover both shifts from the center and both directions between the side sites. A ninth trial leaves the sphere stationary. The simulator moves the sphere on the first step when the right middle knuckle has closed half its original distance. The controller reads the eye image and joint angles, and uses the known target-plane height for depth. The paired controller keeps the original sighting. A 1 cm gain in hand displacement along the shift direction marks the first measurable correction. The final hold criterion is three samples inside a 3 cm radius.

Launch the right-arm fixture with `-ShiftReachTarget` and run `python -m talos_brain.reach_correction --right --instance <name> --runs runs/right_correction`. The existing `--verify <run-directory>` entry point reproduces commands from the saved observations and recomputes the scores.

**Left-arm reach coverage, 24 November 2026.** Run `runs/four_reaches/20261124T143645Z_96f48288` tested four additional axes separately at stationary site 2. Forward and sideways shoulder motion aimed the hand in each trial. Shoulder twist (20°), elbow bend (15°), wrist bend (25°) and sideways wrist motion (15°) finished respectively 0.30, 2.04, 0.54 and 0.33 cm from the center. Each held the requested angle within 0.1° and stayed inside the 3 cm sphere for the final three samples. All seven left-arm axes now have scripted reach evidence across the experiments. Human review of these four replays is pending. Reproduce on the rendered stationary target fixture with `python -m talos_brain.four_reaches --instance <name>`.

The entries below are proposed capabilities for both sides of the body wherever applicable. Each one needs a way to measure the resulting movement. The listed tasks are ways to exercise several controls together. A recorded wave or a grasp preset can serve as a demonstration while learning is evaluated separately.

| Body system | What to give Bob | A way to measure it |
|---|---|---|
| Shoulder girdles and shoulders | Raise, lower, advance and retract the shoulder girdle with coordinated shoulder-blade rotation. Lift each upper arm forward or sideways, draw it back and rotate it inward or outward. | Reach to targets in front, to the side and above shoulder level. Measure hand error and shoulder motion. |
| Elbows, forearms and wrists | Bend and straighten each elbow, turn each palm up or down through the forearm, and bend each wrist forward, back and side to side. | Reach the same point with two palm orientations. Score position and orientation separately. |
| Fingers, thumbs and palms | Bend and extend the finger joints, spread and bring the fingers together, move the thumb across the palm to meet each fingertip, and cup the palm where the rig supports it. Preserve joint and tendon coupling where modeled. | Measure fingertip separation and thumb opposition. With contacts enabled, measure whether a pinch holds as the load changes. |
| Head and neck | Turn, nod and tilt the head independently of the trunk. Coordinate head and eye movements. | Keep a target in view while turning the trunk. |
| Eyes and eyelids | Shift gaze quickly, track smoothly, converge on a near target and blink. Couple gaze to what the policy actually sees. | Measure angular fixation error for a stationary and a moving target, including during head movement. |
| Trunk and pelvis | Bend forward and back, bend sideways, twist and tilt the pelvis. In physics trials, body translation follows forces and support contacts. | Reach sideways while seated, then repeat while standing. Measure trunk motion and whether balance is recovered. |
| Hips and knees | Move each thigh forward, back, sideways and across the midline, rotate at the hip, and bend or straighten the knee under load. | Rise from a seat, shift weight to one leg and take a step. |
| Ankles, feet and toes | Lift the forefoot, point the foot, turn the sole inward or outward and bend the toes for push-off. Start with heel, forefoot and toe contact regions. | Measure heel strike, toe-off, support time and foot slip on a step. |
| Face and jaw | Extend the existing brows, blinks, cheek puffs, lip-corner pulls and jaw opening with lip seal, rounding, spreading, cheek tension, and jaw sideways and forward motion as the rig permits. | Match a sequence of lip and jaw poses using measured landmarks. |
| Breath, tongue and voice | For speech or breathing studies, add respiratory rhythm with voluntary modulation, airflow, voicing, pitch, loudness, and tongue tip, blade and body articulation. | Coordinate exhalation and voicing on a sustained vowel, then distinguish vowel targets using the sound produced. |

For each movement, specify its anatomical direction, local reference frame, neutral pose, calibrated range, rate limit and feedback signal. Version 1.0 enforces one binding per bone. Version 1.1 supports multiple axes on a bone, as used for the left arm above. Corrective bones can continue to follow their rig drivers. [Motor adapter and mapping requirements](MOTOR_CONTROL.md)

## Sensation, physics and automatic responses

| Capability | What the model needs |
|---|---|
| Position and motion sense | Evaluated joint angles and angular velocities, side and joint identity, and timestamps. Version the policy observation to expose selected body-relative measurements. Retain exact scene coordinates for independent scoring. |
| Vision of the body and scene | A first-person mode in which Bob can see his hand and the target without the face mesh obscuring them. Add binocular views if depth or vergence is the experimental question. |
| Touch and load | Contact location and onset, pressure or force, tangential motion and slip. Begin with fingertips, palms and soles. Extend to forearms, back and seated support for whole-body tasks. |
| Balance sense | Head rotation rate and linear acceleration in the head frame, plus foot contact and pressure distribution. Record any supplied ideal orientation separately. |
| Physical actuation | Gravity, segment mass and inertia, joint limits, actuator strength and response time, collisions, friction and support surfaces. Start with bounded joint targets for pose tasks. Introduce torque or muscle activation when studying effort, load or compliance. |
| Muscle and tendon detail | For a selected limb, model opposing muscle groups, activation delay, length, speed and tension. This allows experiments on stiffening a joint through co-contraction or adapting to fatigue. A published reference for this level is [MyoSuite](https://proceedings.mlr.press/v168/caggiano22a.html). |
| Reflexes and automatic regulation | Provide switchable models of gaze stabilization, stretch or postural responses, protective blinking and breathing rhythm when the experiment needs them. Record which responses are supplied and which Bob learns. |
| Other senses and internal state | Add directional hearing and self-hearing for orienting or speech. Add exertion, respiratory drive, temperature or discomfort signals for a specific hypothesis. Model slower autonomic processes such as pupil response or heart rate as body dynamics with sensory consequences. Smell and taste can wait for experiments that use them. |

Use a measured simulation and sensor update rate appropriate to the phenomenon. Log the target, actual movement, assistance, sensor sample time and action time. A servo that reaches a commanded angle can support pose learning. To study force adaptation, the same commanded movement must be able to produce different outcomes under different loads.

## Build order and experiments

1. **One supported arm.** Start with seven movement axes on one side: three at the shoulder, elbow bend, forearm rotation and two at the wrist. Calibrate them against the rendered skeleton, expose measured angles and velocities, and make the hand visible to Bob. Check a neutral return, a wave and reaches to different points with different palm orientations.
2. **Learn to correct a reach.** Present a visible target and shift it sideways on some trials after movement begins. Give the controller the same image and body signals available at inference. Compare it with a prerecorded reach and a simple feedback controller, then disable joint feedback or hand visibility one at a time. Hold out target positions and report final error, correction delay, overshoot and success across seeds. Match target geometry and timing before comparing with human trajectories. An open human dataset includes arm and hand motion during target changes. [Human reach correction data](https://www.nature.com/articles/s41597-021-01107-2)
3. **Fingertip contact and two hands.** Add thumb opposition, contact sensing, object dynamics and friction. Progress from touching to pinching, lifting, controlled release and passing an object between hands. Vary object size, mass and friction and record slip and drops.
4. **Posture and locomotion.** Add loaded leg and foot actuation, balance signals and a common clock for the whole body. Progress from sitting and standing to weight shifts, recovery after a small disturbance, stepping, walking and carrying an object while walking. Measure falls, recovery time and foot slip. Keep the existing walking clips as a comparison.
5. **Extend by research question.** Add muscle-driven control to one limb for an effort or fatigue experiment, eye and head tracking for a gaze study, or breath, tongue, hearing and voice for speech. For each extension, name the human measurement and the simpler controller it must improve upon before expanding the body model.

Track progress per capability as **commanded**, **measured**, **used by the policy**, **learned on held-out trials**, and **compared with human data**. This makes it possible to say exactly what Bob learned even while other parts of the body are still being built.
