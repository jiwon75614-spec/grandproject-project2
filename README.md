# SPOT — Evidence for the ACDT 2026 Project 2 Final Report (Track A, Group 3)

SPOT forecasts whether an African crested porcupine at Seoul Children's Grand Park will be visible when a visitor arrives, and shows the result on a website and a physical 3D map (route LEDs, enclosure RGB LEDs, voice).

This repository holds the data, evaluation outputs and measurement records that the final report cites. Each folder below lists the report section it supports.

- Website: https://wander-to-wonder-seoul.gladswift1024.chatgpt.site/
- One-minute demo video: https://drive.google.com/file/d/12NI_vFx9-PwIOGvKpD9mLkqORDGh156D/view?usp=sharing
- Physical map code (Arduino sketches, laptop bridge, measurement wrapper and logs): `prototype/SPOT_Prototype_1203/`
- Website, server, video analysis and model-training code: `website/`

## Quick start (install and run)

Tested on Windows 11 (map and bridge) and Linux (evaluation scripts). Python 3.11 or later, Node.js 22.13 or later, Arduino IDE 2.

**1. Physical map (two Arduino Uno boards + laptop bridge)**
1. Wire the boards as in `docs/wiring_diagram.jpg` (pin table in `prototype/SPOT_Prototype_1203/README_먼저읽기.md`, section 2).
2. Upload `arduino/spot_board_a_1203/` to Board A and `arduino/spot_board_b_1203/` to Board B (Arduino IDE, board "Arduino Uno"; no extra libraries).
3. Install and run the bridge (it reads the live site, drives both boards and speaks the percentage):
```
cd prototype/SPOT_Prototype_1203
python -m pip install -r hardware/requirements.txt
python hardware/spot_bridge_1203.py --engine edge --boost 2.5
```
   `python hardware/spot_bridge_1203.py --check` tests the connection to the forecast without boards; `--keys` simulates the buttons from the keyboard.
4. To log every loop cycle instead, run `python measure/spot_looplog.py --engine edge --boost 2.5`; it writes `measure/logs/loop_log_<date>_<time>.csv`.

The `.bat` files expect a Python environment in a sibling folder (`..\SPOT\.py313`) on the team laptop; the commands above work with any Python.

**2. Website and forecast server**
```
cd website
npm ci
npm run dev      # local site and Worker API
npm test         # web and server tests
```
See `website/README.md` for the video-analysis pipeline (`camera/`) and deployment notes.

**3. Evaluation scripts**
```
python -m pip install -r requirements.txt
python evaluation/field_pooled_model/field_eval_pooled.py          # Table 4 final row, Table 5 field CIs
python evaluation/field_detection/field_detect_impact_table_d2.py   # Tables D2 and D5
cd evaluation/field_first_model && python field_eval_deployed.py    # Table 4 first-model row
```
Training and the 30-day rolling-origin evaluation are described under "Notes on each item" below.

## Documentation

- `docs/DATASHEET.md`: sources, licences, consent, conditions, counts per class and known gaps.
- `docs/LABELLING_PROTOCOL.md`: labelling rulebook, double-labelling procedure and column definitions.
- `docs/wiring_diagram.jpg`: wiring of Board A and Board B. `docs/map_photo.jpg`: the finished map.

## Where each part of the loop is in the code

| Part | File |
|---|---|
| Logger | `prototype/SPOT_Prototype_1203/measure/spot_looplog.py` |
| Non-ML baselines (persistence, constant 29.6%) | Live shadow log: `spot_looplog.py` (`shadow_pct`, `CONSTANT_PCT`); evaluation: `evaluation/field_pooled_model/field_eval_pooled.py`, `evaluation/synthetic_30day/rolling_origin_30day.py` |
| Model training | `website/scripts/train-porcupine-pooled.py` (final model); `evaluation/synthetic_30day/rolling_origin_30day.py` |
| Exported model | `website/shared/porcupine-hgb-model.json`, run by `website/worker/porcupine-native.mjs` |
| Decision logic | Bridge: `prototype/SPOT_Prototype_1203/hardware/spot_bridge_1203.py`; LED rules and fail-safe: `arduino/spot_board_a_1203/spot_board_a_1203.ino`; server guards (0 °C rule, 30-minute range): `website/worker/porcupine-service.mjs` |
| Arduino and bridge | `prototype/SPOT_Prototype_1203/arduino/`, `prototype/SPOT_Prototype_1203/hardware/` |

## Contents

| Folder | What it holds | Report section |
|---|---|---|
| `data/field_labels/` | Labels for 102 scenes from our own 28 Nov 2026 recording; second labeller's 20 scenes; agreement table | 4.1, 4.2 |
| `data/demo_video_labels/` | Human-checked boxes for 57 of 59 frames of the edited demo video (detector threshold choice only) | 3.3 (Table 1), 4.1 |
| `data/synthetic/` | Simulated training data, v2 (90 days, one row per minute) | 4.1, 5.1 |
| `evaluation/synthetic_30day/` | 30-day rolling-origin script and daily results; 60/30-day fixed-split results | 4.3, 5.4, 6.1, Appendix F |
| `evaluation/model_eval_1128/` | 28 November model: Brier by horizon, simulator-assumption stress test, calibration bins and reliability diagram | Appendix D (Tables D3, D4) |
| `evaluation/field_detection/` | Detector output against human labels for the 102 field scenes, with and without the rock area; effect of detector errors on the forecasts | 6.2, 7.4, Appendix D (Tables D2, D5) |
| `evaluation/field_pooled_model/` | Field evaluation of the final pooled model on the 70 field pairs, with block-bootstrap CIs (−0.145 [−0.287, −0.015] against persistence) | 1, 5.3 (Table 4), 5.4 (Table 5) |
| `evaluation/field_first_model/` | Re-runnable field evaluation of the first (five-state) model on the 70 field pairs, with block-bootstrap CIs | 5.3 (Table 4, "First model" row) |
| `website/` | Website (React), Cloudflare Worker server with the exported HGB model, video analysis (`camera/`), training script for the final pooled model (`scripts/train-porcupine-pooled.py`) and tests | 3, 5, Appendix C |
| `prototype/SPOT_Prototype_1203/` | Board A and B sketches, `hardware/spot_bridge_1203.py`, `measure/` wrapper and raw loop logs of 15 Dec 2026 | 3, 6, 7.2, Appendices B and C |
| `measurement/` | Measurement procedure (Korean) and the 15 Dec 2026 trial sheet | 6, 7.2 |
| `cad/SPOT_v6.5_90_bambu_v3/` | 3D map print files: ten Bambu Lab P1S plates (3MF), parts list and plate preview | 3.2 (Figure 3) |
| `docs/` | Data sheet, labelling protocol, wiring diagram and map photo | 3.2, 4.2, 4.4 |
| `appendix_B/` | `local_runtime_trace_from_report.csv`: local runtime trace, 3 Dec 2026 (recorded video → server) | Appendix B |

## Notes on each item

**Field labels (`data/field_labels/`)**
- `field_labels_1128_1.csv`: Jung Jiwon's blind labels for all 102 scenes (3 marked uncertain and excluded, leaving 99).
- `field_labels_1128_2.csv`: Chang Hyukjun's independent labels for 20 of the 102 scenes (8 visible, 12 hidden). Only the binary visible/hidden label was recorded, not counts or zones.
- `double_labelling_comparison.csv`: both labels side by side. Agreement 20 of 20 (100%); Cohen's kappa = 1.00.

**Synthetic 30-day test (`evaluation/synthetic_30day/`)**
- `rolling_origin_30day.py` (notes in `README_rolling_origin.md`): for each of report days 61–90 it retrains the final pooled model (two hiding zones pooled, no crowd input) on all earlier days and scores that day. Run: `python rolling_origin_30day.py --data ../../data/synthetic/SPOT_porcupine_synthetic_dataset_v2.csv --first 60 --last 89 --out results`.
- `rolling_origin_daily_10min.csv`: the daily 10-minute results used in the report (mean Brier HGB 0.148, persistence 0.215, constant 0.202; HGB lower than both baselines on 28 of 30 days).
- Use scikit-learn 1.7.2 to reproduce the model scores to four decimals. A check with 1.9.1 on days 89–90 reproduced the persistence and constant scores exactly; the model scores differed slightly (0.1734 and 0.0688 against 0.1746 and 0.0728).
- `synthetic_30_day_results.json`: a separate fixed split (train days 1–60, test days 61–90, scikit-learn 1.8.0). Brier: HGB 0.159, persistence 0.215, constant 0.202; accuracy and F1 are higher for persistence (78.5%, 0.61) than for HGB (77.1%, 0.49). The report uses the rolling-origin results.
- All of these use simulated data, not zoo observations.

**28 November model checks (`evaluation/model_eval_1128/`)**
- `evaluation_persistence_brier.csv` (Table D3) and `assumption_shift_test.csv` (Table D4); `calibration_bins.csv` and `calibration_reliability_en.png` give the reliability diagram (forecasts of 70–80% averaged 74% and were followed by a visible porcupine 57% of the time). `README.txt` describes each file.
- The scripts that wrote Tables D3 and D4 (`evaluate_v2.py`, `assumption_shift_test.py`) are in `evaluation/field_first_model/`, next to the modules they import.

**Final pooled model on the field pairs (`evaluation/field_pooled_model/`)**
- Run `python evaluation/field_pooled_model/field_eval_pooled.py` from the repository root. It scores the 70 field pairs with the deployed model (`website/shared/porcupine-hgb-model.json`) and writes the results, per-pair forecasts and moving-block bootstrap CIs (10,000 resamples; block lengths 1, 5, 10 and 20 minutes).
- Result: accuracy 67.1%, Brier 0.212, F1 0.080 (TP 1, FP 4, FN 19, TN 46). Final − persistence −0.145 [−0.287, −0.015]; final − constant +0.008 [−0.015, +0.035]; final − first model −0.004 [−0.025, +0.013]. A clean re-run reproduced the saved results and CIs exactly.

**Detector errors and the forecast (`evaluation/field_detection/`)**
- Run `python evaluation/field_detection/field_detect_impact_table_d2.py` from the repository root. With the first (five-state) model on the 70 field pairs, it compares forecasts made from human-labelled animal states with forecasts made from the detector's states, with and without the rock area (Table D2: Brier 0.217 / 0.196 / 0.207), and writes the per-scene detector table (Table D5: agreement 57.6% → 90.9%). A clean re-run reproduced all four output files exactly.

**Field evaluation of the first model (`evaluation/field_first_model/`)**
- Run `python field_eval_deployed.py` inside the folder. It rebuilds the 70 field pairs from the labels, scores the exported five-state model (`porcupine_predictor_v2_nocrowd.js`), and writes the results and the moving-block bootstrap CIs (10,000 resamples; block lengths 1, 5, 10 and 20 minutes).
- Result: accuracy 60.0%, Brier 0.217; persistence 0.357; constant 29.6% 0.204. The script reproduces the saved CSVs exactly.
- `field_eval_deployed_X.csv` holds the 32 model inputs and the target for each of the 70 field pairs.
- `evaluate_v2.py` and `assumption_shift_test.py` write Tables D3 and D4 (as `eval_v2_metrics.csv` and `assumption_shift_results.csv`; copies are in `evaluation/model_eval_1128/`).

**Final pooled model (`website/scripts/train-porcupine-pooled.py`)**
- Reproduce from the repository root:

```
python website/scripts/train-porcupine-pooled.py data/synthetic/SPOT_porcupine_synthetic_dataset_v2.csv out \
  --field-pairs evaluation/field_first_model/field_eval_deployed_pairs.csv \
  --field-features evaluation/field_first_model/field_eval_deployed_X.csv
```

- It trains on synthetic days 1–72, scores the locked days 73–90 and the 70 field pairs, then refits on all 90 days and writes the exported model, metrics and parity cases to `out/`.
- The report's numbers (field Brier 0.212, synthetic 10-minute Brier 0.151) were produced with scikit-learn 1.8.0 (the rolling-origin script needs 1.7.2; `requirements.txt` pins that version). Use that version to match them. A check with scikit-learn 1.9.1 gave the same field accuracy (67.1%), F1 (0.080) and confusion matrix (TP 1, FP 4, FN 19), the same baselines (0.357 and 0.204), and slightly different Brier scores (field 0.209, synthetic 0.148).
- The website runs the exported trees in `website/shared/porcupine-hgb-model.json` through the Worker (`website/worker/porcupine-native.mjs`).

**Physical map and measurement (`prototype/SPOT_Prototype_1203/`, `measurement/`)**
- `arduino/spot_board_a_1203/` reports firmware `spot-board-a-1207` (the colour scale re-fitted after the 7 Dec demo); `arduino/spot_board_b_1203/` reports `spot-board-b-1203`.
- `measure/spot_looplog.py` runs the unchanged bridge (`hardware/spot_bridge_1203.py`) and appends one CSV row per event to `measure/logs/loop_log_<date>_<time>.csv`: a `poll` row about every 2 s, every board signal, a `decision` row per button (model percentage, LED colour, both shadow baselines, latency from button received to command sent to Board A) and `start`/`stop` rows. `README_측정절차.md` says the constant baseline is 27; the code and the report use 29.6.
- Raw logs, 15 Dec 2026:

| Log | Time | What it covers |
|---|---|---|
| `loop_log_20261215_110606.csv` | 11:06–11:30 | 25 normal presses, 3 rest-day presses, Wi-Fi off and 3 presses (spoken "cannot load the probability") |
| `loop_log_20261215_114745.csv` | 11:47–11:48 | Fail-safe stop with Ctrl+C (stop logged at 11:48:22.530) |
| `loop_log_20261215_120227.csv`, `_120358.csv` | 12:02–12:21 | One normal press each; window closed without a logged stop |
| `loop_log_20261215_122327.csv` | 12:23–13:30 | Unattended run, 66.3 min: 1,976 polls, site reached on all 1,976, both boards connected throughout, longest gap between polls 4.7 s; 2 presses (12%, 316 and 338 ms) |
| `loop_log_20261215_133202.csv` | 13:32–13:42 | Wi-Fi off 13:40:15–13:40:55 (yellow fail-safe), site reached again at 13:40:57 |

- `measurement/results/README_1215_summary_ko.md`: a Korean summary of the six logs and the values taken from them.
- `measurement/results/trial_sheet_20261215.xlsx`: the operator's trial sheet with notes on where each value came from. Its rows 1–27 come from a run without the logger (`run_spot_1203.bat`).
- The phone recording of the five replays is kept on the team drive, not here, because the zoo footage shows part of a person.
- Fail-safe after stopping the bridge: Board A turns an enclosure LED yellow 15 s after its last state message. The LEDs were seen to turn yellow, but the delay was not timed reliably (the stopwatch readings in the trial sheet are shorter than the firmware allows), so it is reported as qualitative evidence only.

## Privacy

No video frame, face or personal identifier is stored here. Labels and logs hold only times, animal names, states and probabilities. No keys or tokens are included.
