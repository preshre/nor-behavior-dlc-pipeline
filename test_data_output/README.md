# test_data_output — expected results for the CT15 test cohort

`CT15_NOR_results.xlsx` contains the per-animal metrics the pipeline produces for
the 8 CT15 animals in `../test_data/` — total distance, FO/NO latency, duration,
and frequency, plus the preference index for each metric,
`PI = (NO − FO) / (NO + FO)`.

This lets anyone verify the pipeline: run Phase 2 on `../test_data/` and check that
the numbers match this file. (When you run it yourself, the full per-trial outputs —
`Cohort_*_results.xlsx`, trajectory and timeline plots — are written into a
`generated/` subfolder here.)
