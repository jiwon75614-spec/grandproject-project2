# SPOT Data Sheet

Summary of every data source used in the final report (Sections 4.1 and 4.4).

## Sources and licences

| Source | What it is | Licence / origin | Where it is |
|---|---|---|---|
| Field recording, 28 Nov 2026 | ~100 minutes of the African crested porcupine enclosure, Seoul Children's Grand Park, filmed by the team | Team's own footage | Raw video on the team drive (not in Git); labels in `data/field_labels/` |
| Simulator v2 | 90 synthetic days, one row per minute, 10:00–17:00 (37,800 rows) | Team code; behaviour rules from Coppola et al. (2019) and other published studies, plus team assumptions | `data/synthetic/SPOT_porcupine_synthetic_dataset_v2.csv` |
| KMA weather | Current and forecast weather used at run time | Korea Meteorological Administration open API | Read live by the server |
| OpenStreetMap paths | Walking routes and times in the park | ODbL | `website/public/paths.geojson`, `website/public/path_nodes.json` |
| MegaDetector V6 (MDV6-yolov10-e) | Pre-trained animal detector, used without retraining | AGPL-3.0 | Downloaded at run time (see `website/camera/requirements.txt`) |
| Edited demo video | 59 sampled frames, used only to choose the detector threshold and test the pipeline | Origin and licence not recorded | Labels in `data/demo_video_labels/`; video not in Git |

## Permission and consent

- Filmed from the public visitor area for coursework, with the camera pointed at the exhibit; no visitor faces were recorded.
- The park lets visitors take personal photos without applying but asks for an application for video shoots that use the park as a background (Seoul Facilities Corporation). We did not apply; any repeated or public data collection needs the park's approval first.
- The keeper interview (telephone, 2 Dec 2026) was for information only and recorded no personal data.

## Conditions of the field recording

- One camera angle (tablet on the visitor-side fence post), Saturday afternoon, 14:42–16:21.
- Clear and cold (forecast high about 9 °C), low winter sun with some glare.
- Camera distance and ambient noise were not recorded.

## Counts per class (10-minute pairs unless stated)

| Data set | Used for | Visible | Not visible | Total |
|---|---|---|---|---|
| Synthetic days 1–72 | Training (fixed-split models) | 8,922 | 20,598 | 29,520 |
| Synthetic days 73–90 | Locked synthetic test | 1,977 | 5,403 | 7,380 |
| Synthetic days 61–90 | 30-day rolling-origin evaluation | 3,432 | 8,868 | 12,300 |
| Field footage, 28 Nov (scenes) | Detector test | 19 | 80 | 99 (3 uncertain excluded) |
| Field footage, 28 Nov | Field forecast evaluation | 20 | 50 | 70 |
| Edited demo video (animals in frames) | Detector threshold | 43 | — | 57 checked of 59 |

Rows overlap and must not be summed. The deployed model was refitted on all 90 synthetic days.

## Known gaps

- One day, one session and one camera angle; afternoon only, with no rain, mornings or crowds.
- 20 of 102 scenes (19.6%) were double-labelled (100% agreement, Cohen's kappa 1.00); the second pass recorded binary labels only. The rest have one annotator.
- The demo video shows a different enclosure.
- Feeding time is unknown (14:00 assumed).
- Light and crowding were not measured at the enclosure.
