SPOT – files for ACDT feedback (Track A Group 3), 28 Nov 2026

1. SPOT_porcupine_synthetic_dataset_v2.csv  (37,800 rows = 90 days x 420 minutes)
   Synthetic training data generated from literature-informed behaviour rules (simulator v2).
   v2 change: daily temperatures now follow Seoul climate normals (v1 was about 10 °C too cold),
   and the zoo's official winter rule (porcupines displayed only at 0 °C or above) is applied.
   Columns
     day, date, weekend(1=Sat/Sun), time, minute_of_day, sunset_minute
     weather (clear/cloudy/rain), temp (°C), humidity (%), light (lux, from weather + sun height)
     crowd (0-1, simulated visitor level; peaks 14:30, doubled on weekends)
     zone_A, zone_B (5 zones; burrow_entrance and tyre_shelter are hidden, the rest visible)
     on_display (0 when temperature < 0 °C), visible_any (1 if at least one porcupine is visible)

2. evaluation_persistence_brier.csv
   Model vs persistence vs majority class vs base-rate forecast, accuracy and Brier score,
   for horizons 5/10/15/20/30 min. Two test designs: chronological (last 18 days) and 18 random days.

3. assumption_shift_test.csv
   Model trained on the default assumptions, tested on new data generated with changed assumptions
   (feeding time, rain effect, visitor avoidance, sunset pattern, companion following, combined).

4. calibration_reliability_en.png / calibration_bins.csv
   Reliability diagram: predicted probability vs observed visible share (chronological test, all horizons).
