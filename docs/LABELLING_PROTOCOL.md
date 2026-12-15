# SPOT Labelling Protocol (field recording, 28 Nov 2026)

The rulebook used for `data/field_labels/field_labels_1128_1.csv` (report Section 4.2).

## Unit

One still per minute from the 28 November recording, judged as a visitor standing at the viewing point would see it.

## Labels

- **Visible (1):** at least one porcupine can be seen, even partly. Record how many (1 or 2) and where (central sand, visitor window, front of the brush).
  Example: scene `L_020` at 15:22:30, two animals on the central sand.
- **Hidden (0):** neither animal can be seen. Record the likely hiding place (behind the brush, burrow entrance, inside the black tube, or unknown). A partly blocked animal counts as visible if any part of it can be seen.
  Example: scene `L_000` at 15:02:30.
- **Uncertain:** glare, blur or a shape that cannot be told apart from the background is flagged and left out. 3 of 102 scenes: `L_054`, `L_065`, `L_076`.

## Edge case: the rock

A grey rock in the centre looks like a resting porcupine to the detector but not to a person. People label a scene by whether a porcupine is actually there.

## Blind labelling

The labeller never saw the detector boxes or the model's forecasts.

## Double labelling

- First pass: Jung Jiwon, all 102 scenes (`field_labels_1128_1.csv`).
- Second pass: Chang Hyukjun, 20 scenes (8 visible and 12 hidden in the first pass; 19.6% of the 102, above the 10% minimum), without seeing the first labels or the detector output. Binary visible/hidden only (`field_labels_1128_2.csv`).
- Agreement: 20 of 20, Cohen's kappa 1.00 (`double_labelling_comparison.csv`).

## Column definitions (`field_labels_1128_1.csv`)

| Column | Meaning |
|---|---|
| `idx` | Scene number, 0–101 |
| `segment` | Clip the still comes from (short clips 1–4, long clip) |
| `real_time` | Clock time of the still |
| `approx_time` | `true` if the clock time was estimated |
| `image` | File name of the still |
| `visible_count` | Number of porcupines visible (0, 1 or 2) |
| `visible_zone_1`, `visible_zone_2` | Where each visible animal is |
| `hidden_zone_1`, `hidden_zone_2` | Likely hiding place of each hidden animal |
| `uncertain` | 1 if the scene was flagged and excluded |
| `note` | Free-text note |
