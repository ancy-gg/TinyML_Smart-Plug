# MJST manuscript: review notes and context

This file records what has been checked, what Francis has answered, and what is still open, so nothing has to be asked twice. Update it whenever a fact is confirmed or changes.

Sources, in order of authority:
1. Francis's answers (quoted below).
2. The ADNU thesis in `../adnu/`, including the chapters, Appendices A–I and the figure images.
3. Firmware v7.8.2 (`src/`, `include/`), the TinyML code (`tinyml/`), the data (`tinyml/data/gen0/`) and git history.
4. The Firebase RTDB `tinyml-smart-plug` (sessions, history, processed sessions). It is still readable.

The IEEE (`../ieee/`) and ASEAN (`../asean/`) drafts are rough conversions. Use them for structure only.

## Journal rules (MJST, USTP)

- Word file, 15.24 × 22.86 cm page, Times New Roman 10 pt (see README.md and build.py), at most 30 pages.
- Abstract: one paragraph, at most 250 words. Up to 5 keywords, in alphabetical order.
- Results and Discussion form one combined section.
- References are APA author-year. No gray literature (news, vendor pages, app notes).
- Plan: finish by August 2027, submit in the September 2027 call.
- Francis wants the paper lean, with only rigorous material, inside the MJST format.

## System facts (checked against the thesis and the firmware)

### Arc detection: two models
- **Context model.** A centroid classifier, not a Random Forest. Its six inputs are ΔIrms, half-cycle asymmetry, midband residual ratio, THD, mid/high-frequency spectral flux and HF energy delta. It covers six families: resistive, inductive motor, rectifier/SMPS, phase-angle controlled, brushed/universal motor, and other/mixed.
  - It was trained on the start-up segments of 10 appliances, 5 runs each (50 sessions):
    - resistive: water heater, halogen lamp, electric kettle, manual air fryer
    - inductive motor: 40 W fan, 55 W stand fan
    - brushed motor: handheld vacuum
    - SMPS: 65 W USB-C laptop charger
    - phase-angle controlled: 100 W incandescent dimmer
    - other/mixed: household refrigerator
  - A family is accepted at confidence ≥ 0.45, within a 5 s acquisition window. Otherwise the context stays unknown.
- **Arc model.** A Random Forest with 13 inputs (6 waveform features, 6 one-hot families, 1 confidence). **It was trained only on 3 load types: resistive, inductive motor and brushed motor.** That is 5 appliances (water heater, halogen lamp, kettle, 40 W fan, handheld vacuum), each with 5 arc captures and 5 steady references. No SMPS, dimmer or mixed load has any arc data.
- **Per-family thresholds** (deployed header): 0.48 for resistive, inductive and brushed; above 1 (3.0 or 5.0) for SMPS, phase-angle and mixed; 0.78 for an unknown context, which also needs at least 3 feature votes.
  - **Why the SMPS, phase-angle and mixed thresholds are above 1** (Francis): an SMPS charger triggered an arc fault just by being plugged in, because of its nature. The arc model was never trained on those types, so arc detection is disabled for them. The families stay in the context model so they can be recognized. This was not tuning on the trial results.

### Arc decision chain in the firmware (`src/main.cpp`, `src/ArcDetection.cpp`, `src/ProtectionManager.cpp`)
1. The RF probability p is compared with the family threshold τ.
2. Physics gate: the frame counts if p ≥ τ with at least 2 physics votes, or p ≥ τ + 0.18 alone, or p ≥ τ − 0.06 with at least 4 votes.
3. Signature gate (`arcEventSignature`): a restrike-like pattern is required, and the weighted hits must reach at least 6.
4. Blanking: frames are ignored for 1.6 s after an appliance turns on, and for 0.9 s after a current step of at least 0.6 A or 22%.
5. Short-term leaky score: +7 per flagged frame, −1 otherwise. While the score is at least 10, the arc indication is held on.
6. Leaky counter: +2 for an arc frame, −6 for a normal frame, maximum 16, trips at 8. If the current is zero at the trip level, the trip only stands if current returns within 200 ms.

Net effect: one flagged frame decays away, while two flagged frames close together trip the relay within about 0.1 s.

**Why** (Francis): "the line is noisy… It reduced FP more than it increased FN so that is why it needs 2 arc frames instead of only one." The paper presents this as a deliberate trade-off.

Feature frames are 512 samples with a 256-sample hop, emitted every 3rd hop (about 35 Hz). The thesis and firmware agree on this.

### Deployed model provenance
- The deployed forest has 280 trees and 13 inputs. It is `include/TinyMLTreeEnsemble_RF.h`, which forwards to `tinyml/model/`. It was first added in commit `1980235` on 2026-04-15 ("Eureka").
- **No joblib or training report exists for it:** not in the repo, not on the PC, not in the Google Drive backup.
- The repo's RF report and joblib belong to the archived 160-tree, 12-input model, which uses `delta_irms_abs` and a 0.25 threshold. The thesis's Appendix F and Chapter 3.5 quote that report (160 trees, 35,512/9,434/10,268 rows, frame recall 72.2%). The 10,268 rows include one augmented unknown-context copy of every frame (`augment_unknown_context_rows`), so the real frames number about half of that.
- Francis: the 3 test builds on Apr 17 (v7.7.8 guarded, fp1, fn1) used the same trained model with small manual sensitivity edits "to accommodate the noise and balance the FP and FN".
- The context report (`tinyml/benchmark/gen0/TinyMLContextModel_report.json`, Apr 20; 11 of 12 test sessions correct) uses a different feature set (it has abs_irms_zscore and residual_crest_factor) from the deployed context header (Apr 15: delta_irms_abs, halfcycle_asymmetry, midband_residual_ratio, thd_i, spectral_flux_midhf, hf_energy_delta). Do not cite its 91.7% accuracy for the deployed context model. The 50-session, 10-appliance scope is the same.

### Arc training data versions
- On Apr 15 (commit `1980235`), the data the deployed model learned from had 31,546 arc-training rows, with 717 frames marked as arc across the 25 arc captures.
- On the evening of Apr 19, all 25 arc captures were re-marked more narrowly in the PWA session tool (Firebase `ml_processed_sessions`, 25 entries). The CSV was rebuilt on Apr 20 (commit `5cdc49d`, v7.8.1): 30,821 rows with 283 arc frames. This is the version the thesis quotes (49,296 cleaned, 283 arc, 30,821 arc-training, 18,475 start).
- The paper describes the data the deployed model was actually trained on.

### Offline re-evaluation of the deployed forest
Scripts: `analysis/header_forest.py`, `analysis/eval_deployed.py`, `analysis/event_eval.py`.
- **Method.** The header is re-implemented exactly in Python. The data is the Apr 15 version, with the trainer's own seed-42 grouped split. The test split holds 10 captures: 5 arc captures (fan, kettle, halogen, water heater ×2) and 5 steady references. There is no brushed motor in the test split.
- **Frame level, real-context rows only, RF with family thresholds and no rule gates:** 5,406 frames, 110 arc, TP 105, FN 5, FP 8. Recall 95.5%, precision 92.9%, F1 94.2%, FPR 0.15%, AP 0.976. For comparison, training rows give recall 98.2%.
- **Event level** (`analysis/event_eval.py`, restricted to the exact held-out captures): 9 of 9 marked arc episodes have a flagged frame within 5 frames; 6 of 3,556 frames in the arc-free held-out references are flagged. Same under the Apr 19 marks (6 of 6 episodes). An earlier run quoted 17/18 and 7/7,089, but it matched trials by name and so pulled in captures that were in training; do not use those numbers.
- **Caveat:** the run that trained the deployed model left no record, so the held-out status is inferred. The split code and test size match the 220-tree report produced hours earlier. The grouping is per capture, so a trial's steady reference can sit in a different split from its arc capture.

### 200 live trials (Appendix E, Chapter 4.5–4.6)
- 10 appliances, each with 10 arc trials and 10 normal trials.
- **Recognized** (in arc training): water heater, halogen lamp, kettle, 40 W stand fan, handheld vacuum.
- **Unrecognized** (not recorded at all): Electrolux vacuum, angle grinder, bench cutter, impact drill (all brushed), and heat gun (resistive). All of these belong to the three trained families.
- Results: TP 96, FN 4, FP 1, TN 99, giving 97.50% accuracy, 98.97% precision, 96.00% recall, 97.46% F1.
- Errors: one missed arc each on the handheld vacuum, Electrolux vacuum, angle grinder and bench cutter; the one false trip came from the impact drill.
- Only TRUE/FALSE outcomes per trial exist. No frame logs of these trials exist in the repo, Drive or Firebase. Francis says the trials were done at separate times.

### Heating
- Two campaigns in the thesis. Characterization: normal socket reached 38.2 °C at 105 min (about 9 A) and 52 min (about 11 A). Protection validation (used in the draft, Table 3): 100 and 54 min for the normal socket, 48 and 7 min for the corroded one. Trips: 105 min (about 7 A, corroded only), 120 vs 52, 58 vs 7, 46 vs 5 min.
- Readings were logged every 1-5 min, so an estimate of 39.7-39.9 °C at the last reading is not a contradiction.
- The thermal model is least-squares *compensation*, not prediction. Its gains were fitted on the characterization campaign.

## Open items for Francis
- Electrode material and gap travel of the arc generator.
- Done (Dec 19 2026): clamp meter = Ingco 600 A, IR thermometer = Fluke (exact models not recorded; the testing sheets name only the brands); TTC05103JSY = Thinking Electronic (Taiwan); ZMPT101B = Qingxian Zeming Langxi Electronic (China).
- A citable BFP statistic. The thesis uses a GMA News article (27.09%), and MJST does not accept news sources.
- Corresponding author e-mail.
- (2nd pass) Which firmware build and date ran the 200 arc trials, and which ran the heating protection trials (F2, F4).
- (2nd pass) Were the 20 synthetic context sessions (fan 55 W, refrigerator, dimmer, charger) meant to be in the training set (F1)?
- (2nd pass) Was `model_pred` visible while marking arcs, and how was each arc moment identified (F15)?
- (2nd pass) Are the Firebase database rules open to unauthenticated writes (F7)?

## Decisions log
- 2026-12-18: Describe the firmware rule gates and the two-frame trip as a deliberate FP/FN trade-off (Francis).
- 2026-12-18: Arc protection disabled for SMPS, phase-angle and mixed loads, because there is no arc training data for them and an SMPS plug-in caused false arcs (Francis).
- 2026-12-18: Report the recovered frame and event metrics for the deployed forest, with the caveat. Describe the Apr 15 training data (31,546 frames, 717 marks), not the thesis's relabeled counts (30,821, 283), because that is what the deployed model learned from.
- 2026-12-18: The draft now states the arc model's scope (3 families, 5 appliances) in the abstract, methods, results, limitations and conclusion, and gives the SMPS plug-in false trip as the reason arc trips are disabled for rectifier, phase-angle and mixed loads.

---

# Deep review, second pass (started 2026-12-18)

Francis asked for an exhaustive review of the paper and the whole repo: every file, then each section, region, partition and the whole. This part is the running record. Findings are numbered (F1, F2, …) and tagged **Critical** (changes what the paper may claim), **Major** (a reviewer would catch it or a number is wrong), or **Minor**. Each states what was checked and where.

## Coverage log
Files are marked here as they are read in full.
- [x] `manuscript/mjst/manuscript.md` (212 lines), REVIEW.md
- [x] `include/MainConfiguration.h`, `src/main.cpp` (2,483 lines), `src/ProtectionManager.cpp` + `.h`
- [x] `src/ArcDetection.cpp` (1,869 lines) + `.h`, `include/TinyMLFeatureLayout.h`, `include/TinyMLContextModel.h`, RF header metadata
- [x] Raw captures in `tinyml/data/gen0/raw/` (101 files): date, notes, session id, labels, counters (script `scratchpad/an/raw_scan.py`)
- [x] `src/TempSensor.cpp` + `.h`, `src/VoltageSensor.cpp` + `.h`, `src/CurrentSensor.cpp` + `.h`, `platformio.ini`, partition table, `firebase.json`
- [x] Heating trial data `manuscript/adnu/figures/ch4/data/protect_*.dat` checked against Eq. 5–6 (script `scratchpad/an/heat.py`)
- [x] `src/FirebaseNetwork.cpp` (control tokens, live data), `src/UpdateManager.cpp` (OTA source, TLS, rollback): read for every path that touches protection or security; telemetry string formatting scanned
- [x] `src/Notification.cpp` (all 592 lines), `src/WifiHandler.cpp` (all, 2026-12-19)
- [x] `arcstep/` (all files; `Secrets.h` checked for presence only, values not copied)
- [x] `tinyml/trainer/train_rf.py`, `train_context.py`, `train_et.py`, `train_duel.py`, `generation_paths.py`, `tinyml_common.py`, `prepare_data.py`, `train_feature_subsets.py`: all in full (the last unread ranges of the three long files were finished on 2026-12-19)
- [x] `tinyml/benchmark/gen0/*` at HEAD and at `5a030c4`, `1980235`, `e1c27ca`, `6c9270a`, `5cdc49d`
- [x] `pwa/app.js` (2,965 lines) and `pwa/session.js` (3,195 lines) in full, 2026-12-19
- [x] `manuscript/asean/main.tex` and `manuscript/ieee/main.tex` (the two older drafts), 2026-12-19
- [x] All 101 raw captures re-checked for the runtime context columns (script `scratchpad/ctxcheck.py`) and the feature-space version, 2026-12-19

The complete list of every file and section, with how far each was read and which passes it went through, is in **Full coverage list** near the end of the second pass.

## Findings

### F1 (Critical): 20 of the 50 context-model sessions are synthetic, not measured
- Every start capture of the 55 W stand fan, household refrigerator, 100 W incandescent dimmer and 65 W USB-C laptop charger (5 each, 20 files) carries `notes = "synthetic_15s_start"` or `"synthetic realistic phase-angle dimmer startup"`.
- Their timestamps fall on 2026-04-24 although the files were committed on 2026-04-15 (`5a030c4`) and never changed; each has exactly 500 rows over 15.0 s; the dimmer's `frame_dt_ms` and `timing_skew_ms` are non-integer floats unlike every firmware log; no context was latched in them.
- They entered `load_context.csv` as `source_kind = real`, `is_scaffold = 0` (7,500 of 18,475 rows, 40.6%). The dimmer rows are even tagged `label_truth_source = human_label`. The trainer's own scaffold down-weighting (`prepare_data.py`, `SCAFFOLD_*`) was therefore never applied.
- Consequence: the rectifier/SMPS, phase-angle and other/mixed families have **no measured data at all**, and the inductive family has 5 real runs (40 W fan) plus 5 synthetic (55 W fan). The thesis and the MJST draft both say the context model was trained on 50 runs of 10 appliances in six families, which reads as measured data.
- It also weakens the SMPS rationale: arc trips are disabled only when a real SMPS is recognised as SMPS, but that class centroid was never fitted to a real SMPS recording.
- **Ask Francis** how these files were produced and whether real recordings exist. Until then the paper can only describe the context model as covering 3 measured families (resistive, inductive, brushed); the other three centroids must be disclosed as synthetic or removed.

### F2 (Critical): the 200 live trials cannot have run on the firmware the paper describes
- Appendix G dates "model and device testing" to 6–20 April 2026.
- Arc model in the firmware by date (tree hash = tree arrays only):
  - v7.6.6–v7.6.7 and `e1c27ca` (15–16 Apr): 280 trees, 13 inputs, hash 38787dfc, thresholds 0.48 / 0.78 (SMPS, phase, mixed 0.78).
  - v7.7.4b–v7.7.8 (16–17 Apr): `include/` holds a **different** 280-tree model with **14 inputs** (max low-current run, zero-dwell, low-current ratio, z-score, edge-spike ratio, residual crest factor, HF energy delta + 7 context), hash 20e48e10, thresholds 0.30 / 0.30 / 0.72 / 0.72 / **0.95 brushed** / 0.72, unknown 0.72.
  - v7.8.1 (20 Apr): the 160-tree, 12-input model, thresholds 0.36 / 0.25 / 0.55 / 0.55 / 0.25 / 0.55.
  - v7.8.2 (21 Apr): back to the 13-input 280-tree model, thresholds 0.48 / 0.78.
  - v7.8.2-final (28 Apr): SMPS, phase and mixed thresholds raised to 3.0.
  - v7.8.2-light (19 May): context acquisition window cut from 5 s to **2 s**.
- The configuration the paper describes (13-input forest, 3.0 thresholds) did not exist until 28 April, after the testing window closed. REVIEW.md's earlier note that the Apr 17 builds "used the same trained model" is contradicted by git: they used the 14-input forest.
- **Ask Francis** for the dates of the 200 trials and the firmware build flashed for them (the OLED shows `FW_VERSION`; Firebase `/ota` or the history events may carry it). The paper must describe the tested build, or say clearly which parts changed afterwards.

### F3 (Critical): the persistence logic runs per main-loop pass, not per frame
- `loop()` (`src/main.cpp`) re-reads the last feature frame on every pass when no new frame has arrived (`f = lastF`, l. 1573) and still runs the whole arc chain: `predictWithContext` (l. 2073), the leaky score (+7 / −1, l. 2115–2123) and `protection.update()` (l. 2153), whose counter adds 2 or subtracts 6 on **every call** (`ProtectionManager.cpp` l. 308). Nothing gates these on a fresh frame (`freshFeatThisLoop` is used only for logging).
- So "+7 per flagged frame", "+2 per arc frame, −6 per normal frame" hold only if the loop makes exactly one pass per frame. Worked example with one pass per frame: two flagged frames give score 7 → 14, counter 2 → 4, then the held indication adds 2 per pass while the score decays 13 → 10, so the counter reaches 8 on the fourth pass (~0.12 s); one flagged frame gives score 7, never arms, and decays. That matches the paper. But with two passes per frame, one flagged frame can re-flag on its repeat pass, arm the score and trip by itself. With fewer passes than frames, frames are skipped (`FEATURE_CONSUMER_LATEST_CATCHUP_DEPTH = 2` drains the queue to the newest frame outside collection mode).
- Evidence on loop rate (25 real arc, 25 steady, 30 start captures, collection mode): a frame waits a median 30 ms in the queue after its features are computed (p90 166 ms, max 1.66 s). So during collection the loop ran at roughly the frame rate with bursts of lag. Outside collection mode (the live trials) there is no logging or upload load, so the loop is likely faster, and repeated passes are likely. Not measured.
- The same applies to the context tracker: `updateContextTracker_` adds the current frame to its running sums on every pass, so the 6-feature average is weighted by loop passes, not frames.
- And `delta_irms_abs` is recomputed in the loop as |I(now) − I(previous pass)| (l. 1895), which is 0 on every repeated pass. The context model's first input is ΔI (trained mean 0.183 A), so runtime averages are diluted toward 0, which pulls the z-score toward −1.3, the side of the inductive, SMPS and phase-angle centroids. ΔI also feeds the physics votes (+1) and the signature hits (+2), so the same frame can pass the gates on its first pass and fail them on repeats.
- Live mode also drops frames. Outside collection mode, when more than 2 frames are queued the loop drains the queue and keeps only the newest (`main.cpp` l. 1556–1562). Firebase calls in `network.loop()` are synchronous HTTPS on the loop task (live data every 10 s, control and history traffic with a 300 ms minimum gap), so each call that blocks for more than about 60 ms discards frames. The loop therefore alternates between fast passes that repeat one frame and stalls that skip frames. Both change what "+7 per flagged frame" means. Notification and Wi-Fi helpers only block during setup or portal use (`WifiHandler.cpp` delays), not in the steady loop.
- Severity: Critical for any timing claim, Major for the description of the chain. Effect on the paper: the described decision chain is an idealisation. The trip timing claim (two frames, ~0.1 s) and "a single flagged frame decays away" are unverified and may be false. A loop-rate measurement on the device, or a bench replay, is needed before the paper states any timing.

### F4 (Critical): the logged heating estimates do not follow Eq. 5–6, so the heating trials did not run the model the paper describes
- Checked: every row of `manuscript/adnu/figures/ch4/data/protect_*.dat` (the Table 3 / Figure 4 data) against $T_\text{comp} = T_\text{NTC} + 0.30 + 1.20\,s_I$ with $s_I$ from the logged device current (script `scratchpad/an/heat.py`).
- Under Eq. 6 the estimate is a max(), so it can never be below $T_\text{comp}$. The logged estimate is below it in every trial at the start, by up to 0.76 °C (13 A trials: −0.76), and the gap closes over time to between −0.03 and +0.67 °C. That is a ramp, as if the current term were filtered with a lag of several minutes. Eq. 6 has no such lag on $T_\text{comp}$.
- The other branch also disagrees. Normal socket at about 13 A (`protect_5_normal`): ambient 29.8 °C, $s_I = 1.21$, normal-rise target 14.7 °C. With the 900 s heating time constant, $T_a + \Delta T_\text{normal}$ crosses 40 °C at about 18 min and is 43.8 °C at 46 min. The logged estimate is 38.0 °C at 18 min and 39.9 °C at 46 min, and the trip is reported at 46 min. Under the described model the healthy socket would have tripped at about 18 min.
- History: the expected-normal branch and the current constants were added on 17 Apr 2026 (`9367a62`, v7.7.8, "threshold set to 40C after data collection"). The earlier model (`73a1353`, 17 Apr) was $T_\text{NTC}$ plus a lagged delta with a 6.2 A dead band and gain 0.155 °C/A². Neither version reproduces the logged estimates. Appendix G puts contact-heating data collection on 9–13 Mar and device testing on 6–20 Apr.
- Possible explanations, to ask Francis: (a) the protection trials ran on another build; (b) the estimate column was recomputed after the trials with other constants; (c) the column was reconstructed for the figures. In every case the paper must say which model produced Table 3, and the trip times under Eq. 5–6 as printed may differ.
- Also: the time grid is 1 min to 30 min, then 2, 5, 10 and 15 min (`protect_1_*`, `protect_2_normal` have 15 min gaps after 180 min). The Table 3 caption and the first-pass note say "every 1 to 5 min".

### F5 (Major): the socket-temperature model's clock depends on the loop rate
- `TempSensor::estimateSocketTempC` is called on every `loop()` pass (`main.cpp` l. 1630), but it clamps the step to at least 0.05 s (`TempSensor.cpp`: `if (dtS < 0.05f) dtS = 0.05f;`) and uses 0.5 s when two calls fall in the same millisecond. `loop()` does not block on the frame queue and ends with `delay(1)`, so a pass can be a few ms. Then each pass advances the model by 0.05 s while far less real time has passed: at 5 ms per pass the 900 s / 1800 s / 240 s time constants act like 90 s / 180 s / 24 s.
- Effect: the expected-normal branch (and so the trip time on healthy sockets at high current) depends on how busy the loop is. The NTC filter is not affected (it runs every 500 ms).
- Fix: compute dt from the real time and drop the lower clamp, or call the model on a fixed 500 ms timer like the NTC read.

### F6 (Major): the expected-normal branch is a current-only I²t trip at about 11 A and above
- In Eq. 6, $T_a + \Delta T_\text{normal}$ depends only on ambient and current history. Its steady value is $T_a + 0.20 + 12.0\,s_I$, which reaches 40 °C when $s_I \ge (39.8 - T_a)/12$. With $T_a = 30$ °C that is $I \ge 10.9$ A; with 28 °C, $I \ge 11.9$ A. So a perfectly healthy, cool socket carrying 11–13 A for tens of minutes trips on heating, by design, whatever the thermistor reads.
- The paper presents the heating function as reacting to contact condition ("A current-only protector would treat both sockets identically"), but above about 11 A part of it is a current-only time-overcurrent curve below the 14.5 A overload threshold. That should be stated, with the effective curve. It may also explain why normal sockets tripped at 11 A and 13 A in Table 3.
- Related: $T_a$ is initialised from the first NTC reading after boot and is only tracked while $I < 0.18$ A, so a device booted warm, or a trial started soon after another, starts with a high ambient.
- Minor: the NTC filter skips smoothing for any jump ≥ 0.75 °C (`setLongAverage(3.0, 0.75)`), so "filtered with a 3 s time constant" holds only for small changes.

### F7 (Critical for the device, Major for the paper): anyone can clear a latched fault, switch the outlet on or push firmware through the cloud; the paper says it carries monitoring only
- `FirebaseNetwork` watches `/controls/fault_clear_token`, `relay_on_token`, `relay_off_token`, `revert_fw_token`, `ota_check_token` and `open_portal_token`. In `loop()`, a fault-clear token calls `protection.resetLatch()` and zeroes the arc score and counters (l. 1975–1992). The PWA loads only `firebase-app-compat` and `firebase-database-compat` (no Auth SDK, no sign-in anywhere in `app.js` or `session.js`), yet it writes `/controls/fault_clear_token` ("Fault cleared" button, `app.js` l. 855–870), `relay_on_token` (l. 683) and `/ota/desired_version` + `firmware_url` (l. 1938–1985). For the app to work, the database rules must allow unauthenticated writes to those paths. The database URL and API key are in the public repository. So anyone can clear a latched fault and re-energize a faulted outlet remotely. The rules file is not in the repo; I did not probe the live database.
- OTA: the firmware URL and version are read from `/ota/*` in the same database, `_insecureTLS` defaults to true (`UpdateManager.h` l. 52; certificate name check skipped), plain `http://` URLs are accepted, and images are not signed. Anyone who can write `/ota` can push firmware.
- Paper: Figure 1 caption and the Methods say Firebase and the web app are "used only for logging, labeling, and monitoring" and that "a fault remained latched until the user cleared it". The remote clear and relay-on paths should be described, and the security limits (no auth, unsigned OTA) belong in Limitations. Protection itself is still local, which the paper says correctly.

### F8 (Minor): firmware details the paper leaves out or states loosely
- Sampling is free-running SPI polling at 1.2 MHz, not timer-paced, so fs is whatever the bus gives (measured 26.3–26.5 kHz in the captures). The spectral features use the measured fs per frame (`arcDetect.compute(..., rawFrame.adc_fs_hz, ...)`), which is correct. The paper's "27 kHz" is nominal; "about 26.4 kHz" is accurate. The 13.5 kHz Nyquist in the AAF sentence becomes about 13.2 kHz.
- Each 512-sample frame is 19.4 ms (about 1.16 mains cycles). Frames are emitted every third 256-sample hop, so a third of the samples are never analysed, and the cadence is about 34 frames/s by design and about 33 in the logs.
- A 3-stage digital biquad low-pass (8.7 kHz, Q 0.73) runs before feature extraction and is not mentioned.
- Dead code: `fallbackArcEvent`, `softFallbackArcEvent` and `temporalKick` are computed and never used; `ARC_LEAKY_SCORE_STRONG` and `ENABLE_MODEL_INFERENCE` are defined and never read; `restrikeCountShort` is only logged.
- Voltage protection (UV 200 V / OV 250 V after 7 s, instant at 170 V / 260 V, recovery 212–250 V) exists and is not described. Worth one sentence, since it can open the relay.
- `include/TinyMLTreeEnsemble_RF.h` and `tinyml/model/TinyMLTreeEnsemble_RF.h` are both full copies (hash 38787dfc); the first-pass note that one "forwards" to the other is wrong.

### F9 (Critical): the context model is trained and run on different parts of the start-up
- Training (`train_context.py`, `build_context_frame`): for each session it takes the first `CONTEXT_WINDOW_ROWS = 50` logged frames after the first frame with $I_\text{rms} \ge 0.05$ A and averages them into **one** vector per session. At about 33 frames/s that is the first ~1.5 s after the load draws current.
- Runtime (`main.cpp` `updateContextTracker_`, `contextFeatureFrameUsable_`): frames are skipped while any arc blanking is active. The turn-on blank (1.6 s) starts when current rises above 1.0 A after at least 220 ms below 0.2 A (`ARC_TURNON_*`, l. 684–700). So for every load of 1 A or more (kettle, heater, halogen, air fryer, vacuum), the first 1.6 s are excluded and the context is latched at 2.0 s (`CONTEXT_ACQUIRE_WINDOW_MS`, current build) from roughly 0.4 s of frames, or at 5 s from frames 1.6–5 s (the `-final` build). The training window (0–1.5 s) and the runtime window (1.6 s onward) do not overlap. Loads under 1 A (40 W fan, charger) are not blanked, so for them the windows overlap.
- Start-up features differ a lot between those phases (ΔI is largest in the first second). Combined with F3 (ΔI = 0 on repeated passes, sums weighted by passes), the deployed context model sees inputs it was not trained on.
- Paper: "classified the connected appliance family during the first 5 s of a run" and "trained on the start-up segments". Neither the 5 s nor the shared window is accurate.
- What to check: the trial logs (Appendix E or the Firebase history) should show which family the device latched in each trial. If resistive loads often latched as unknown, the 0.78 unknown threshold and the 3-of-6 vote were doing the work, and the paper should say so.

### F10 (Major): "soft positives" are down-weighted negatives, and the training weights are heuristic
- `apply_arc_tolerance_policy` in `soft_positive` mode (the default, `train_rf.py`) leaves the label of the 1 frame before and 3 frames after each marked run at **0** and multiplies their weight by 0.30. They are weak negatives, not "soft positives with reduced weight". Two more frames on each side (`hard_negative_ring = 2`) get 1.6× weight as hard negatives.
- The unknown-context copies are reweighted: negatives ×2.5 (at least 3.0), positives ×0.35 (`augment_unknown_context_rows`). So the forest is deliberately conservative when context is unknown; this is part of why the unknown threshold behaves as it does and should be stated.
- Base weights come from `prepare_data.py` heuristics: label trust capped at 0.82 for steady and 0.68 for start negatives, 13,838 "strong arc-like negatives" (hard negatives, trust ≥ 0.80) and 13,204 "soft arc-like negatives" (trust ≤ 0.75) chosen by rule scores, 1,240 warm-up rows suppressed in trusted normal sessions, 5,757 rows removed as invalid (prepare report at `1980235`). Rows in steady-reference sessions are forced to label 0.
- Paper fix: describe the neighbours as down-weighted negatives (weight 0.3), mention the hard-negative ring, the unknown-context reweighting, and that sample weights came from label-trust and data-quality rules.

### F11 (Major): the context model's evaluation is 12 sessions, and the report on disk is not the deployed model
- The context model has 50 training points in total (one averaged vector per session). The split is a stratified random 38/12 by session, not by appliance, so every test appliance also appears in training, and synthetic sessions (F1) are in both.
- The deployed header (means 0.183, 17.58, −40.76, 36.11, 33.46, 13.62; inputs ΔI, half-cycle asymmetry, midband, THD, flux, HF delta) matches the report saved at `5a030c4`/`1980235`: 11 of 12 test sessions correct (91.7%), balanced accuracy 94.4%. The report now in `tinyml/benchmark/gen0/` (`5cdc49d`, v7.8.1) is a later retrain with a different feature set (z-score and residual crest factor instead of asymmetry and HF delta) and was not deployed.
- `prepare_data.py` `infer_source_kind` marks a file as scaffold only if its **file name** contains "scaffold". The synthetic files are named like real ones, so they were tagged `real` and got full weight. This is the mechanism behind F1.
- The paper does not report a context accuracy. If it adds one, it must give n = 12 and the synthetic share.

### F12 (Minor): the feature-subset "optimizer" did not choose the deployed features, and it ranks with test metrics
- `train_feature_subsets.py` screens feature combinations with ExtraTrees, then shortlists RF/ET. None of the four saved sweep reports (`5a030c4`, `e1c27ca`, `6c9270a`, `5cdc49d`) recommends the deployed six (longest low run, zero dwell, low-current ratio, z-score, midband, flux). The closest (`e1c27ca`) has the first four plus HF delta. The v7.8.1 sweep recommends ET and a different five. Two runs hit the 30 min budget before the final stage.
- All ranking keys sort on validation metrics first but use **test** balanced accuracy and test accuracy as tie-breakers (`_sort_model_row_practical` and the other sort keys). Where validation metrics tie, the test set picks the winner.
- The paper does not claim a feature search, so this is not a wrong statement. But it should not say or imply that the features were selected by an optimizer, and the thesis should be checked for such a claim.

### F13 (Major, safety and security): the arc generator's credentials are in the public repository
- `arcstep/include/Secrets.h` (MQTT host, port, user, password and the set-up access-point password) is tracked in git, and `github.com/ancy-gg/TinyML_Smart-Plug` is public (GitHub API returns 200 without a token). The generator also serves an unauthenticated HTTP firmware-upload page on port 80, runs ArduinoOTA with no password, and connects to the broker with TLS certificate checks off (`net.setInsecure()`).
- Anyone with these credentials can move the electrode whenever the generator is powered and online. Rotate the broker password and AP password, remove the file from history, and keep the generator off the network when not in a supervised test. Not a paper issue, but it should be fixed before the repository is cited in the paper.

### F14 (Minor): what the generator firmware says about the arc conditions
- Motion: a 4-phase unipolar stepper half-stepped through four driver inputs (IN1–IN4), open loop, with no limit switch or position feedback; a stall makes the logged position drift. A `TEST` command makes one forward stroke of 320 half-steps at 320 µs per step (about 0.10 s), dwells 10 ms, and returns. Repetition comes from sending more commands from the MQTT dashboard (through a cloud broker), not from a programmed cycle.
- The gap travel in mm cannot be derived from the code (it needs the motor's gear ratio and the arm or screw geometry). Francis needs to supply it with the electrode material. The paper should also say the stroke was open loop and that gap, speed and contact force were not measured, since they set the arc's character.
- "commanded over Wi-Fi from a laptop" is fine, but "over MQTT from a laptop dashboard" is more precise.

### F15 (Major): arcs were labelled from per-frame feature traces with the old model's output on screen, not from waveforms
- The raw captures have 69 columns of per-frame values (RMS, features, counters, `model_pred`, context fields) and no waveform samples. The labelling tool (`pwa/session.js`, `setArcMarkers`, l. 808–850) toggles `label_arc` on chosen rows of that table while the user views time-series plots. `model_pred` and `label_arc` are both in the default right-hand axis set (`DEFAULT_Y2`, l. 1718).
- So "Arc frames were marked manually from the logged waveforms in the web app" is inaccurate: they were marked from logged feature and RMS traces, with the then-current model's prediction visible. That invites confirmation bias (frames the old model flagged are easier to mark), which matters because the new model is then scored against those labels.
- Paper fix: "marked manually in the web app from the logged per-frame current and feature traces"; say whether `model_pred` was hidden while marking; say how the arc moments were known (generator command times, sound, visible spark).

### F16 (Major, thesis): the thesis's frame-level metrics count every test frame twice and come from a model that was not deployed
- Thesis Ch. 3.5 and 4.6 report 10,268 test rows, 90 positive, recall 72.2%, F1 81.25%, and give "160 trees, depth 16" as the deployed hyperparameters. These are the numbers in the RF report at `5cdc49d` (v7.8.1, 20 Apr). That report's per-context breakdown shows 5,134 rows with context code −1 (the context-cleared copies) and 5,134 with real context, and 45 + 45 positives. So each test frame is counted twice, once with context and once without.
- The deployed header has 280 trees and 13 inputs (hash 38787dfc). The 160-tree model is the v7.8.1 build (12 inputs) in F2's history.
- MJST already avoids this (it reports the recovered 280-tree metrics on real-context rows only). If the thesis is ever revised or cited for these numbers, both points need fixing. A reviewer who reads both documents will see two different models and two different test sets; MJST should say in one sentence that the thesis reported a later, non-deployed model.

### F17 (Major): statements in the MJST draft that the code or data contradict
Section by section, beyond F1–F16:
- **Abstract**: "sampled at 27 kHz" (≈26.4 kHz measured, F8); "latched locally without cloud dependence" is true for tripping but the cloud can clear the latch (F7).
- **Methods, system**: "The cloud link carried monitoring and labeling only" (F7). Voltage protection exists and can open the relay but is not described (F8).
- **Methods, heating**: Eq. 5–6 do not reproduce the logged estimates (F4); the model's clock depends on loop rate (F5); the expected-normal branch is a current-only trip above ~11 A (F6); "filtered with a 3 s time constant" only for changes under 0.75 °C (F6).
- **Methods, arc, context model**: "during the first 5 s" (2 s in the current build; training used the first ~1.5 s; runtime excludes the first 1.6 s for loads ≥ 1 A, F9); "trained on the start-up segments of 50 runs on 10 appliances" (20 runs synthetic, F1; one averaged vector per run, F11).
- **Methods, arc, rules**: "at least two corroborating physics indicators" and "at least four physics indicators" are weighted points, where pulse count and longest low run each count 2, so one feature can satisfy "two indicators". "about 35 frames per second" (nominal 35.2; logged ≈ 33).
- **Methods, arc, persistence**: "+7 per flagged frame", "two flagged frames … trip within about 0.1 s", "a single flagged frame decays away" all assume one loop pass per frame (F3).
- **Methods, arc, training**: "marked manually from the logged waveforms" (feature traces with old model output visible, F15); "soft positives with reduced weight" (down-weighted negatives, F10); "duplicated with its context fields cleared" (and reweighted, F10).
- **Methods, arc generator**: missing open-loop stroke, no measured gap or speed, MQTT control (F14).
- **Methods, trials**: no build, firmware version or date is given for the 200 trials or the heating trials; the code history shows four model/threshold changes during the 6–20 Apr test window (F2).
- **Results, offline evaluation**: consistent with the recovered evaluation, but the "frame-level behavior is consistent with the trial results" sentence leans on the two-frame timing that F3 puts in doubt.
- **Results, heating**: Table 3 trip times are last-logged-reading times (the caption says so), and intervals reach 15 min, not 1–5 min (F4).
- **Limitations**: should add: context model partly synthetic and trained on a different window (F1, F9); per-pass persistence (F3); heating constants and the logged estimates disagree (F4); unauthenticated remote control (F7); labels made with the previous model's output visible (F15).
- **Results, arc trials**: no confidence intervals. With 96/100 and 99/100, Wilson 95% intervals are about 90.2–98.4% for recall and 94.6–99.8% for specificity. Trials are 10 per appliance in one sitting, so they are not independent; say so.

### F18 (Minor): smaller data and record inconsistencies
- Appendix G gives arc data collection as 16 Mar – 1 Apr 2026, but every raw arc and steady capture in `tinyml/data/gen0/raw/` is time-stamped 14 Apr 2026 (11:17–16:46 local). Either the appendix is wrong or the Mar captures were replaced.
- `resistive_linear__electric_kettle__trial_2__arc (1).csv` looks like a browser-download duplicate but is not: it is the second arc segment (`__arc_02`, uptime 98.0–105.2 s, 216 rows, 16 marks) of the same recording session as `__arc_01` (87.4–95.0 s, 229 rows, 15 marks), with no shared frames. Kettle trial 2 therefore has two arc segments where the others have one. Rename the file so it does not look like an accident.
- The RF report on disk (`5cdc49d`) and the context report on disk do not describe the deployed models; the matching context report is at `1980235` (F11), and no report survives for the deployed forest (first pass).
- `references.bib` has one unused entry (`Antonini2023TinyML`); harmless with citeproc.
- Table 1 prints voltage MAE to three decimals (3.910) and RMSE to two (3.94). RMSE ≈ MAE for voltage means the error is nearly a constant offset; one sentence would help.
- Appendix E has identical per-appliance patterns (four brushed motors each with exactly one miss); not evidence of anything, but the raw trial logs (time, context latched, counter, relay) should be kept for a reviewer request.

F19 (overload trials ran on a different rule) is in the Build and date timeline section below, where it was found. F20 onward come from the completion pass of 2026-12-19, which read in full the files the earlier passes had only skimmed.

### F20 (Major): the forest's seven context inputs were learned as per-capture constants, and some captures carry the true label in them
- The forest's last seven inputs (six family one-hots and the context confidence) come from the logged `context_family_code_runtime` and `context_family_confidence` columns (`prepare_data.py` `apply_runtime_context_columns`). Each capture holds whatever the device latched during that recording, so they are constant across the capture.
- What the 101 raw files hold (script `scratchpad/ctxcheck.py`):
  - Vacuum arc and steady captures: runtime family 0 (resistive) in every file, while the true family is 4 (brushed); confidence is exactly 1 in about half of them.
  - Fan arc captures: runtime family 0 (resistive), true family 1 (inductive). Fan steady captures: inductive at confidence 0.998.
  - Kettle, water heater and halogen: runtime family equals the true family.
  - The 20 synthetic start-up files (F1): runtime family equals the true label exactly in every frame where context is latched, and −1 elsewhere. They carry ground truth, not a device latch.
- In the Apr 15 training set (31,546 rows, the deployed forest's data) the brushed, SMPS, phase and mixed one-hots are 0 in every row, so the forest can only ever split on the resistive one-hot, the inductive one-hot and confidence. Its splits use input 6 (resistive) 290 times, input 7 (inductive) 49 times, confidence 381 times, and inputs 8–11 never.
- 34 of the confidence splits fall between 0.806 and 0.998, the exact gap between the fan arc captures (0.8054) and the fan steady captures (0.998). In principle confidence could act as a capture fingerprint. In practice it barely matters: sweeping the fan arc frames' confidence from 0.5 to 1.0 changes the share the forest flags only from 97.6% to 97.1% (see the test below).
- At runtime the device does latch brushed loads as brushed (33 "LOAD – BRUSHED MOTOR" events in the cloud log), an input combination the forest never saw in training.
- **Measured effect (2026-12-19, `scratchpad/an/ctxcf.py`).** I ran the deployed forest on the real Apr 15 frames with the context inputs swapped, applying the firmware thresholds:
  - Handheld vacuum arc frames flagged: 94% as logged (resistive), 93% if latched brushed, 88% if context is unknown. Fan arc frames: 98%, 94% brushed, 94% inductive, 91% unknown. Kettle and water heater: 99–100% under every context.
  - Normal frames flagged: 0.09–0.33% under any latched context, 0.02–0.18% when unknown.
  - So the forest decides almost entirely from the six waveform features. The context inputs move the frame-level result by a few percentage points at most, and with the leaky score needing two flagged frames, that is unlikely to turn a detected arc into a missed one.
  - Caveat: these are frames the forest was trained on, so it may have memorised them. The five unrecorded test appliances (Electrolux vacuum, angle grinder, bench cutter and impact drill, all brushed, and the heat gun, resistive) have no logged frames, so the same test cannot be run on them.
- Conclusion: F20 is a correctness and disclosure problem (the paper's description of what the forest learned from context is wrong), not a likely cause of the trial misses.
- **Test design (Francis, 2026-12-18):** the forest was deliberately trained on 5 appliances and tested on 10, the 5 seen ones plus 5 unseen ones as a generalisation test. The unseen set should be presented that way: 47 of 50 arcs detected on appliances the model never saw, against 49 of 50 on the seen ones, with every unseen appliance inside a trained family (brushed or resistive). That is evidence of generalisation within the trained load families. The misses follow the brushed family, not novelty: the seen handheld vacuum also had one miss, and the unseen heat gun (resistive) had none. Plausible reasons are commutator sparking that resembles arcing and the timing issues in F3 and F9; neither has been measured.
- Paper: the Methods say the forest "takes the context as input". It should say the context inputs in training were the values the device happened to latch while recording, that the vacuum and fan arc captures latched as resistive, and that the brushed, SMPS, phase and mixed inputs never varied in training. A retrain with the true family (or with context dropped from the forest) is the clean fix.

### F21 (Major): one kettle arc segment has been silently dropped from training since v7.8.1
- `prepare_data.py` `resolve_csv_files` skips any file whose name ends in ` (1)`, as a browser-download duplicate. That drops `resistive_linear__electric_kettle__trial_2__arc (1).csv`, which F18 shows is a distinct second arc segment (216 rows, 16 marks), not a copy.
- The Apr 15 prepare run (the deployed forest's data) used all 101 files. The HEAD prepare report uses 100. So the thesis's dataset totals (49,296 rows, 283 relabelled marks) exclude it, while the deployed forest was trained with it.
- Fix: rename the file (for example `trial_2__arc_02.csv`) and say in the paper which totals include it.

### F22 (Major): patterns in the sensor revalidation tables that a reviewer may question
These are statistical oddities, not proof of anything. They concern thesis Ch4 `01_sensor_validation.tex` and MJST Table 1.
- **Alternating signs.** The device-minus-reference error changes sign at every successive point for current and for temperature, and nearly so for voltage. For independent errors of random sign, a perfect alternation over this many points has a chance of about 1 in 512.
- **Non-monotonic device voltage.** The reference (Fluke) voltages rise monotonically down the table, but the device readings do not.
- **Error size.** The voltage errors of 3.3–4.9 V are larger than the residuals of the voltage calibration fit (within ±1.5 V). Calibration error at the fit points should not grow by a factor of three on revalidation. The voltage MAE of 3.910 equals 39.1/10 exactly.
- **Sign versus the heating logs.** In every heating log the device current reads 0.11–0.18 A **above** the clamp meter. The revalidation table has the device **below** the reference at 8.97 A.
- What to do: keep the raw revalidation readings (photos of the meters, notebook pages) ready, and check that the table was transcribed in the right order. If the alternation came from writing values into the wrong column, fix the table. Nothing here should be alleged without seeing the raw readings.

### F23 (Major): measurement-chain points a reviewer will raise
- **Infrared thermometer as reference.** Bare metal has low emissivity, so an IR thermometer under-reads on socket contacts. At ambient the NTC read 30.8 °C where the IR gun read 27.9 °C. MJST uses the IR readings to fit the heating gains (line 78 of `manuscript.md`), so the gains inherit that bias. Say what emissivity setting was used, or use a contact thermocouple as reference.
- **Anti-aliasing.** A second-order 9.98 kHz filter gives only a few dB of attenuation at the 13.2 kHz Nyquist (F8), so content above about 13 kHz folds back into the 2–10 kHz band that the HF features use. The 8.7 kHz digital biquad that runs after sampling cannot remove aliasing that has already happened. The paper should not claim the analogue filter prevents aliasing; it limits it.
- **PCB in Appendix B (hedged).** The ADC footprint on the PCB image looks like a 28-pin TSSOP with a part marking that begins "ADS8…54", while the rest of the thesis names the MCP3204 (DIP-14). I could not zoom the image (no image library available), so this needs a look at the board. If the board uses a different ADC, the hardware section is wrong.

### F24 (Major): the two older drafts (ASEAN, May 7; IEEE, May 15) report the non-deployed model and repeat errors
These drafts are in the repo (`manuscript/asean/`, `manuscript/ieee/`) and may be cited or resubmitted, so they matter.
- **Both** reuse the thesis frame-level numbers: a 35,512 / 9,434 / 10,268 split, 10,173 / 5 / 25 / 65 confusion matrix, precision 92.86%. These come from the v7.8.1 model with each test frame counted twice (F16). The three split sizes add up to 55,214, more than the 49,296 rows in the dataset, because of the context-cleared copies.
- **Both** repeat the 0.577% figure (should be 0.574%, F27) and say protection works "without cloud dependence" while the cloud can clear a latch (F7). Both describe the app as used for fault clearing, which confirms the remote-clear path is a designed feature.
- **IEEE**:
  - It gives the deployed forest as "160 trees, max depth 16, min leaf 4, min split 12, entropy, ccp 0.0001". That is the v7.8.1 model. The deployed forest has 280 trees (F2).
  - Its overload rule is "1 s average ≥ 14.5 A for about 60 s", which is neither the tested rule (60 s continuous instantaneous, F19) nor the score rule.
  - Its heating text has wrong trip times: normal socket at 9 A, 105 min (Appendix D: 100); normal at 11 A, 52 min (Appendix D: 54). Its abstract's "13 A normal trip 46 min" matches MJST.
  - It says the context signatures collected and tested were limited to resistive, inductive and brushed loads, which is true of the measured data, but the deployed centroids include the synthetic SMPS, phase and mixed sessions (F1). It is the only draft that comes close to disclosing F1.
- **ASEAN**:
  - Its heating table leaves the "Est. 40 °C" column as "--" for four runs that tripped (7 A corroded, 11 A normal and corroded, 13 A normal), where MJST gives 105, 58, 7 and 46 min.
  - It omits the rule gates and the 3.0 SMPS/phase/mixed thresholds.
  - Its heating equations match the firmware constants.
- If either draft is reused, align its numbers with MJST.

### F25 (Minor): the web app shows stale or wrong values
- **Temperature hints.** The live card labels temperatures "≥ 60 °C warm" and "≥ 70 °C trip" (`app.js` l. 151–152, 1333–1334). The firmware warns at 39 °C and trips at 40 °C (estimated socket temperature). A user watching the app would think the plug is far from tripping when it is about to trip.
- **Feature cards wired to the wrong variables.** The element ids do not match what they show: `cycleNmseVal` shows pulse count per cycle, `deltaHfEnergyVal` shows the longest low-current run, `vSagPctVal` shows the low-current ratio (`app.js` l. 81–83, 1789 onward). The labels in `index.html` (l. 288–289) describe the right features, so the screen is correct; the code is just misleading to read.
- **Feature lists out of date.** Thesis Ch3 (`07_waveform_features.tex`) lists 20 features as logged, but v7.8.2-light logs 10. `feature-meta.js` marks 9 as deprecated. `guide.html` still describes older features. `sw.js` reports build `Web-v7.7.7`.
- **Admin mode** is a client-side switch only; anyone can turn it on in the browser (relevant to F7).
- **Time zone.** Range filters and timestamp parsing (`getRangeBounds`, `parseTsIsoToEpoch`) use the browser's local time, not Manila time. Harmless in the Philippines; wrong anywhere else.
- **Bandwidth.** Listeners on `ml_logs` and `ml_processed_logs` (limitToLast 200) download every CSV chunk to every open client.

### F26 (Major): files made or changed in the web app cannot be told apart from device captures once downloaded
- Uploaded CSVs are written into `ml_sessions` / `ml_logs` as "original" sessions next to device captures. Downloads and "Save Processed" give every file the same `family__device__trial_N__division.csv` name. Only a metadata flag (`uploaded_csv`, `processed_csv`) marks the difference, and it is not in the file name. The 20 synthetic files (F1) look exactly like real captures for this reason.
- `session.js` `ensureCsvHeadersAndLabelArc`: when a CSV without the runtime context columns is opened, re-exported or saved through the viewer, it fills `context_family_code_runtime` with the **true** family (`device_family_code`) and `context_family_confidence` with 1 whenever the family is known. `mergeRowMetadata` also overwrites each row's metadata with the session's. So any file that passes through the viewer can gain ground-truth context inputs, which is how a file like the synthetic set ends up with context equal to the label (F20).
- Paper: the data-provenance paragraph should say which files were device captures, which were synthetic, and that context columns in some files were filled from the label. Code fix: put the source in the file name and never fill runtime context from the label.

### F27 (Minor): smaller errors in the thesis text
- **Ch4.5** (`05_series_arc_fault_detection.tex` l. 68): 0.577% should be 0.574% (283 / 49,296).
- **Ch5** (l. 33–36) says the estimated socket temperature "reached the 40 °C trip threshold earlier" in corroded trials. The heating-protection table (`tab:ch4-heating-protection`, `04_socket_heating_protection.tex` l. 113–122) logs an estimate of 40.0 °C in only 3 of the 7 tripped runs; the others show a last logged estimate of 39.7–39.9 °C because the log interval is coarser than the trip (F4). Say "tripped earlier".
- **Appendix E**: the introduction says it covers "recorded and unrecorded devices", but there is only one heading, "Recorded Appliances" (l. 6), and all ten appliances sit under it. The last five (Electrolux vacuum, angle grinder, bench cutter, impact drill, heat gun) were never recorded for training. Add an "Unrecorded Appliances" heading before section E.6. The metric tables are captioned "Performance Matrix"; "Performance Metrics" is meant.
- **Appendix G** (proposal scope) gives 10–15 A and above 70 °C; the trials reached 17.3 A and 56 °C, and the trip is at 40 °C. Fine for a proposal, but the final text should not imply those limits were tested.
- **Appendix H**: the Gantt chart does not match the dates reconstructed from the data (Build and date timeline).
- **Ch4.4** says context improves arc detection, but no model without context was evaluated. Either add the baseline or soften the claim.
- **Current calibration.** My refit of the current calibration from the thesis points gives 5.519e-4, −2.884e-3, 1.25024, −0.02671; the thesis prints 5.56854e-4, −2.98472e-3, 1.25081, −0.0275572. Close but not identical, so the printed fit used slightly different points or weights. The voltage cubic refit matches exactly.

### F28 (Minor): training-code quality points
- **Threshold tuning per fold.** In cross-validation the decision threshold is re-optimised on each fold, so CV scores are optimistic. The GUI's automatic escalation (retrain until validation targets are met) also overfits the validation set.
- **Context split leaks frames.** `train_context.py` uses a row-level `StratifiedShuffleSplit` on the averaged vectors; with one vector per session this is a session split, but any rerun with per-frame rows would leak frames between train and test.
- **Rule-scored negatives.** `arc_like_score` marks 13,760 strong and 12,625 soft arc-like negatives at HEAD (13,838 and 13,204 at `1980235`, F10).
- **Missing features become 0** with only a warning (`prepare_data.py`, compatibility fill), so a CSV from another firmware version trains silently on zeros.
- **Family thresholds** are calibrated on rows grouped by the true family but applied by the runtime family, which F20 shows often differs.
- **Tolerance neighbour weights** (`apply_arc_tolerance_policy`) use the median positive weight as a reference only in expanded mode; in the default soft mode the neighbours are scaled from their own weight (confirms F10).
- The GUI defines some methods twice (the later definition wins); `build.py` would crash on an equation-number marker split across Word runs; `manuscript/mjst/README.md` calls the thesis the source of truth, which this review shows it is not in several places.
- Trainers `train_et.py` and `train_duel.py` mirror `train_rf.py` (same splits, thresholds and winner policies); no separate problem found. All 101 raw files declare feature-space version 9, so the unit conversions in `coerce_log_feature_space` are not applied to any of them.

### F7, additions (2026-12-19, from reading `app.js`, `session.js` and `WifiHandler.cpp` in full)
- The app can also delete the whole cloud `history` (Clear button, `db.ref("history").remove()`, `app.js` l. 1682) and delete recording sessions. That is one way the trial log could have been lost (Build and date timeline).
- It can publish OTA (writes `/ota` and `/controls/ota_check_token`; the https check is only in the browser), request a firmware revert, and send relay on/off, fault-clear and open-portal tokens. All without sign-in.
- **Open portal.** An `open_portal_token` write makes the firmware drop its Wi-Fi connection and open an access point named "TinyML-Smart-Plug" with **no password** (`WiFi.softAP(WIFI_PORTAL_SSID)`, `WifiHandler.cpp` l. 61; 45 s manual window, 240 s portal). So an unauthenticated database write can take the plug offline and open an unprotected configuration network nearby.
- OTA firmware downloads follow redirects, fall back to `setInsecure()` (no certificate check), accept older versions (downgrade), and roll back only after 3 crash boots.
- Wi-Fi state changes use blocking `delay()` calls of 20–60 ms; they run only during reconnects and the portal, but each one stalls the arc chain (F3).

### F12, additions (2026-12-19)
- The sweep at HEAD (`tinyml/benchmark/gen0`) had a pool of 8 features and 219 combinations, hit its 30-minute budget during the final duel, fully evaluated 1 of its 2 finalists, and met 0 of its constraints. It recommends halfcycle asymmetry, residual crest factor, THD, mid-HF spectral flux and the z-score, which is not the deployed set either.
- The ranking functions in `train_feature_subsets.py` (l. 270–420) all fall back to test accuracy and test balanced accuracy after the validation keys, confirming the test-set tie-break.

---

## Synthesis

### By section of the MJST draft
| Section | State | Findings that touch it |
|:--|:--|:--|
| Abstract | Numbers match the thesis tables. Wording on 27 kHz and "without cloud dependence" needs care. | F7, F8, F24 |
| Introduction | Sound; one citation gap (BFP statistic) already open. | — |
| System and hardware | Accurate on parts; misses voltage protection and the remote clear/relay/OTA paths. | F7, F8, F23 (anti-aliasing, possible ADC mismatch on the PCB) |
| Calibration | Coefficients match the firmware exactly, but they date from Apr 28, after most trials, and the revalidation table has patterns a reviewer may question. | F18, F22, F27 (current refit), timeline |
| Overload | Matches the current firmware, but the overload trials ran on the older 60 s continuous rule; under the described rule Trial 5 and an omitted sixth run would have tripped. | F19 |
| Heating method | Equations match the current code, but the logged estimates in Table 3 / Fig. 4 do not follow them, the model clock is loop-rate dependent, and one branch is a current-only trip. | F4, F5, F6, F23 (IR reference) |
| Arc method: context model | Window, data and training-vs-runtime alignment are all off. | F1, F3, F9, F11 |
| Arc method: forest, rules, persistence | Constants match the current code; the "indicator" counts and the per-frame timing do not describe how the code behaves; the forest's context inputs were per-capture constants in training. | F3, F17, F20 |
| Arc method: training and labels | Soft-positive, labelling and weighting descriptions are wrong in ways a reviewer can check from the public repo. | F10, F12, F15, F21, F26, F28 |
| Arc method: generator | Too thin; gap and electrode data missing; open loop not stated. | F13, F14 |
| Trials | No build or date; builds changed during the test window. | F2 |
| Results: sensors, overload | Sensor table matches the thesis but has odd error patterns; overload Table 2 was produced by a different rule. | F19, F22 |
| Results: heating | Table values match Appendix D, but Appendix D's estimate column is inconsistent with Eq. 5–6. | F4 |
| Results: arc trials | Counts verified against Appendix E (96/100, 1 FP, errors only on brushed motors). The 5 unseen appliances (47/50) are a deliberate generalisation test within the trained families and should be presented as such. No CIs. | F17; F20 tested and unlikely to explain the brushed-motor misses |
| Results: offline | Matches the recovered evaluation. Must not be confused with the thesis's numbers. | F16, F24 |
| Limitations, conclusion | Honest about scope; missing the new items (synthetic context data, stale context inputs, per-pass timing, unauthenticated remote control, label independence, test dates). | F17, F20, F26 |

### By region of the system
- **Sensing and DSP** (CurrentSensor, VoltageSensor, TempSensor, ArcDetection): implemented as described, with small omissions (actual fs, digital AAF, a third of samples skipped). No correctness problem found in the feature formulas checked against Eq. 9 and the paper's definitions.
- **Protection logic** (main loop, ProtectionManager): overload is clean and time-gated. Arc and heating logic are not time-gated: the arc chain and the socket model run once per loop pass, so their behaviour depends on how fast the loop runs, and the loop drops frames during cloud calls (F3, F5). This is the main engineering defect.
- **ML pipeline** (prepare → train → export): grouped splits and grouped CV are real and correct. Provenance is the weak point: the forest's context inputs were per-capture constants (vacuum and fan arcs latched as resistive, synthetic files carry the label; F20), one kettle arc segment is dropped by name since v7.8.1 (F21), and no report for the deployed forest, a context model trained on partly synthetic data that was tagged real by file name, a training window that does not match runtime, and heuristic weights that the paper does not mention (F1, F9, F10, F11).
- **Evaluation**: the 200 live trials are the strongest evidence and their counts are internally consistent, but the build they ran on cannot be identified from the record (F2). The heating trials' logged estimates disagree with the printed model (F4).
- **Cloud and app**: monitoring works, but unauthenticated writes can clear faults, switch the outlet on, repoint OTA, wipe the history and open a password-less access point (F7 and additions). The generator's credentials are public (F13). The app shows wrong temperature limits (60/70 °C instead of 39/40 °C) and stale feature lists (F25), and it erases the line between device captures and uploaded, processed or synthetic files (F26).
- **Measurement references**: the IR thermometer under-reads on metal and is used to fit the heating gains; the analogue filter limits but does not prevent aliasing; the PCB may carry a different ADC from the one named (F23). The revalidation tables need their raw readings kept (F22).

### By partition: what the device does, what was trained, what was tested, what is written
1. **Device truth (current firmware)**: thresholds and constants match the paper. Behaviour does not match the paper's description in three places: per-pass persistence (F3), context window (F9), loop-dependent socket model (F5).
2. **Training truth**: forest trained on real Apr 14 captures with grouped splits, but with context inputs that were per-capture constants and never brushed, SMPS, phase or mixed (F20), and with one more kettle segment than the thesis counts (F21); context model trained on 30 real + 20 synthetic sessions, one vector each, on the first ~1.5 s (F1, F9, F11); soft positives are weak negatives (F10).
3. **Test truth**: 200 trials with consistent counts, build likely v7.8.2-final but unconfirmed (F2, timeline); overload trials on the old 60 s rule (F19); heating trials with an estimate column no known build produces (F4); offline metrics only for the recovered forest (first pass).
4. **Written truth**: the MJST draft is closer to the code than the thesis (it has the rule gates and the 280-tree model), but it describes an idealised device. The thesis reports a non-deployed model with duplicated test rows (F16), omits the rule gates and has small arithmetic and wording slips (F27). The ASEAN and IEEE drafts carry the thesis's non-deployed numbers forward, and the IEEE draft names the 160-tree model as deployed (F24).

The four partitions agree on the headline counts (96/100, 1 FP, heating trip order, overload latency) and disagree on how those results were produced.

### Whole
The paper's empirical core (sensor errors, overload behaviour, the ordering of heating trips, and the 200-trial arc counts) is consistent across the thesis, the appendices and the MJST draft. What is not yet defensible is the mechanism the paper attributes those results to:
- the context model, which is central to the "load-context-aware" claim, was trained on a different start-up window from the one it sees at runtime and on 40% synthetic data;
- the persistence timing is an idealisation of code that runs per loop pass;
- the heating estimate printed in Eq. 5–6 is not the one that produced Table 3;
- the forest's context inputs were per-capture constants in training, so the paper overstates what the forest learned from context, although swapping the context changes its output only slightly (F20);
- the overload results came from a rule the paper does not describe (F19);
- and no record ties the arc trials to a firmware build (likely v7.8.2-final, late April to May, unconfirmed).

None of these necessarily overturns the trial results. Each one makes a methods statement in the paper wrong or unverifiable, and several are checkable by a reviewer from the public repository. Before submission, the most valuable steps are, in order:
1. Confirm the arc-trial dates and build, and the heating-trial build (F2, F4); the synthetic sessions are now confirmed as intended and must be disclosed (F1).
2. Measure loop passes per frame on the device in trial mode (a counter in the serial log is enough), then either describe the real timing or gate the arc chain on fresh frames (F3, F5).
3. Rewrite the context-model paragraph around what the firmware does, or retrain it on the runtime window with real data only and re-run a subset of trials (F9, F1).
4. Correct the method descriptions in F10, F14, F15, F17 and F20; redo or redescribe the overload trials (F19); add the missing limitations and CIs.
5. Keep the raw sensor-revalidation readings ready and check the table's transcription (F22); rename the dropped kettle file (F21).
6. Lock down the database rules and rotate the generator credentials before the repository is cited (F7, F13).

### Full coverage list (completed 2026-12-19)
Francis asked whether everything was read one by one, then by section, then as a whole. The honest answer on 2026-12-18 was no: several files had only been skimmed. This list is the state after the completion pass.

**How far each item was read**
- **Full**: every line read.
- **Data, by script**: every row processed by a script (named in the findings), not read by eye.
- **Scanned**: read quickly for anything that could affect a claim; nothing found that could.
- **Not read**: with the reason.

**Passes**
- **F (file)**: the file on its own.
- **S (section)**: checked against the other sections of the same document, or the other functions of the same module.
- **R (region)**: checked with the rest of its subsystem (sensing, protection, ML pipeline, cloud and app, evaluation, writing).
- **P (partition)**: placed in one of the four partitions (device, training, test, written) and compared with the other three.
- **W (whole)**: counted in the whole-project judgement above.

#### Manuscripts
| Item | Read | Passes |
|:--|:--|:--|
| `manuscript/mjst/manuscript.md` (212 lines), every section | Full | F S R P W |
| `mjst/references.bib` (keys against citations), `mjst/build.py`, `mjst/README.md` | Full | F S R |
| `mjst/apa.csl` | Not read (standard citation style file) | — |
| `mjst/analysis/` `eval_deployed.py`, `event_eval.py`, `header_forest.py`, `README.md` | Full (written in the first pass, re-audited 2026-12-19) | F R P |
| `mjst/analysis/overload_replay.py` | Full (written in this review) | F R P |
| `mjst/MJST_Manuscript_TinyML_Smart_Plug.docx` | Not read (built from `manuscript.md` by `build.py`) | — |
| Thesis front matter: `misc/title`, `approval_form`, `abstract`, `acknowledgement`, contents lists | Full | F S W |
| Thesis `misc/references.tex` (383 lines) | Full (first pass) | F S |
| Thesis Ch1 (420), Ch2 (777) | Full | F S P W |
| Thesis Ch3, sections 01–09 (2,247 lines), figures | Full; figures viewed | F S R P W |
| Thesis Ch4, sections 01–07 (943 lines) | Full; every table recomputed or checked | F S R P W |
| Thesis Ch5 (106) | Full | F S P W |
| Appendix A (113), F (209), G (227), H (38), I (49) | Full | F S P W |
| Appendix B (79) | Full; the two PCB images viewed but not zoomed (F23) | F S R |
| Appendix C (6,445), D (6,374) | Data, by script: all 20 tables parsed and matched to `char_*.dat` and `protect_*.dat` | F S R P W |
| Appendix E (2,576) | Full (all 10 per-appliance tables) | F S P W |
| `figures/ch4/data/*.dat` | Data, by script (F4 checks every row) | F R P |
| Thesis `main.tex`, `guide.txt` | Full (structure); `guide.txt` is an editing guide with no claims, scanned | F |
| Thesis `style/thesis_preamble.tex` (213) | Scanned (layout macros) | — |
| Thesis `build/` (40 wrapper files), `word/` (57 export files), the compiled PDF | Not read (wrappers, export tooling and output, per `guide.txt`) | — |
| ASEAN draft `manuscript/asean/main.tex` (321) | Full | F S P W |
| IEEE draft `manuscript/ieee/main.tex` | Full body text; bibliography entries scanned | F S P W |
| ASEAN `base/` (17), `references`, PDFs; IEEE `template/` (4), `references.bib`, PDF | Not read (conference templates and outputs) | — |

#### Firmware (plug)
| Item | Read | Passes |
|:--|:--|:--|
| `src/main.cpp` (2,483), `src/ArcDetection.cpp` (1,869), `src/ProtectionManager.cpp` | Full | F S R P W |
| `src/CurrentSensor.cpp`, `VoltageSensor.cpp`, `TempSensor.cpp` | Full | F S R P W |
| `src/Notification.cpp` (592), `src/WifiHandler.cpp` | Full | F S R |
| `src/FirebaseNetwork.cpp`, `src/UpdateManager.cpp` | Every control, history, live-data, OTA, TLS and rollback path in full; telemetry string formatting scanned | F S R P W |
| `include/MainConfiguration.h`, `TinyMLFeatureLayout.h`, `TinyMLContextModel.h`, `ProtectionManager.h`, `ArcDetection.h`, `CurrentSensor.h`, `TempSensor.h`, `VoltageSensor.h`, `WifiHandler.h`, `UpdateManager.h` | Full | F S R |
| `include/Notification.h` | Full except private display helpers (scanned) | F R |
| `include/FirebaseNetwork.h` | Public interface and token members in full; private helpers scanned | F R |
| `include/TinyMLTreeEnsemble_RF.h`, `tinyml/model/*.h` | Metadata read; all 280 trees parsed and executed by `header_forest.py`; copies compared by hash | F R P W |
| `platformio.ini`, `partitions/*.csv`, `firebase.json`, `.firebaserc` | Full | F R |
| `firmware/*.bin` (2) | Not read (binaries; identified by name only) | — |
| `lib/README`, `test/README`, `.vscode/`, `ws/thesis.code-workspace`, root `README.md` (2 lines), `LICENSE` | Placeholders and editor settings: scanned or not read | — |

#### Arc generator
| Item | Read | Passes |
|:--|:--|:--|
| `arcstep/src/main.cpp`, `include/MotionConfig.h`, `include/Pins.h`, `platformio.ini` | Full | F S R P W |
| `arcstep/include/Secrets.h` | Presence only; values deliberately not read or copied (F13) | F |
| `arcstep/lib/README`, `test/README` | Not read (placeholders) | — |

#### Training pipeline
| Item | Read | Passes |
|:--|:--|:--|
| `tinyml/trainer/train_rf.py` (437), `train_context.py` (502), `train_et.py` (437), `train_duel.py` (636), `generation_paths.py` (365) | Full | F S R P W |
| `tinyml/trainer/tinyml_common.py` (4,465) | Full (last ranges finished 2026-12-19) | F S R P W |
| `tinyml/trainer/prepare_data.py` (1,774) | Full (last ranges finished 2026-12-19) | F S R P W |
| `tinyml/trainer/train_feature_subsets.py` (2,018) | Full (last ranges finished 2026-12-19) | F S R P W |
| `tinyml/tinyml_trainer.py` (GUI, 3,094) | Training, escalation and recommendation logic in full; window layout (l. 142–930) and report display (l. 2058–3094) scanned | F S R P |
| `tinyml/benchmark/gen0/*` (8 reports) at HEAD and 5 earlier commits | Full | F S R P W |
| `tinyml/trainer/lib/*.joblib` | Not loaded (binary; none exists for the deployed forest) | — |
| `tinyml/data/gen0/raw/` (101 captures) | Data, by script: dates, notes, labels, counters, runtime context columns, feature-space version | F R P W |
| `tinyml/data/gen0/arc_training.csv`, `load_context.csv`, and the same at `1980235` | Data, by script | F R P W |

#### Web app and cloud
| Item | Read | Passes |
|:--|:--|:--|
| `pwa/app.js` (2,965), `pwa/session.js` (3,195) | Full (2026-12-19) | F S R P W |
| `pwa/index.html`, `pwa/guide.html` (all text), `guide.js`, `sw.js`, `feature-meta.js`, `manifest.json` | Full | F R |
| `pwa/404.html`, `pwa/styles.css` | Scanned (presentation only) | — |
| Firebase `history` and `ml_sessions` | Data, read-only download (no writes) | F R P W |

#### What remains unread, and why it does not matter for the paper
Only generated outputs (PDFs, the .docx, `build/`, `word/`), templates (ASEAN `base/`, IEEE `template/`), binaries (`.bin`, `.joblib`), placeholders and styling. None of them states a result or runs on the device, except the two firmware binaries, which were identified by name and matched to their commits. `Secrets.h` was left unread on purpose.

---

## Francis's answers to the second-pass questions (2026-12-18, 23:30 local)
- **Q1, which build ran the trials:** he does not remember and asked me to reconstruct it from the CSV timestamps, the build names and the repo history. Done below (Build and date timeline).
- **Q2, synthetic context runs:** intended. No real SMPS (or the other devices) was tested and time was short, so synthetic start-ups were made to give the context model data for SMPS and other families. Consequence for the paper: the synthetic runs must be disclosed in Methods and Limitations, with how they were generated. Note that the synthetic set is not only SMPS: it also covers the 55 W stand fan (inductive, a family with real data), the refrigerator and the dimmer (F1). Because the SMPS, phase and mixed thresholds are above 1 (3.0 or 5.0), a real load that the synthetic-defined centroids pull into one of those families gets no model-based arc protection at all; say so.
- **Q3, model prediction visible while labelling:** yes. In collection mode the CSV has a `model_pred` column (0/1) and the spikes where it agrees with the forest are visible. He then adjusted how features were computed and tried many feature sets until the optimizer showed which were best. He also explains the blanking windows: a quick off/on can look like an arc because of the appliance's stored energy, and the training captures never switched the load off and on, so the model could not tell an intermittent arc from switching; the turn-on and transient blanks cover that.
  - For F15: the labels were made with the previous model's output on screen, so the paper should say the marks were placed on feature traces with model assistance, and treat label independence as a limitation.
  - For F12: Francis says the optimizer picked the deployed features, but none of the four saved sweep reports recommends the deployed six. Ask whether a sweep output that does exists outside the repo; otherwise describe the selection as iterative and manual, guided by the optimizer.
  - For the blanks: the rationale is sound and should go in the paper, together with the consequence that the training data contain no switching events (a limitation), and that the 1.6 s turn-on blank removes the frames the context model was trained on (F9 stands).

## Francis's answers to the third-round questions (2026-12-20) and how they fit the repo

Read this section, the Dec 18 answers above, and the findings before asking Francis anything. Several Dec 20 questions repeated things he had already answered on Dec 18 (model output visible while labelling, synthetic context runs, feature selection) or that the repo already shows (remote control, F7). Do not ask him again.

- **Corresponding author:** Francis M. Peña, engr.francispena@gmail.com (in the manuscript).
- **Arc generator (repo `arcstep/` plus his answer):**
  - Electrodes: 18 AWG solid copper wire, chosen to resemble household copper wiring. Graphite was the first plan but was not used (cost and availability).
  - The copper chars after use and sometimes welds shut, so the contacts were cleaned or replaced from time to time. The contacts were later put inside an enclosure for safety.
  - Motion: a four-phase stepper, half-stepped through IN1–IN4 (GPIO 1–4) on a ULN-type driver. It is open loop, with no limit switch or position feedback.
  - Travel: Francis says the moving electrode travels "roughly 200 mm, then it touches". The code cannot confirm a distance, because step count to mm depends on the mechanism. `TEST` makes one forward stroke of 320 half-steps at 320 µs per step, dwells 10 ms, and returns. Step count, speed and pause are MQTT sliders (1–1200 steps). Arcs form at both contact and separation.
  - Controller: Francis remembers an ESP32-S3 SuperMini. `arcstep/platformio.ini` builds for `lolin_c3_mini`, an ESP32-C3 target, and an S3 board cannot run a C3 binary, so the board is probably an ESP32-C3 SuperMini. The paper says "ESP32 SuperMini board" until he confirms.
  - Control: preset MQTT commands (TEST, TEST_REV, jog, and the sliders) from a phone or laptop dashboard through a cloud broker. F13 (credentials in the public repo) still stands.
- **Which build ran the trials:** he does not know. He says acquisition and feature computation did not change across builds; the order was collect, train, deploy. F2 (the arc model itself changed between builds) still stands. The paper now says only that acquisition and feature code were unchanged.
- **Context-model data (F1), with a conflict to resolve:**
  - Dec 20, Francis asked not to call them synthetic. In his words, they are household appliances that could not be risked in the arc experiments, so only their normal operation was used, for the context model.
  - The files themselves (20 `__start.csv` for the 55 W stand fan, refrigerator, 100 W dimmer and 65 W charger) show they were generated, not recorded:
    - `notes = synthetic_15s_start`;
    - exactly 500 rows at `frame_dt_ms = 30.0`;
    - session epoch 2026-04-24, but committed 2026-04-15 in `5a030c4`;
    - first-row `i_rms = 0.0`.
  - On Dec 18 he also said they were made intentionally, because no real SMPS was available.
  - Paper wording therefore avoids the word "synthetic", but must not say they were recorded. It says their start-up profiles were generated rather than recorded, and that these appliances got no arc trials.
  - **Decided (Dec 20, Francis):** drop the four appliances from the paper's data description. The paper now describes the resistive, inductive and brushed centroids as fitted to 30 recorded start-ups of six appliances (plus provisional 55 W fan profiles in the inductive centroid). It says the rectifier, phase and mixed centroids are provisional, were set up only to route such loads to desensitized arc thresholds, were not fitted to recorded appliances, and were not evaluated. Do not describe them as recorded.
- **Arc labels (F15):**
  - During each capture he counted the arcs he saw at the contact.
  - Afterwards, in the PWA session viewer (`pwa/session.js`: `setArcMarkers`, arc editor, and the segment splitter that writes start/steady/arc CSVs per family, device and trial), he marked the centre of each evident spike or dip.
  - Training adds soft-positive neighbours (`tinyml_common.py`, soft_neighbor_weight 0.30; see F10).
  - `model_pred` is in the viewer's default series (Dec 18 answer), so F15 stands as a limitation. The paper now names a single annotator and per-frame traces.
- **Remote control (F7):** confirmed and intended. The PWA switches the relay on and off, clears faults, and can trigger OTA, through Firebase `/controls/*_token`. It raises browser notifications on faults (`app.js` `showNotification`; the app must be running, there is no server push). The paper now describes remote switching, fault clearing and notifications, and lists access control as not evaluated.
- **Sampling:** 27 kHz nominal, about 26.4 kHz measured; both are now in the paper. His rationale: the arc studies cited use about 8–10 kHz of content, and 27 kHz gives a 13.5 kHz Nyquist limit above the 9.98 kHz anti-aliasing cut-off.
- **Heating log interval:** 1 to 15 min. Intervals lengthen once the temperature plateaus; this is now in the Table 3 caption.
- **Feature selection (F12):** Francis says the optimizer chose them, possibly after he removed features he knew were confusing, and to check the training logs. The saved sweeps do not recommend the deployed six (F12). The paper makes no claim about how the features were chosen, so leave it that way.
- **Uncertainty:** he agreed to 95% Wilson intervals. They are added to the arc results with a note that trials are not independent.
- **Photos:**
  - The LaTeX folder images (`G:\My Drive\ADNU\Thesis\TinyML Smart Plug\Manuscript (LaTeX)`) are the same low resolution as the repo's.
  - Full-size 4096×3072 originals are on his phone (Phone Link folder `C:\Users\Ancy\CrossDevice\V2441\...\DCIM\Camera`):
    - enclosure: IMG_20260422_175432 and _175442;
    - heating bench: IMG_20260415_165707 and _165709 (face and motorcycle plate must be blurred);
    - arc bench: IMG_20260414_113521 and _113525.
  - He approved copying only those six. Never open other phone or cloud files without asking.

## Build and date timeline (reconstructed 2026-12-18)
Sources: git history (all commits Mar 15 – May 19), the model headers at each commit, the raw CSV timestamps, and a read-only download of the Firebase `history` (759 status events, each tagged with `fw_version`) and `ml_sessions` metadata (92 sessions). Nothing was written to Firebase. Times are Philippine time (UTC+8).

### What each build contained
| Build (commit, time) | Arc forest | Family thresholds (R, I, SMPS, phase, brush, mixed / unknown) | Arc counter (+inc / −dec / trip) | Context window | Notes |
|:--|:--|:--|:--|:--|:--|
| v7.4.5 (`5a030c4`, Apr 15 08:48) | older | – | +1 / −2 | 5 s | data and context model committed |
| **v7.6.6** (`1980235`, Apr 15 14:50) | **deployed 280-tree, 13-input** | 0.48, 0.48, 0.78, 0.78, 0.48, 0.78 / 0.78 | +2 / −1 / 6 | 5 s | |
| v7.6.7 (`c42cdd6`, Apr 15 15:01; `e1c27ca` Apr 16 03:00) | deployed | same | +2 / −3 / 6 | 5 s | 300 ms restrike window; heating curve model, trip 55 °C |
| v7.7.4b (`6c9270a`, Apr 16 13:08) | **different 280-tree, 14-input** (edge-spike, crest factor, HF energy) | 0.15, 0.15, 0.72, 0.72, 0.95, 0.72 / 0.72 | +2 / −10 / 10 | 5 s | |
| v7.7.6 (`ac859e3`, Apr 16 13:43) | 14-input | same | **+2 / −6 / 8** | 5 s | overload = 60 s continuous timer at 14.5 A |
| v7.7.7 (`73a1353`, Apr 17 08:17) | 14-input | 0.30, 0.30, 0.72, 0.72, 0.95, 0.72 / 0.72 | +2 / −6 / 8 | 5 s | overload score added; heating dead-band model, trip 40 °C |
| v7.7.8 (`9367a62`, Apr 17 08:28) | 14-input | same | +2 / −6 / 8 | 5 s | heating Eq. 5–6 added |
| v7.8.1 (`5cdc49d`, Apr 20 11:26) | 160-tree, 12-input | 0.36, 0.25, 0.55, 0.55, 0.25, 0.55 / 0.55 | +2 / −4 / 4 | 5 s | relabelled data |
| v7.8.2 (`513e42a`, Apr 21 21:05) | deployed | 0.48, 0.48, 0.78, 0.78, 0.48, 0.78 / 0.78 | +2 / −6 / 8 | 5 s | first build with the deployed forest **and** the paper's counter |
| v7.8.2-final (`9acd757`, Apr 28 13:51) | deployed | 0.48, 0.48, **3.0, 3.0**, 0.48, **3.0** / 0.78 | +2 / −6 / 8 | 5 s | **current calibration changed to the coefficients printed in the paper** |
| v7.8.2-light (`046c28e`, May 19 03:45) | deployed | `include/`: SMPS 5.0; `tinyml/model/`: 3.0 | +2 / −6 / 8 | **2 s** | the repo's current state |

- The context model header is identical in every build from Apr 15 to May 19 (means 0.183, 17.58, …). Only its acquisition window changed (5 s until Apr 28; 2 s on May 19). So the paper's "first 5 s" is right for every April build; F9's training-window and blanking mismatch still stands.
- The rule gates, blanking windows (1.6 s, 0.9 s), the leaky score (+7/−1, fire at 10) and the signature gate are unchanged across all these builds.
- Firebase shows builds that are **not in git**: v7.7.0–v7.7.3, v7.7.4, v7.7.5, v7.7.8-guarded, v7.7.8-fp1, v7.7.8-fn1, v7.7.9, v7.8.0 and v7.8.1-t2. Their exact model and thresholds cannot be recovered. Francis said the Apr 17 guarded/fp1/fn1 builds used the same model with hand-tuned thresholds; the nearest commit (v7.7.8) carries the 14-input forest, not the deployed one.
- **The configuration described in the paper (deployed forest + 3.0 thresholds + +2/−6/8 counter + printed calibration) first existed on Apr 28 (v7.8.2-final).** The nearest earlier match is v7.8.2 on Apr 21 (0.78 instead of 3.0 thresholds, old calibration). No build inside Appendix G's testing window (Apr 6–20) combined the deployed forest with the paper's counter: the deployed forest ran only Apr 15 14:50 – Apr 16 ~13:00 (counter +2/−1/6 or +2/−3/6).

### What the data and cloud log show was done when
| Date (UTC+8) | Build on device | Activity | Evidence |
|:--|:--|:--|:--|
| Apr 14 11:17–16:46 | v7.4.x | All 25 arc, 25 steady and 30 start-up training captures | raw CSV epochs, `ml_sessions` |
| Apr 15 08:48 | – | 20 synthetic start-up files committed, carrying invented Apr 24 timestamps (11:09–13:25), i.e. nine days in the future | git vs file epochs; Francis confirmed they are synthetic |
| Apr 15 14:09–17:18 | v7.6.6 | 11 arc trips (each trip logs two ARCING events), 28 overload warnings, resistive loads | history |
| Apr 16 08:10–13:46 | v7.7.0–v7.7.5 | short arc tests on brushed and other loads; HEATING events at 45–50 °C with no load (thermistor test, trip then at 55 °C) | history |
| **Apr 16 14:53–16:05** | **v7.7.6** | **The six overload recordings**; the sustained-overload trip at 15:21:35, 17.28 A | `ml_sessions` "overload_testing" trials 1–6; history |
| Apr 16 17:20 – Apr 17 01:00 | v7.7.6–v7.7.7 | four long resistive runs (15–27 min), probably heating characterisation | history |
| Apr 17 09:36–11:26 | v7.7.8, guarded | SMPS charger plug-ins tripping as ARCING at 0.1–0.26 A (the reason the SMPS thresholds were later raised) | history |
| Apr 17 11:11–13:12 | guarded, fp1, fn1 | about 26 arc trips on resistive, brushed (inrush up to 18 A) and inductive loads | history |
| Apr 17 13:59–14:07 | fn1 | one heating trip: 12.2 A, estimate 39 °C at 14:05:20, 40 °C at 14:06:49, load ran 7 min 22 s | history |
| Apr 19 evening | – | all 25 arc captures re-marked | `ml_processed_sessions` (first pass) |
| Apr 20 05:37–12:44 | v7.7.9, v7.8.0, v7.8.1-t2 | arc trips on resistive, inductive and brushed loads; 3 "validation" recordings at 12:18–12:44 | history, `ml_sessions` |
| Apr 21 20:49–21:03 | v7.8.2 | 4 arc trips | history |
| Apr 29, May 1 | v7.8.2-final | 2 and 3 arc trips | history |
| May 19–20 | final, light | a few arc trips; one gen1 recording | history, `ml_sessions` |

- **The 200 arc trials are not in the cloud log.** Each trip writes an ARCING event and each load run writes a "LOAD – family | duration" event, so 200 trials would leave about 97 trips and about 200 load runs. The whole history holds about 90 trips and 133 load runs, spread in bursts of 2–26 trips over ten builds. The trials were probably run with the device offline (or the history was cleared; the PWA has a Clear button and the log starts on Apr 15 14:09). Their build therefore cannot be identified from data. If they were run inside Appendix G's window (Apr 6–20) on a build with the deployed forest, it can only have been v7.6.6/v7.6.7 (Apr 15 afternoon to Apr 16 midday), whose counters (+2/−1/6, +2/−3/6) and SMPS/phase/mixed thresholds (0.78) differ from the paper. Ask Francis whether the trials could have run after Apr 21 (the device was still being used on Apr 29, May 1 and May 19–20); if so, the paper's description fits v7.8.2-final and Appendix G's dates need correcting.
- **Heating protection trials:** only one heating trip reached the cloud (Apr 17, fn1, 12.2 A, about 7 min). Its current sits between Appendix D's corroded 11 A run (11.28 A device reading, 7 min) and corroded 13 A run (13.23 A, 5 min), so it may or may not be one of them. The other six trips (up to 120 min long) are not in the log. The trip threshold of 40 °C first existed on Apr 17 08:17, so all Appendix D trips ran on Apr 17 or later, on v7.7.7 or a later build; v7.7.7 still used the dead-band model, not Eq. 5–6 (F4).

### F19 (Critical): the overload trials ran on a different trip rule from the one the paper describes, and under the described rule Table 2 would change
- The six overload recordings (`ml_sessions`, division "overload_testing", Apr 16 14:53–16:05) were made on **v7.7.6**. Its sustained-overload rule trips after the instantaneous RMS current stays at or above 14.5 A for 60 s without a break; any dip restarts the timer. The paper's rule (1 s average, score every 10 s, +1 above 14.5 A, −1 below 14.1 A, trip at 6) was added the next morning (v7.7.7, Apr 17 08:17).
- Five recordings match Table 2 row for row on loaded mean current and voltage (12.87/231.8, 12.33/229.5, 13.36/229.6, 17.30/224.0, 14.42/229.1). Trial 4's load was on for 61.4 s, and the 60 s timer reproduces the trip at 60.4 s, so the 61.3 s latency is the timer, not "six 10 s steps" (the numbers coincide).
- I replayed all six recordings through the paper's rule (`analysis/overload_replay.py`, the firmware's 1 s average, hysteresis and 10 s steps):
  - **Trial 5 (14.42 A mean) would have tripped at about 70 s** (73 s with a 1% lower current calibration; no trip with 2% lower). Table 2 reports no trip.
  - **A sixth recording that Table 2 omits** (1.5 kW kettle + water heater + 500 W lamp, 15.19 A mean, peak 16.81 A, 74 s) **would have tripped at about 64–65 s** under the paper's rule. The device did not trip because the current dipped below 14.5 A every few seconds.
  - Trials 1–3 would not trip under either rule.
- Table 2 also gives Trial 1's peak as 14.85 A; its recording peaks at 14.15 A (Trial 3's peak is 14.86 A, so this is likely a copying slip).
- Fix options: (a) describe the rule that was tested (60 s continuous above 14.5 A) and report all six runs; or (b) keep the score rule in the paper and re-run the overload trials on the current firmware. Either way the sentence explaining why Trials 1, 3 and 5 did not trip must change.

### Other timeline consequences
- **Calibration (Table 1):** the current-calibration coefficients printed in the paper were committed on Apr 28. The overload, arc and (Apr 17) heating runs used the previous coefficients. The difference is small (+1.2% at 5 A, 0% at 10 A, −0.9% at 14.4 A), but Table 1's revalidation describes the Apr 28 calibration, which none of the April trials used. Say when calibration and revalidation were done.
- **Appendix G:** arc data collection is dated 16 Mar – 1 Apr, but all training captures are from Apr 14 (F18); testing is dated 6–20 Apr, but the overload trials are Apr 16, the paper's arc configuration dates from Apr 21/28, and the heating trips are Apr 17 or later. Appendix G needs to be redone from these dates.

### Francis on when the arc trials ran (2026-12-18, 23:43 local)
- Asked whether the 200 arc trials could have run after Apr 21, he answered "I think so yes". This is **likely but unconfirmed**.
- If it holds, the trials ran on v7.8.2 (Apr 21) or, more likely, v7.8.2-final (Apr 28 onward). The final build is the only one that matches everything in the paper: the deployed forest, the 3.0 SMPS/phase/mixed thresholds, the +2/−6/8 counter, the printed calibration and the 5 s context window. The cloud log shows the device in use on Apr 29, May 1 and May 19–20, but only a few trips each day, so the trials themselves were still offline.
- What follows for the paper: date the arc trials "late April to May 2026, on firmware v7.8.2-final" (once confirmed), and correct Appendix G. F2 then reduces to a dating error, not a model mismatch. Before May 19 the context window was 5 s; if any trials ran on May 19–20 under v7.8.2-light, those used 2 s.
- Still open: anything that confirms the dates, such as phone photos with timestamps, the Appendix E data sheets, or messages arranging lab time.
