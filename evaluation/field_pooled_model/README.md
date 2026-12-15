# Field Evaluation — Final Deployed Pooled HGB Model (28 Nov 2026, 70 pairs)

Reproduces **Report Table 4 ("Final model" row)** and **Table 5 (Zoo, 28 Nov paired Brier 95% CIs)** using the repository's exported pooled HGB model (`website/shared/porcupine-hgb-model.json`) and the same 70-pair pipeline as `evaluation/field_first_model/field_eval_deployed.py`.

## Run

From the repository root:

```bash
python evaluation/field_pooled_model/field_eval_pooled.py
```

## Outputs

- `field_eval_pooled_results.csv` — Accuracy (67.1%), Brier (0.212), F1 (0.080), TP/FP/FN/TN (1/4/19/46) alongside Persistence (0.357), Constant 29.6% (0.204) and First model (0.217).
- `field_eval_pooled_ci.csv` — Moving-block bootstrap 95% CIs (10-min block, 10,000 resamples, seed 0; plus 5-min, 20-min and i.i.d. sensitivity checks):
  - Final − Persistence: `−0.145 [−0.287, −0.015]`
  - Final − Constant: `+0.008 [−0.015, +0.035]`
  - Final − First model: `−0.004 [−0.025, +0.013]`
- `field_eval_pooled_pairs.csv` — Per-pair predictions for all 70 field pairs.
