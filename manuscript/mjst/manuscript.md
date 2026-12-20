---
title: "TinyML Smart Plug for Complementary Protection Against Progressive Fire-Inducing Electrical Faults in Residential Circuits"
bibliography: references.bib
csl: apa.csl
link-citations: false
---

::: {custom-style="Author"}
Francis M. Peña^1\*^, Jett M. Lumabi^1^, Alex A. Alferez^1^, and Referendo D. Soriano^1^
:::

::: {custom-style="Affiliation"}
^1^Department of Electronics and Computer Engineering, College of Science, Engineering and Architecture, Ateneo de Naga University, Naga City 4400, Philippines

\*Corresponding author: engr.francispena@gmail.com
:::

# Abstract

Miniature circuit breakers clear short circuits and large overcurrents but do not observe progressive faults at the plug-socket interface, such as sustained sub-trip overload, heating of degraded contacts, and load-limited series arcing. This study developed and evaluated a plug-through smart plug that provides complementary socket-level protection against these three faults in a 230 V residential circuit. An ESP32-S3 microcontroller evaluated each fault with evidence matched to its physics: a persistence score on RMS current for overload, a least-squares-compensated socket-temperature estimate from an external thermistor for contact heating, and a load-context-aware Random Forest, corroborated by physics-based rules and persistence logic, for series arcs on resistive, inductive-motor, and brushed-motor loads. Current was sampled at 27 kHz in 512-sample frames, and every protective decision and relay latch was made locally, without depending on the cloud. Calibrated sensing gave mean absolute errors of 0.178 A for current and 1.02 °C for temperature. All heavy-load overload trials raised warnings, and the sustained 17.30 A case tripped after 61.3 s. Under matched loads of about 9 A and 11 A, corroded sockets reached a common 38.2 °C thermistor reading in 48 and 7 min, versus 100 and 54 min for normal sockets. In the most severe case, the relay tripped at 5 min while the terminal reached 56.0 °C. Across 200 balanced arc and normal trials, including five untrained appliances of those types, the pipeline detected 96 of 100 arcs with one false trip (97.50% accuracy, 97.46% F1-score). The results establish laboratory feasibility as a complement to mandatory residential protection.

**Keywords:** contact heating, embedded machine learning, Random Forest, series arc fault, smart plug

# Introduction

Electrical faults remain a leading cause of residential fires, and many of the mechanisms involved develop gradually before any breaker-level event occurs [@Meng2024ElectricalFires; @DaRocha2023ElectricalFireRisk; @Taylor2024HomeFireInjuries]. In the Philippines, analyses of Bureau of Fire Protection records show the same pattern. In Batangas, electrical connections (25.54%) and electrical appliances (23.39%) were the two leading recorded causes of fire from 2009 to 2013 [@Cabanas2017Batangas], and in Pampanga, faulty electrical connections were the most frequent cause after rubbish fires from 2013 to 2020 [@deLeon2022Pampanga]. At the plug-socket interface, three such mechanisms matter for plug-connected appliances. Sustained overload stresses conductors and contacts over time without necessarily reaching the instantaneous trip region of a miniature circuit breaker. Poor or degraded contact raises local resistance, so a socket can overheat, char, and ignite while carrying an ordinary current [@Zhang2021PoorContact; @Li2024PoorContact; @Zhang2023GlowingContact; @Hadziefendic2018ReducedTorque]. A series arc at a loose connection is limited by the load impedance, so it disturbs the current waveform without producing a large RMS increase [@Lee2000AFCI; @Okamoto2022ArcTracking].

Residential service in the Philippines is typically single-phase 230 V, and household protection relies mainly on miniature circuit breakers. Arc-fault circuit interrupters are uncommon in ordinary homes, and breakers by design do not observe the thermal condition of a particular socket or the waveform signature of a low-current arc. Detecting these faults is also hard. A thermistor mounted outside a contact reads lower and later than the hidden contact spot [@Wilson2012ContactSpot], and healthy nonlinear loads such as brushed motors produce harmonic content and current irregularity that resemble arcing [@Zhao2022SeriesArc; @Gong2022SeriesArc; @Medico2020PLAID]. Machine-learning arc detectors reported in the literature are often evaluated offline on laboratory-grade acquisition hardware, or rely on deep networks that exceed the resources of low-cost microcontrollers [@Tian2023ArcAI; @Chen2024LightweightArc; @Qi2024SeriesArcELM].

Tiny machine learning (TinyML) makes it possible to train a compact model offline and execute it on a microcontroller in real time [@Ray2021TinyMLIoT; @Immonen2022TinyMLMicrocontrollers; @Saha2022MCUML]. This study used that capability to build a hybrid socket-level protector. Its premise is that the three faults require different evidence. Overload is a problem of current persistence, contact heating is a local thermal problem that current alone cannot resolve, and series arcing is a waveform-inference problem whose interpretation depends on the connected load.

The objective of this study was to design, build, and evaluate an ESP32-S3-based smart plug that detects and isolates sustained overload, degraded-contact heating, and series arc faults in a 230 V circuit. The specific aims were to (1) calibrate and validate the voltage, current, and temperature channels; (2) verify that the overload function separates short excursions from sustained overload; (3) determine whether a compensated thermistor estimate trips on degraded-contact heating that current alone does not reveal; and (4) measure the trial-level performance of an embedded load-aware Random Forest arc detector, including on appliances that were not part of the training data. The device was evaluated under controlled laboratory conditions as a complement to, not a replacement for, breakers, arc-fault and ground-fault interrupters, and code-compliant wiring.

# Methodology

## Prototype hardware

Figure 1 shows the system architecture. The prototype was a plug-through device placed between a 230 V, 60 Hz outlet and the protected load. Its controller was a Seeed XIAO ESP32-S3 module (Espressif Systems, China). Line voltage was sensed with a module built on the ZMPT101B voltage transformer (Qingxian Zeming Langxi Electronic, China). Load current was sensed with an ACS37035 Hall-effect sensor (Allegro MicroSystems, USA), whose output passed through a second-order multiple-feedback low-pass filter built on an MCP6024 op amp and was digitized by an MCP3204 12-bit ADC (both Microchip Technology, USA) over a 1.2 MHz SPI link. With $R_1 = 200$ kΩ, $R_2 = 33$ kΩ, $C_1 = 470$ pF, and $C_2 = 82$ pF, the filter cut-off was

$$f_0 = \frac{1}{2\pi\sqrt{R_1R_2C_1C_2}} \approx 9.98\ \text{kHz}, \tag{1}$$

which is below the 13.5 kHz Nyquist frequency of the nominal 27 kHz sampling rate (about 26.4 kHz measured on the prototype). A 10 kΩ NTC thermistor (TTC05103JSY, Thinking Electronic Industrial, Taiwan) was bonded with thermal paste near the plug-side wire-contact region and insulated with Kapton and electrical tape to reduce the influence of ambient air.

![Figure 1. System architecture of the TinyML smart plug. Protection decisions are made on the ESP32-S3; Firebase and the web app handle logging, labeling, monitoring, fault notifications, and remote switching.](figures/system_architecture.png){width=100%}

The protected outlet was switched by a 40 A solid-state relay. The relay command passed through a 74HC74 D flip-flop latch combined with an AND gate, so that the outlet could be energized only when neither the firmware fault latch nor the current-sensor short-circuit latch was set. Latching was necessary because opening the relay removes the fault from the sensors; without it, the device would cycle between closing and re-tripping. A fault remained latched until the user cleared it. An OLED display and a buzzer gave local alerts. The firmware also published telemetry and fault events to a Firebase database read by a progressive web app, which notified the user's phone when a fault was detected and let the user switch the outlet on or off and clear a latched fault remotely. Every protective decision was made on the microcontroller, so protection continued during network loss. Figure 2 shows the enclosed prototype.

![Figure 2. Completed prototype: (a) plug side and (b) protected-outlet side.](figures/prototype_enclosure.jpg){width=80%}

## Sensor calibration and validation

The voltage and current channels were corrected with cubic polynomials fitted by ordinary least squares [@Montgomery2012Regression] against reference readings across the operating range:

$$x_\text{cal} = a_3x_m^3 + a_2x_m^2 + a_1x_m + a_0, \tag{2}$$

where $x_m$ is the uncorrected RMS value of a channel and $x_\text{cal}$ is its calibrated value. For voltage in volts, the fitted coefficients were $a_3$ = 1.22081 × 10^−6^, $a_2$ = −5.03178 × 10^−4^, $a_1$ = 1.05726, and $a_0$ = −0.495263. For current in amperes, they were $a_3$ = 5.56854 × 10^−4^, $a_2$ = −2.98472 × 10^−3^, $a_1$ = 1.25081, and $a_0$ = −0.0275572. The thermistor resistance was converted to temperature with the Beta equation ($\beta = 4050$, $R_0 = 10$ kΩ at 298.15 K) and filtered with a 3 s time constant. After calibration, each channel was revalidated at ten points against a Fluke 115 true-RMS multimeter (Fluke Corporation, USA) for voltage, an Ingco 600 A AC clamp meter (Ingco, China) for current, and a handheld Fluke infrared thermometer (Fluke Corporation, USA) set to emissivity 0.95 at the thermistor location. Errors were summarized by mean absolute error (MAE) and root-mean-square error (RMSE).

## Overload protection

The firmware issued a warning when $I_\text{rms}$ exceeded 10.0 A but kept the relay closed. Every 10 s, it updated an overload score from the 1 s average current $I_\text{avg}$:

$$S_\text{OL}[k] = \begin{cases} \min(6,\ S_\text{OL}[k-1]+1), & I_\text{avg} \ge 14.5\ \text{A} \\ \max(0,\ S_\text{OL}[k-1]-1), & I_\text{avg} \le 14.1\ \text{A} \\ S_\text{OL}[k-1], & \text{otherwise} \end{cases} \tag{3}$$

The relay tripped when $S_\text{OL} = 6$, that is, after about 60 s of sustained overload. The score ignores inrush and short peaks, mimicking the time-dependent behavior of inverse-time protection. Five trials combined 1.3 kW and 1.5 kW kettles, a water heater, and 500 W halogen lamps to produce mean currents from 12.3 A to 17.3 A. Mean and peak current, warning state, and trip latency were recorded.

## Socket-heating protection

Because the thermistor sits outside the hidden contact spot, it under-reads and lags the contact temperature [@Wilson2012ContactSpot]. The firmware therefore tripped on an estimated socket temperature rather than on the raw thermistor reading. A load was considered active when mains was present and $I_\text{rms} \ge 0.35$ A. A normalized current-squared term reflected the $I^2R$ dependence of contact heating:

$$s_I = \left[\text{clamp}\left(\frac{I_\text{rms}}{12.0},\ 0,\ 1.25\right)\right]^2. \tag{4}$$

Two estimates were then formed. The first was the temperature expected from a healthy socket carrying the measured current history: an ambient baseline $T_a$ (tracked with a 240 s time constant only while $I_\text{rms} < 0.18$ A) plus a normal rise $\Delta T_\text{normal}$ whose target, $0.20 + 12.0\,s_I$ °C, was approached with heating and cooling time constants of 900 s and 1800 s. The second was a compensated thermistor reading, $T_\text{comp} = T_\text{NTC} + 0.30 + 1.20\,s_I$, where $T_\text{NTC}$ is the filtered thermistor temperature. The protection variable took the larger of the two, limited to the range −20 to 125 °C:

$$T_\text{socket,est} = \max\left(T_\text{comp},\ T_a + \Delta T_\text{normal}\right). \tag{5}$$

The compensation gains were fitted by least squares from the characterization trials, regressing the infrared terminal rise above ambient, $\Delta T_\text{ref}$, on the thermistor rise and on the current-shaped rise. For a model without offset, the gain is

$$k = \frac{\sum_i x_i y_i}{\sum_i x_i^2}, \tag{6}$$

where $x_i$ is the predictor rise and $y_i$ is the reference rise. Where the thermistor lagged the reference, the two series were aligned in time before fitting, so that lag was not mistaken for a permanent offset. The warning threshold was 39.0 °C (cleared at 38.6 °C), and the relay tripped when $T_\text{socket,est} \ge 40.0$ °C. The low 40 °C threshold was chosen deliberately. Because the thermistor responds slowly and reads below the contact spot, a conservative threshold on the compensated estimate allows the relay to act while the terminal is still well below dangerous temperatures. It is a prototype setting, not a universal socket safety limit.

Matched trials were run on a normal socket and on a socket with deliberately corroded contacts, using a water heater alone and with one to four 500 W halogen lamps (about 5 A to 13 A). Each trial recorded the thermistor reading, the estimated socket temperature, an infrared terminal reading, and relay state over time (Figure 3a). The corroded socket provided an accelerated laboratory comparison and is not a replica of field-aged contacts.

![](figures/socket_heating_setup.jpg){width=34%} ![](figures/series_arc_setup.jpg){width=60.5%}

::: {custom-style="Image Caption"}
Figure 3. Bench setups for (a) socket-heating validation and (b) series-arc validation.
:::

## Series arc detection

The firmware extracted waveform features from 512-sample current frames (18.96 ms) at 27 kHz with a 256-sample hop, applying a Hann window before the FFT to reduce spectral leakage [@Harris1978Windows]. A feature frame was emitted every third hop, about 35 frames per second. The acquisition and feature code stayed the same from data collection through training and live testing. Detection ran in two stages.

First, a load-context model classified the connected appliance family during the first 5 s of a run. It was trained on the start-up segments of 50 runs on 10 appliances in six families: resistive (water heater, halogen lamp, kettle, air fryer), inductive motor (40 W and 55 W fans), brushed motor (handheld vacuum), rectifier (a 65 W laptop charger), phase-angle controlled (a 100 W lamp dimmer), and other or mixed (a refrigerator). The 55 W fan, charger, dimmer, and refrigerator were household appliances that could not be risked in fault testing, so their five start-up profiles each were generated rather than recorded, and they received no arc trials; the other 30 runs were recorded on the prototype. It averaged six features (change in RMS current, half-cycle asymmetry, current THD, high-frequency energy relative to baseline, midband residual ratio, and mid/high-frequency spectral flux), standardized them, and computed the squared Euclidean distance $d_c^2$ to the centroid of each family $c$. The confidence was

$$p_c = \frac{\exp(-d_c^2)}{\sum_{j=1}^{C}\exp(-d_j^2)}. \tag{7}$$

A family was accepted only when $\max_c\, p_c \ge 0.45$; otherwise the context remained unknown. Context matters because harmonic content and spectral variation that are normal for a brushed motor are abnormal for a resistive heater.

Second, a Random Forest classified each frame as arc or normal [@Breiman2001RandomForests]. Its 13 inputs were six waveform features and seven context fields (six one-hot family indicators and the context confidence). The waveform features captured three kinds of arc evidence: conduction gaps (longest low-current run, zero-dwell ratio, and low-current ratio), departure from the recent healthy baseline (absolute RMS-current z-score), and nonstationary disturbance (midband residual ratio and mid/high-frequency spectral flux). These indicators are well established for series arcs [@Zhao2022SeriesArc; @Gong2022SeriesArc; @Chen2024LightweightArc]. For example, the low-current ratio is

$$L_\text{ratio} = \frac{100}{N}\sum_{n=0}^{N-1}\mathbf{1}\left(|i_c[n]| \le I_\text{low}\right), \tag{8}$$

where $i_c[n]$ is the cleaned current sample, $N = 512$, $\mathbf{1}(\cdot)$ equals 1 when its condition holds and 0 otherwise, and the low-current threshold is $I_\text{low} = \max\left(0.035,\ 0.06\max(I_\text{rms},\ 0.10)\right)$ A. The arc probability threshold $\tau$ was 0.48 for accepted resistive, inductive-motor, and brushed-motor contexts and 0.78 for an unknown context, which additionally required at least three of the six waveform features to exceed their arc-indicative levels. The arc model was trained only on resistive, inductive-motor, and brushed-motor loads. No arcs were recorded on the other three families, and during development a switched-mode charger was flagged as arcing merely on being plugged in. The firmware therefore set the thresholds of the rectifier, phase-controlled, and mixed families above 1, which disables arc trips while one of those families is recognized.

The measured current on the prototype was noisy, and during development the forest output alone produced isolated false positives. The firmware therefore combined the forest with fixed physics rules, deliberately accepting a small loss of sensitivity for a larger reduction in nuisance trips. A frame was flagged as arc-like ($\hat{y} = 1$) only when (1) it showed a restrike-like pattern, a low-current gap accompanied by a current disturbance, and its weighted count of arc indicators reached at least six points; (2) the forest probability $p$ reached $\tau$ with at least two corroborating physics indicators, or reached $\tau + 0.18$ on its own, or, failing both, reached $\tau - 0.06$ with at least four physics indicators; and (3) it fell outside blanking windows of 1.6 s after an appliance switched on and 0.9 s after a current step of at least 0.6 A or 22%. The physics indicators were threshold tests on the conduction-gap features, the RMS-current deviation, zero-crossing variation, and half-cycle asymmetry, with thresholds set by hand from the training recordings.

Flagged frames then passed through two persistence stages. A short-term score rose by 7 for each flagged frame and fell by 1 otherwise, and while it remained at or above 10 the arc indication was held on. The held indication $\hat{y}_h$ fed a leaky counter:

$$C_\text{arc}[k] = \begin{cases} \min(16,\ C_\text{arc}[k-1]+2), & \hat{y}_h[k] = 1 \\ \max(0,\ C_\text{arc}[k-1]-6), & \hat{y}_h[k] = 0 \end{cases} \tag{9}$$

The relay tripped when $C_\text{arc} \ge 8$. As a result, a single flagged frame decays away without action, whereas two flagged frames in close succession trip the relay within about 0.1 s. This two-frame requirement was chosen because, on the noisy line, it removed more false trips than it added missed arcs. If the current had already fallen to zero when the counter reached the trip level, the trip was confirmed only if current returned within 200 ms, so that unplugging a load was not mistaken for an arc.

The arc model was trained on firmware logs from five appliances in the three supported families: a water heater, a halogen lamp, and an electric kettle (resistive), a 40 W stand fan (inductive motor), and a handheld vacuum (brushed motor). Each appliance contributed five arc captures and five arc-free steady references. Arcs were induced with a purpose-built generator placed in series with the load. Both electrodes were 18 AWG solid copper wire, chosen to match household copper wiring. A four-phase stepper motor, driven by an ESP32 SuperMini board and commanded with preset MQTT commands from a phone or laptop, moved one electrode about 200 mm onto the fixed electrode and back, so that arcs formed at both contact closure and separation, following the series-interruption principle of motorized laboratory arc platforms. The motion was open loop, and the electrode speed and contact force were not measured. Because the copper contacts charred and occasionally welded, they were cleaned or replaced between sessions, and they were later placed inside an enclosure for safety. All live tests were run under the supervision of university facilities personnel, with an accessible breaker, an arc containment cover, and personal protective equipment. Arcs were labeled by hand. During each capture the operator counted the arcs seen at the contact; afterwards, the center of each matching spike or dip in the logged per-frame current and feature traces was marked with the labeling tool of the web app. Because manual marks only approximate the arc onset, the marked frame plus one frame before and three after it were treated as soft positives with reduced weight. The training set held 31,546 frames, of which 717 (2.3%) were marked as arc. Each frame was also duplicated with its context fields cleared, so that the forest learned to operate when the context was unknown. The captures were divided into training, validation, and test sets with fixed random seeds, keeping all frames of a capture in one set. Hyperparameters, including the number of trees, were selected by grouped cross-validation on the training captures in scikit-learn [@Pedregosa2011Sklearn]. The deployed forest contained 280 trees and was exported to the firmware as a C header.

The deployed pipeline was then evaluated live on the prototype (Figure 3b) with 10 arc trials and 10 normal trials per appliance on 10 appliances, for 200 trials in total. Five appliances were among those recorded for training: a water heater, a halogen lamp, an electric kettle, a 40 W stand fan, and a handheld vacuum. The other five were never recorded for training but belong to the same families: a vacuum cleaner, an angle grinder, a bench cutter, and an impact drill (brushed motors) and a heat gun (resistive). A relay trip during an arc trial was a true positive, and a trip during a normal trial was a false positive. Accuracy, precision, recall, and F1-score were computed from the trial outcomes.

# Results and Discussion

## Sensor accuracy

Table 1 summarizes the revalidation. The current error of 0.178 A is small compared with the 4.5 A gap between the warning and trip thresholds, so it cannot by itself move a trial across a protection boundary. The voltage error of 3.91 V is adequate for supervising the supply. The 1.02 °C temperature error validates the thermistor only at its own location; how well it represents the contact spot is examined in the heating trials.

Table 1. *Sensor revalidation against reference instruments (n = 10 points per channel).*

| Channel | Range tested | MAE | RMSE |
|:--|:--|:--|:--|
| Voltage (V) | 181–249 | 3.910 | 3.94 |
| Current (A) | 0.68–15.86 | 0.178 | 0.202 |
| Temperature (°C) | 27.4–69.7 | 1.02 | 1.07 |

## Overload protection

All five heavy-load trials raised the warning, and only Trial 4 tripped the relay (Table 2). Its mean current of 17.30 A remained above the 14.5 A criterion, and the 61.3 s latency matches the designed six 10 s steps. Trials 1, 3, and 5 had peaks near or above 14.5 A, but their 1 s averages did not stay above the criterion long enough to fill the score. This is the intended behavior. Transients and moderate overloads are reported to the user, and disconnection is reserved for persistent stress. Coordination with upstream breakers and formal time-current testing were outside the scope of this study.

Table 2. *Overload trials.*

| Trial | Load combination | Mean (A) | Peak (A) | Relay trip |
|:--|:--|:--|:--|:--|
| 1 | 1.3 kW kettle + water heater | 12.87 | 14.85 | No |
| 2 | 1.3 kW kettle + 1.5 kW kettle | 12.33 | 13.63 | No |
| 3 | 1.5 kW kettle + water heater | 13.36 | 14.86 | No |
| 4 | 1.3 kW kettle + water heater + 2 lamps | 17.30 | 19.73 | 61.3 s |
| 5 | 1.3 kW kettle + water heater + 1 lamp | 14.42 | 16.23 | No |

## Socket-heating protection

Table 3 and Figure 4 show that socket condition changed the thermal outcome at the same current. To compare heating rates, the time for each socket's thermistor to reach a common 38.2 °C reading was recorded. At about 9 A, the corroded socket reached it in 48 min, compared with 100 min for the normal socket. At about 11 A, the times were 7 min and 54 min. The relay trip times followed the same order: 52 min versus 120 min at about 9 A, 7 min versus 58 min at about 11 A, and 5 min versus 46 min at about 13 A. At about 7 A, only the corroded socket tripped (105 min). In the most severe case (about 13 A, corroded), the relay opened after 5 min, by which time the infrared terminal reading was already 56.0 °C.

Table 3. *Socket-heating protection trials. WH = water heater; a dash means the level was not reached. Readings were logged every 1 to 15 min, with longer intervals once the temperature had leveled off, so the trip time is the last logged reading before the relay opened; the trip occurred within the following interval, which is why some estimates at the last reading are just below 40.0 °C.*

| Load | Socket | Mean (A) | Time to 38.2 °C (min) | Trip time (min) | Estimate at last reading (°C) | IR terminal (°C) |
|:--|:--|:--|:--|:--|:--|:--|
| WH | Normal | 5.17 | – | No trip | 32.7 | 33.8 |
| WH | Corroded | 4.85 | – | No trip | 36.7 | 38.5 |
| WH + 1 lamp | Normal | 7.11 | – | No trip | 38.1 | 40.3 |
| WH + 1 lamp | Corroded | 7.10 | 100 | 105 | 39.8 | 42.4 |
| WH + 2 lamps | Normal | 9.06 | 100 | 120 | 40.0 | 43.2 |
| WH + 2 lamps | Corroded | 9.04 | 48 | 52 | 40.0 | 44.1 |
| WH + 3 lamps | Normal | 11.07 | 54 | 58 | 39.9 | 43.9 |
| WH + 3 lamps | Corroded | 11.14 | 7 | 7 | 39.7 | 55.0 |
| WH + 4 lamps | Normal | 13.02 | 44 | 46 | 39.9 | 45.0 |
| WH + 4 lamps | Corroded | 13.08 | 5 | 5 | 40.0 | 56.0 |

Two conclusions follow. First, at matched current the corroded socket heated roughly two to eight times faster and reached a higher terminal temperature. This confirms that contact condition, and not current alone, determines the local thermal risk, consistent with poor-contact studies [@Zhang2021PoorContact; @Li2024PoorContact; @Hadziefendic2019PoorContacts]. A current-only protector would treat both sockets identically. Second, in every severe degraded case the infrared terminal reading exceeded both the thermistor reading and the estimate, by up to about 16 °C. This is the under-reading that motivated the compensated estimate and the conservative 40 °C threshold [@Wilson2012ContactSpot]. The thermal function is therefore a protection function, not a corrosion classifier. At 9 A and above, normal sockets eventually tripped as well, but the degraded socket reached the threshold sooner and hotter. The study does not claim that the estimate equals the true contact temperature. Its value is that it trips while the terminal is still in the 40–56 °C range, well before the ignition-level temperatures reported for glowing contacts [@Zhang2023GlowingContact].

![](figures/socket_heating.png){width=85%}

::: {custom-style="Image Caption"}
Figure 4. Temperature trends for normal and corroded sockets at (a) about 11 A and (b) about 13 A, showing the thermistor reading, the estimated socket temperature, and the infrared terminal reference.
:::

## Series arc detection

Table 4 gives the trial-level results of the deployed pipeline. It detected 96 of 100 arc trials and tripped once in 100 normal trials, for 97.50% accuracy, 98.97% precision, 96.00% recall, and an F1-score of 97.46%. On the five training appliances, the pipeline missed one arc and produced no false trips. On the five unseen appliances, it missed three arcs and produced one false trip. The drop in recall from 98% to 94% indicates how the detector may generalize to new appliances within the three trained families. It says nothing about rectifier, phase-controlled, or mixed loads, on which arc trips are disabled. With 100 trials of each kind, the Wilson 95% confidence intervals are 90.2–98.4% for recall, 0.2–5.4% for the false-trip rate, and 94.3–98.9% for accuracy; for recall alone they are 89.5–99.6% on the training appliances and 83.8–97.9% on the unseen ones. These intervals treat trials as independent. Trials on the same appliance and generator are not fully independent, so the true uncertainty is somewhat wider.

Table 4. *Trial-level series arc results (10 arc and 10 normal trials per appliance).*

| Group | TP | FN | FP | TN | Accuracy (%) | Precision (%) | Recall (%) | F1 (%) |
|:--|:--|:--|:--|:--|:--|:--|:--|:--|
| Seen in training | 49 | 1 | 0 | 50 | 99.00 | 100.00 | 98.00 | 98.99 |
| Unseen in training | 47 | 3 | 1 | 49 | 96.00 | 97.92 | 94.00 | 95.92 |
| All | 96 | 4 | 1 | 99 | 97.50 | 98.97 | 96.00 | 97.46 |

Every error came from a brushed or universal motor. The handheld vacuum, vacuum cleaner, angle grinder, and bench cutter each missed one arc, and the impact drill produced the only false trip. All resistive loads and the inductive fan were classified perfectly. This pattern agrees with the physics of the features. Commutation in brushed motors produces harmonic content, spectral flux, and current irregularity in healthy operation, which overlap with the disturbance features, while a resistive load has a clean waveform in which conduction gaps stand out. Load context reduces this overlap but cannot remove it with the present data, in line with load-monitoring studies showing wide variation of current signatures within a family [@Medico2020PLAID; @Shareef2023NILM].

No training record survived for the deployed forest, so its exported header was re-implemented exactly and scored offline on the test captures produced by the training code's fixed split. These were five arc captures and five steady references from four appliances; no brushed motor fell in the test set. On the 5,406 test frames, 110 of them marked as arc, the forest alone, before the rule gates and persistence logic, reached 95.5% recall and 92.9% precision (F1-score 94.2%) at a false-positive rate of 0.15%, with an average precision of 0.976. All nine marked arc episodes in the test captures had a flagged frame within five frames of the mark, and 6 of the 3,556 frames in the arc-free test references were flagged. Because isolated flags decay away and two closely spaced flags trip the relay, this frame-level behavior is consistent with the trial results. The held-out status of these captures is inferred from the training code rather than from a saved record, so the offline figures support the live trials but do not replace them; only the trial-level result describes the protective behavior of the device.

## Limitations

All results come from bench tests under controlled conditions. The arc model was trained on five appliances in three load families with a single arc generator, and the live trials stayed within those families. Rectifier, phase-controlled, and mixed electronic loads, which are common in homes, had no arc data; arc trips are disabled when the context model recognizes them, so the prototype offers no arc protection for those loads. Those three context families were defined only by generated start-up profiles, so how reliably they recognize real appliances has not been verified. The offline frame-level test set was small and contained no brushed motor, the family that produced every trial error. The heating trials used one artificially corroded socket and one thermistor location. The thermal constants were fitted on the same characterization campaign used to set the threshold, so independent validation on other sockets is still needed. The 40 °C threshold and the rule constants of the arc decision chain are prototype settings chosen by hand. Arc labels were placed by a single annotator from per-frame traces, so label timing carries some uncertainty. Remote switching and fault clearing through the cloud were not evaluated for access control or security. Certification-oriented testing, including creepage and clearance, relay endurance, electromagnetic compatibility, and abnormal-operation tests, was outside the scope of this study.

# Conclusion and Recommendations

A plug-through smart plug that assigns separate, physically motivated evidence to each fault provided local protection against three progressive fire-inducing faults in a 230 V circuit. Overload protection warned on heavy loads and tripped only on sustained overcurrent, and the 17.30 A case tripped at 61.3 s. Compensated thermal protection tripped on degraded-contact heating that current alone could not reveal, with corroded sockets heating several times faster than normal ones at matched current. A 13-input Random Forest running on the ESP32-S3, conditioned on load context and corroborated by physics rules and persistence logic, reached 97.50% trial-level accuracy and kept 94% recall on untrained appliances of the three trained load families. Its residual errors were confined to brushed motors. These results establish laboratory feasibility for low-cost socket-level protection that complements mandatory residential protection.

Future work should (1) expand the arc dataset to rectifier, phase-controlled, and mixed electronic loads and to more arc severities and nuisance events; (2) validate the thermal estimator on multiple sockets with sensors closer to the contact; (3) conduct semi-field trials in occupied homes; and (4) redesign the enclosure and switching path for standards-based testing.

# Acknowledgment

The authors thank Engr. Anacleto S. Casimiro, Dr. Joel R. Noche, and Engr. Jean Paul I. Paje for their review and recommendations, and the laboratory personnel of Ateneo de Naga University who supported prototype construction and testing.

# References

::: {#refs}
:::
