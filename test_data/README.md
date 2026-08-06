# test_data — a complete, real example cohort (CT15)

This folder holds one real NOR cohort (**CT15**, 8 animals / 8 trials) in the exact
input layout Phase 2 expects, so the pipeline can be run and inspected on genuine
data without a GPU or any of the raw video.

```
test_data/
└── mPFC_SIStag.TSC_NOR/                         # experiment ("NOR" in name selects the assay)
    ├── mPFC_SIStag_TSC_NOR_Cohorts.xlsx         # animal metadata + object colors
    ├── Trials_Frame.xlsx                        # per-trial fps/duration/frames + FO/NO L/R positions
    └── 20250123 mPFC_SIStag.TSC CT15 NOR/       # the cohort folder
        ├── frame.png                            # reference frame (arena + objects)
        ├── arena_config.json                    # manually marked arena corners
        ├── arena_preview.png                    # visual check of the arena selection
        └── Trial1..8 …DLC…csv                   # DeepLabCut tracking (head + middle_part)
```

The two spreadsheets are the study-wide metadata files; the pipeline automatically
selects the CT15 rows. To run Phase 2 on this cohort:

```bash
cd ../phase2_behavioral_analysis
python main.py --input ../test_data --output ../test_data_output/generated
```

The metrics this produces for CT15 are already provided in `../test_data_output/`
so you can compare without running.
