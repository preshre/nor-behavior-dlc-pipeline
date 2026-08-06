#!/bin/bash
#SBATCH --job-name=OF_DLC_analysis
#SBATCH --partition=gpu-compute             # GPU partition
#SBATCH --gres=gpu:1                        # Request 1 GPU
#SBATCH --cpus-per-task=8                   # 8 CPU cores
#SBATCH --mem=64G                           # 64GB RAM
#SBATCH --time=12:00:00                     # 12 hours max
#SBATCH --output=OF_DLC_%j.log              # Output log with job ID
#SBATCH --error=OF_DLC_%j.err               # Error log with job ID

# ============================================================================
# SLURM JOB FOR OPEN FIELD VIDEO PROCESSING AND DEEPLABCUT ANALYSIS
# ============================================================================
# This script:
# 1. Converts .mpg videos to .mp4 with proper frame rates
# 2. Runs DeepLabCut analysis on converted videos using GPU
# 3. Creates labeled videos with pose predictions
# ============================================================================

echo "=========================================="
echo "Job started at: $(date)"
echo "Job ID: $SLURM_JOB_ID"
echo "Node: $SLURMD_NODENAME"
echo "GPUs assigned: $CUDA_VISIBLE_DEVICES"
echo "=========================================="

# Load necessary modules
module load ffmpeg  # For video conversion
module load cuda    # For GPU support (if needed)
module load gcc/11.2.0  # For compilation

# Load Anaconda module
module load anaconda/3

# Activate DLC environment
conda activate /gpfs/home/dhsharma/.conda/envs/dlc310

echo ""
echo "Conda environment activated: $CONDA_DEFAULT_ENV"
echo "Python version: $(python --version)"
echo "DeepLabCut version: $(python -c 'import deeplabcut; print(deeplabcut.__version__)')"
echo ""

# ============================================================================
# CONFIGURATION - UPDATE THESE PATHS FOR YOUR ANALYSIS
# ============================================================================

# Path to your experiment folder
# NOTE: Use quotes to handle spaces in folder names
EXPERIMENT_FOLDER="/gpfs/projects/ShresthaGroup/experiments/mPFC_hSyn.TSC OF"

# Path to your DLC project config.yaml
# NOTE: This should be the FULL DLC project folder, not just the config file
DLC_CONFIG="${DLC_PROJECT}/config.yaml"

# Path to the processing script
SCRIPT_PATH="/gpfs/projects/ShresthaGroup/scripts/process_open_field_dlc.py"
DLC_PROJECT="/gpfs/projects/ShresthaGroup/DLC_projects/dlc_pipeline-Dhananjay-2025-09-03"

# Options
CREATE_LABELED_VIDEOS=true   # Set to false to skip labeled video creation (faster)
CONVERT_ONLY=false            # Set to true to only convert videos without DLC analysis

# ============================================================================
# VALIDATION
# ============================================================================

echo "Checking paths..."

if [ ! -d "$EXPERIMENT_FOLDER" ]; then
    echo "ERROR: Experiment folder not found: $EXPERIMENT_FOLDER"
    exit 1
fi

if [ ! -f "$DLC_CONFIG" ]; then
    echo "ERROR: DLC config file not found: $DLC_CONFIG"
    echo "Make sure the DLC project folder is in the correct location"
    exit 1
fi

if [ ! -f "$SCRIPT_PATH" ]; then
    echo "ERROR: Processing script not found: $SCRIPT_PATH"
    exit 1
fi

echo "✓ All paths validated"
echo ""

# ============================================================================
# GPU CHECK
# ============================================================================

echo "GPU Information:"
nvidia-smi
echo ""

# ============================================================================
# RUN PROCESSING
# ============================================================================

echo "=========================================="
echo "Starting video processing and DLC analysis"
echo "=========================================="
echo "Experiment: $EXPERIMENT_FOLDER"
echo "DLC Config: $DLC_CONFIG"
echo "=========================================="
echo ""

# Build command with proper quoting for paths with spaces
CMD="python \"$SCRIPT_PATH\" \"$EXPERIMENT_FOLDER\" \"$DLC_CONFIG\""

if [ "$CREATE_LABELED_VIDEOS" = false ]; then
    CMD="$CMD --no-labeled-videos"
fi

if [ "$CONVERT_ONLY" = true ]; then
    CMD="$CMD --convert-only"
fi

echo "Running command:"
echo "$CMD"
echo ""

# Run the processing script
eval $CMD

EXIT_CODE=$?

# ============================================================================
# COMPLETION
# ============================================================================

echo ""
echo "=========================================="
echo "Job completed at: $(date)"
echo "Exit code: $EXIT_CODE"
echo "=========================================="

if [ $EXIT_CODE -eq 0 ]; then
    echo "✓ Processing completed successfully!"
    echo ""
    echo "Output locations:"
    echo "  - CSV files: In each cohort folder (*DLC*.csv)"
    echo "  - Labeled videos: In each cohort folder (*_labeled.mp4)"
    echo "  - Log file: OF_DLC_${SLURM_JOB_ID}.log"
else
    echo "✗ Processing failed with exit code $EXIT_CODE"
    echo "Check error log: OF_DLC_${SLURM_JOB_ID}.err"
fi

exit $EXIT_CODE
