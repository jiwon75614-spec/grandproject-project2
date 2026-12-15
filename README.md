# SPOT — Evidence for the ACDT 2026 Project 2 Final Report (Track A, Group 3)

SPOT forecasts whether an African crested porcupine at Seoul Children's Grand Park will be visible when a visitor arrives, and shows the result on a website and a physical 3D map (route LEDs, enclosure RGB LEDs, voice).

This repository holds the data, evaluation outputs and measurement records that the final report cites. Each folder below lists the report section it supports.

- Website: https://wander-to-wonder-seoul.gladswift1024.chatgpt.site/
- Full prototype code (website, bridge, Arduino sketches): `SPOT_Prototype_1203` — to be added by the team

## Contents

| Folder | What it holds | Report section |
|---|---|---|
| `data/field_labels/` | Labels for 102 scenes from our own 28 Nov 2026 recording; second labeller's 20 scenes; agreement table | 4.1, 4.2 |
| `data/demo_video_labels/` | Human-checked boxes for 57 of 59 frames of the edited demo video (detector threshold choice only) | 3.3 (Table 1), 4.1 |
| `data/synthetic/` | Simulated training data, v2 (90 days, one row per minute) | 4.1, 5.1 |
| `evaluation/synthetic_30day/` | 30 synthetic forecast days against both baselines | 5, 6.1 |
| `evaluation/field_first_model/` | Re-runnable field evaluation of the first (five-state) model on the 70 field pairs, with block-bootstrap CIs | 5.3 (Table 4, "First model" row) |
| `measurement/` | Loop-logging wrapper, measurement procedure and the 15 Dec 2026 trial sheet | 3.5, 6, 7.2, Appendix B |
| `appendix_B/` | Local runtime trace, 3 Dec 2026 (recorded video → server) | Appendix B, Table B1 |

## Notes on each item

**Field labels (`data/field_labels/`)**
- `field_labels_1128_jung_jiwon.csv`: Jung Jiwon's blind labels for all 102 scenes (3 marked uncertain and excluded, leaving 99). The report cites this file as `field_labels_1128_1.csv`.
- `field_labels_1128_2_chang_hyukjun.csv`: Chang Hyukjun's independent labels for 20 of the 102 scenes (8 visible, 12 hidden). Only the binary visible/hidden label was recorded, not counts or zones.
- `double_labelling_comparison.csv`: both labels side by side. Agreement 20 of 20 (100%); Cohen's kappa = 1.00.

**Synthetic 30-day test (`evaluation/synthetic_30day/`)**
- `synthetic_30_day_results.json`: trained on days 1–60, tested on days 61–90 (12,300 ten-minute pairs, scikit-learn 1.8.0). Brier: HGB 0.159, persistence 0.215, constant 0.202. Paired differences: −0.056 [−0.072, −0.039] vs persistence and −0.043 [−0.054, −0.032] vs constant. Accuracy and F1 are higher for persistence (78.5%, 0.61) than for HGB (77.1%, 0.49).
- `rolling_origin_daily_10min.csv`: the same 30 days scored one day at a time, each day forecast by a model trained on all earlier days (mean Brier HGB 0.148, persistence 0.215, constant 0.202; HGB lower than both baselines on 28 of 30 days).
- Both use simulated data, not zoo observations. This split differs from Table 4's 72/18-day split.

**Field evaluation of the first model (`evaluation/field_first_model/`)**
- Run `python field_eval_deployed.py` inside the folder. It rebuilds the 70 field pairs from the labels, scores the exported five-state model (`porcupine_predictor_v2_nocrowd.js`), and writes the results and the moving-block bootstrap CIs (10,000 resamples; block lengths 1, 5, 10 and 20 minutes).
- Result: accuracy 60.0%, Brier 0.217; persistence 0.357; constant 29.6% 0.204. The script reproduces the saved CSVs exactly.
- The final pooled model (Brier 0.212) comes from `SPOT_Pooled_Model_Reproducibility.zip` — to be added by the team.

**Measurement (`measurement/`)**
- `code/spot_looplog.py` runs the unchanged bridge (`spot_bridge_1203.py`) and appends one CSV row per event to `logs/loop_log_<date>_<time>.csv`: a `poll` row about every 2 s, every board signal, and a `decision` row per button with the model percentage, LED colour, both shadow baselines and latency (button received → command sent to Board A). `README_측정절차.md` says the constant baseline is 27; the code and the report use 29.6.
- `results/trial_sheet_20261215.xlsx`: trials from 15 Dec 2026, with a session log sheet and notes on where each value came from.
- The phone recording of the five replays (step 3) is kept on the team drive, not here, because the zoo footage shows part of a person.
- Raw `logs/*.csv` files, the repeated fail-safe stop test and the 65-minute unattended run — to be added.

## Privacy

No video frame, face or personal identifier is stored here. Labels and logs hold only times, animal names, states and probabilities. No keys or tokens are included.
