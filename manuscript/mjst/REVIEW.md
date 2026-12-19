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

## Decisions log
- 2026-12-18: Describe the firmware rule gates and the two-frame trip as a deliberate FP/FN trade-off (Francis).
- 2026-12-18: Arc protection disabled for SMPS, phase-angle and mixed loads, because there is no arc training data for them and an SMPS plug-in caused false arcs (Francis).
- 2026-12-18: Report the recovered frame and event metrics for the deployed forest, with the caveat. Describe the Apr 15 training data (31,546 frames, 717 marks), not the thesis's relabeled counts (30,821, 283), because that is what the deployed model learned from.
- 2026-12-18: The draft now states the arc model's scope (3 families, 5 appliances) in the abstract, methods, results, limitations and conclusion, and gives the SMPS plug-in false trip as the reason arc trips are disabled for rectifier, phase-angle and mixed loads.
