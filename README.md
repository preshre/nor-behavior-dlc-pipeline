# NOR Behavioral Analysis Pipeline with DeepLabCut

Automated behavioral analysis of the **Novel Object Recognition (NOR)** assay in mice using **DeepLabCut (DLC)** markerless pose estimation followed by custom behavioral quantification.

The pipeline converts video-based animal tracking into standardized behavioral metrics, including object-investigation latency, duration, frequency, locomotor distance, and novelty preference indices. The same analysis framework also supports the **Open Field (OF)** assay.

A complete example NOR cohort (**CT15, 8 animals**) and corresponding expected output are included to support reproducibility and allow the behavioral-analysis stage to be tested without a GPU or raw-video processing.

---

## Overview

Manual scoring of object investigation in Novel Object Recognition experiments can be time-consuming and dependent on experimenter-defined scoring decisions.

This pipeline provides a reproducible two-stage workflow:

1. **Pose estimation** using DeepLabCut to track relevant body points from behavioral videos.
2. **Behavioral analysis** using the resulting tracking coordinates to quantify object investigation and locomotor behavior.

The two stages are intentionally separated. Once DeepLabCut tracking CSV files have been generated, the behavioral-analysis stage can be run independently on a CPU-only machine without DeepLabCut or a GPU.

The pipeline supports batch processing across animals and cohorts and generates standardized spreadsheets, trajectory plots, interaction timelines, and consolidated group-level results.

---

## Pipeline

```text
Raw behavioral video
        |
        |  FFmpeg transcode
        v
      MP4
        |
        v
+---------------------------+
| PHASE 1                   |
| DeepLabCut pose estimation|
| GPU / HPC                 |
+---------------------------+
        |
        |  DLC tracking CSV
        v
+---------------------------+
| PHASE 2                   |
| Behavioral analysis       |
| CPU only                  |
+---------------------------+
        |
        v
Per-animal behavioral metrics
        +
Per-cohort Excel workbooks
        +
Consolidated group results
        +
Trajectory/timeline plots
```

**Phase 1** requires a trained DeepLabCut model and GPU-enabled environment.

**Phase 2** requires only the tracking CSV files, experiment metadata, reference frame, and arena configuration.

The DeepLabCut tracking CSV therefore acts as the interface between the two phases.

---

## Repository Structure

```text
nor-behavior-dlc-pipeline/
│
├── README.md
├── LICENSE
├── CITATION.cff
├── requirements.txt
├── .gitignore
│
├── phase1_pose_estimation/
│   ├── process_videos_dlc.py
│   ├── run_dlc_seawulf.slurm
│   └── requirements.txt
│
├── phase2_behavioral_analysis/
│   ├── main.py
│   ├── processor.py
│   ├── analyzer_nor.py
│   ├── analyzer_of.py
│   ├── excel_writer_of.py
│   ├── arena_detector.py
│   └── utils.py
│
├── tools/
│   └── get_arena_coordinates.py
│
├── config/
│   └── dlc_config.example.yaml
│
├── test_data/
│   └── mPFC_SIStag.TSC_NOR/
│       ├── mPFC_SIStag_TSC_NOR_Cohorts.xlsx
│       ├── Trials_Frame.xlsx
│       └── 20250123 mPFC_SIStag.TSC CT15 NOR/
│           ├── frame.png
│           ├── arena_config.json
│           ├── arena_preview.png
│           └── Trial1...Trial8 DLC tracking CSV files
│
├── test_data_output/
│   ├── 20250123 mPFC_SIStag.TSC CT15 NOR_results.xlsx
│   ├── arena_detection.png
│   ├── object_detection.png
│   ├── rim_detection.png
│   └── frame_resized.png
│
└── videos/
    ├── Trial1_small.mp4
    └── Trial1DLC_Resnet50_dlc_pipelineSep3shuffle1_snapshot_best-100_p60_labeled_small.mp4
```

---

# Installation

The pose-estimation and behavioral-analysis stages have different dependency requirements. Separate Python environments are therefore recommended.

## Phase 2: Behavioral Analysis

For users who already have DeepLabCut tracking CSV files, only the lightweight Phase 2 environment is required.

From the repository root:

```bash
python -m venv .venv
source .venv/bin/activate
```

On Windows:

```bash
.venv\Scripts\activate
```

Install the behavioral-analysis dependencies:

```bash
pip install --upgrade pip
pip install -r requirements.txt
```

Phase 2 does **not** require a GPU.

---

## Phase 1: DeepLabCut Pose Estimation

Install the Phase 1 dependencies using:

```bash
pip install -r phase1_pose_estimation/requirements.txt
```

Phase 1 additionally requires:

* a trained DeepLabCut project
* a GPU-compatible DeepLabCut/PyTorch environment for accelerated inference
* FFmpeg for video transcoding

The provided SLURM script was used for GPU-based processing on an HPC environment and should be adapted to the local cluster configuration before use.

---

# Reproducing the Included Example

The repository contains a complete example NOR cohort under `test_data/`.

The example contains **CT15 with 8 animals / 8 trials** and includes:

* DeepLabCut tracking CSV files
* cohort metadata
* trial metadata
* reference frame
* arena coordinates

Therefore, the complete **Phase 2 behavioral analysis can be reproduced without a GPU**.

From the repository root, run:

```bash
cd phase2_behavioral_analysis

python main.py \
  --input ../test_data \
  --output ../test_data_output/generated
```

Alternatively, from inside `phase2_behavioral_analysis/`:

```bash
python main.py --input ../test_data --output ../test_data_output/generated
```

The included CT15 dataset contains eight trials, and the pipeline should process all eight animals/trials.

The provided reference workbook is:

```text
test_data_output/
└── 20250123 mPFC_SIStag.TSC CT15 NOR_results.xlsx
```

The newly generated results can be compared with this workbook to verify successful execution of the behavioral-analysis pipeline.

The repository also includes intermediate example images showing arena and object detection.

---

# Phase 1 — Pose Estimation

## Video Processing

`phase1_pose_estimation/process_videos_dlc.py` handles the video-processing and DeepLabCut inference stage.

The workflow consists of:

```text
Raw video
    ↓
FFmpeg transcoding
    ↓
MP4 video
    ↓
DeepLabCut inference
    ↓
Tracking CSV
```

Raw `.mpg` or `.avi` videos are transcoded to `.mp4` using H.264 while preserving the native frame rate before DeepLabCut inference.

The resulting tracking CSV files are subsequently consumed by Phase 2.

---

## Running on an HPC Cluster

A SLURM submission script is provided:

```bash
sbatch phase1_pose_estimation/run_dlc_seawulf.slurm
```

The supplied SLURM configuration reflects the environment in which the pipeline was developed and should be modified as necessary for other HPC systems.

---

## DeepLabCut Tracking

The DeepLabCut model tracks two body parts:

* **`head`** — used for object-investigation analysis
* **`middle_part`** — used for locomotor-distance analysis

The example DeepLabCut configuration is available at:

```text
config/dlc_config.example.yaml
```

The example configuration contains the relevant project parameters while local machine-specific paths have been removed.

The analysis uses a ResNet-50-based DeepLabCut model with a training fraction of 0.8 and a likelihood cutoff (`pcutoff`) of 0.6.

---

## Tracking CSV

The DeepLabCut tracking CSV forms the interface between Phase 1 and Phase 2.

A standard DLC output contains a three-row header describing:

```text
scorer
bodyparts
coords
```

followed by frame-level coordinates such as:

```text
frame
head_x
head_y
head_likelihood
middle_part_x
middle_part_y
middle_part_likelihood
```

Because Phase 2 operates on these exported coordinates rather than directly on the DeepLabCut model, behavioral analysis can be reproduced independently of the pose-estimation environment.

---

# Phase 2 — Behavioral Analysis

The Phase 2 analysis converts frame-level tracking coordinates into behavioral measurements.

The main entry point is:

```text
phase2_behavioral_analysis/main.py
```

---

## Input Data Layout

A typical NOR experiment should follow this structure:

```text
Experiments/
│
└── <ExperimentName>_NOR/
    │
    ├── <cohorts>.xlsx
    ├── Trials_Frame.xlsx
    │
    └── <cohort folder>/
        ├── frame.png
        ├── arena_config.json
        └── Trial1...TrialN DLC tracking CSV files
```

The included `test_data/` directory provides a complete working example of this structure.

---

## Cohort Metadata

The cohort workbook contains animal and experimental information used during analysis.

Depending on the experiment, this includes information such as:

```text
SN
Animal
Sex
Subject ID
Group
Trial number
Object colors
```

The pipeline uses this metadata to associate individual DLC tracking files with the appropriate animal and experimental group.

---

## Trial Metadata

`Trials_Frame.xlsx` contains trial-level information required for behavioral analysis, including:

* frame rate
* trial duration
* total number of frames
* familiar-object position
* novel-object position

The familiar and novel object positions identify whether each object is located on the left or right side of the arena for a given trial.

---

# Arena Configuration

Arena boundaries are defined using the reference image:

```text
frame.png
```

The four arena corners are stored in:

```text
arena_config.json
```

These coordinates are used for spatial calibration and conversion from pixel coordinates to physical distance.

The analysis uses the known arena dimensions:

```text
45.7 cm × 35.0 cm
```

An arena configuration can be generated using:

```bash
python tools/get_arena_coordinates.py
```

The included CT15 example already contains a valid:

```text
arena_config.json
```

so no manual arena selection is necessary when reproducing the test analysis.

---

# Novel Object Recognition Analysis

Object investigation is determined using the tracked **head** position.

For each object, the pipeline defines a **zone of interaction** extending:

```text
1 inch = 2.54 cm
```

beyond the object's edge.

The head position is evaluated frame-by-frame relative to these interaction zones.

---

## Behavioral Metrics

The NOR analysis calculates the following measurements.

### Total Distance

Cumulative locomotor displacement based on the tracked `middle_part` position.

Reported in:

```text
cm
```

### Latency

Time from the beginning of the trial until the animal first enters the interaction zone.

Calculated separately for:

* Familiar Object (FO)
* Novel Object (NO)

Reported in seconds.

### Duration

Total time spent within each object's interaction zone.

Calculated separately for:

* Familiar Object (FO)
* Novel Object (NO)

Reported in seconds.

### Frequency

Number of discrete entries into each object's interaction zone.

Calculated separately for:

* Familiar Object (FO)
* Novel Object (NO)

### Preference Index

Novel-object preference is summarized using:

```text
PI = (NO - FO) / (NO + FO)
```

Preference indices are calculated for the applicable behavioral measurements.

A value near zero indicates similar behavioral responses to the familiar and novel objects, while positive or negative values reflect the relative contribution of the novel and familiar object measurements, respectively.

---

# Running Phase 2 on New Data

From the `phase2_behavioral_analysis/` directory:

```bash
python main.py \
  --input /path/to/Experiments \
  --output /path/to/Results
```

Additional options include:

```text
--experiment <name>
--debug
```

For example:

```bash
python main.py \
  --input /path/to/Experiments \
  --output /path/to/Results \
  --debug
```

---

# Output

The analysis generates both numerical results and visualization outputs.

## Cohort Results

Each processed cohort generates an Excel workbook containing behavioral measurements for the animals in that cohort.

The workbook includes summary measurements and detailed behavioral information generated during analysis.

For the included CT15 example:

```text
20250123 mPFC_SIStag.TSC CT15 NOR_results.xlsx
```

---

## Consolidated Results

When multiple cohorts are processed, the pipeline generates consolidated experiment-level results containing animals across cohorts and experimental groups.

These outputs include the calculated preference-index columns and group-level summary information.

---

## Visualization

The pipeline generates behavioral visualizations including:

* animal trajectory plots
* object-interaction timelines
* arena-detection visualizations
* object-detection visualizations

Plots are generated as appropriate for the processed experiment and trial.

---

# Open Field Analysis

The Phase 2 framework also contains support for **Open Field (OF)** behavioral analysis.

The processor determines the appropriate analysis workflow from the experiment directory and routes the data to the corresponding analyzer.

Open Field functionality is implemented primarily in:

```text
phase2_behavioral_analysis/analyzer_of.py
phase2_behavioral_analysis/excel_writer_of.py
```

The included reproducibility dataset in this repository is specifically for the **Novel Object Recognition** workflow.

---

# Example Videos

The `videos/` directory contains compressed example videos illustrating the pose-estimation workflow:

```text
videos/
├── Trial1_small.mp4
└── Trial1DLC_Resnet50_dlc_pipelineSep3shuffle1_snapshot_best-100_p60_labeled_small.mp4
```

These provide an example of the behavioral video and the corresponding DeepLabCut-labeled output.

They are included for demonstration purposes and are not required to reproduce the Phase 2 analysis using `test_data/`.

---

# Reproducibility

The repository separates pose estimation from behavioral quantification so that the behavioral results can be reproduced directly from the supplied tracking data.

For the included CT15 example, reproducibility requires only:

```text
test_data/
requirements.txt
phase2_behavioral_analysis/
```

Run:

```bash
cd phase2_behavioral_analysis

python main.py \
  --input ../test_data \
  --output ../test_data_output/generated
```

and compare the generated results with:

```text
test_data_output/20250123 mPFC_SIStag.TSC CT15 NOR_results.xlsx
```

No GPU or DeepLabCut installation is required for this verification.

---

# Citation

Citation information for this software is provided in:

```text
CITATION.cff
```

If this pipeline is used in scientific work, please cite the associated manuscript and/or archived software release as appropriate.

The repository citation can be updated with the manuscript DOI and archived software DOI following publication.

---

# License

This repository is distributed under the terms specified in the [`LICENSE`](LICENSE) file.
