# Field Detector Comparison & Error Propagation (Appendix D, Tables D2 & D5)

Reproduces **Report Appendix D Table D2** (earlier five-state deployed model on the 70 field pairs: Brier `0.217` human / `0.196` all detections / `0.207` rock excluded; Gap `11.9 pp` vs `5.5 pp`; Gap >= 10 pp `30/70` vs `8/70`; F1 `0.125` / `0.511` / `0.160`) and **Table D5** (99 clearly labelled scenes with and without the rock mask).

## Run

From the repository root:

```bash
python evaluation/field_detection/field_detect_impact_table_d2.py
```

## Files

- `real_detect_compare.csv` — Scene-by-scene MegaDetector V6 detections vs human labels (102 scenes).
- `field_detect_impact_table_d2.py` — Executable script using `evaluation/field_first_model/porcupine_predictor_v2_nocrowd.js` and `field_labels_1128.csv`.
- `real_detect_impact_table_d2.csv` — Exact Table D2 10-minute summary (`0.217 / 0.196 / 0.207`).
- `real_detect_impact_table_d2_ci.csv` — 10-minute moving-block bootstrap 95% CIs (`B = 10,000`, `seed = 0`) for rock-exclusion effect (Gap `−6.40 pp [−10.05, −2.94]`; Brier `+0.0112 [−0.0197, +0.0576]`).
- `real_detect_impact_by_horizon.csv` — Multi-horizon (`5, 10, 15, 20, 30 min`) summary using the same deployed five-state model.
- `real_detect_table_d5.csv` — Exact Table D5 per-scene detector results (`57.6% -> 90.9%` agreement).
