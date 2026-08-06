"""
Experiment Processor
Handles orchestration of processing experiments and cohorts
UPDATED to support dynamic object colors and flexible trial counts
WITH COMPREHENSIVE LOGGING
"""

import os
import sys
import logging
from pathlib import Path
from datetime import datetime
import traceback

from utils import read_cohort_info, read_trial_info, find_cohort_excel
from arena_detector import ArenaDetector

# Import NOR analyzer
from analyzer_nor import MouseObjectInteractionAnalyzer, create_two_sheet_excel

# Import Open Field analyzer
from analyzer_of import OpenFieldAnalyzer
from excel_writer_of import create_openfield_excel


def detect_experiment_type(experiment_name):
    """
    Detect experiment type from folder name.
    
    Parameters:
    -----------
    experiment_name : str
        Experiment folder name (e.g., "mPFC_SIStag.TSC_NOR" or "mPFC_hSyn.TSC OF")
    
    Returns:
    --------
    str : 'NOR' or 'OF'
    """
    name_upper = experiment_name.upper()
    
    if 'NOR' in name_upper:
        return 'NOR'
    elif 'OF' in name_upper or 'OPEN' in name_upper or 'OPENFIELD' in name_upper:
        return 'OF'
    else:
        raise ValueError(
            f"Cannot determine experiment type from folder name: {experiment_name}\n"
            f"Folder name must contain 'NOR' or 'OF'"
        )


class TeeLogger:
    """
    Custom logger that writes to both console and file.
    Captures all print statements and writes them to log file.
    """
    def __init__(self, log_file):
        self.terminal = sys.stdout
        self.log = open(log_file, 'a', encoding='utf-8')
    
    def write(self, message):
        self.terminal.write(message)
        self.log.write(message)
        self.log.flush()
    
    def flush(self):
        self.terminal.flush()
        self.log.flush()
    
    def close(self):
        self.log.close()


class ExperimentProcessor:
    """Processes experiments and their cohorts."""
    
    def __init__(self, input_folder, output_folder, debug=False):
        """
        Initialize the processor.
        
        Parameters:
        -----------
        input_folder : str
            Path to folder containing experiment folders
        output_folder : str
            Path to output folder
        debug : bool
            Enable debug output
        """
        self.input_folder = Path(input_folder)
        self.output_folder = Path(output_folder)
        self.debug = debug
        
        # Arena specifications
        # NOR: 45.7 cm × 35.0 cm
        # OF: 43.0 cm × 43.0 cm
        self.arena_real_size_nor = (45.7, 35.0)
        self.arena_real_size_of = (43.0, 43.0)
        
        # DLC video resolution (constant)
        self.dlc_frame_width = 1920
        self.dlc_frame_height = 1080
        
        # Logging
        self.log_file = None
        self.tee_logger = None
        self.setup_logging()
    
    def setup_logging(self):
        """
        Set up logging to both console and file.
        Uses a SINGLE log file that appends each run (not timestamped).
        """
        # Create output folder if it doesn't exist
        self.output_folder.mkdir(parents=True, exist_ok=True)
        
        # Use fixed log filename (not timestamped)
        self.log_file = self.output_folder / "pipeline_log.txt"
        
        # Check if log file already exists
        log_exists = self.log_file.exists()
        
        # Append to log file (or create if doesn't exist)
        with open(self.log_file, 'a', encoding='utf-8') as f:
            # Add separator between runs
            if log_exists:
                f.write("\n\n" + "=" * 80 + "\n")
                f.write("=" * 80 + "\n")
            
            f.write("=" * 80 + "\n")
            f.write("NOR PIPELINE EXECUTION LOG\n")
            f.write("=" * 80 + "\n")
            f.write(f"Run started: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write(f"Input folder: {self.input_folder.absolute()}\n")
            f.write(f"Output folder: {self.output_folder.absolute()}\n")
            f.write(f"Debug mode: {self.debug}\n")
            f.write("=" * 80 + "\n\n")
        
        # Redirect stdout to both console and log file
        self.tee_logger = TeeLogger(self.log_file)
        sys.stdout = self.tee_logger
        
        if log_exists:
            print(f"📝 Logging to existing file: {self.log_file.name}")
        else:
            print(f"📝 Logging enabled: {self.log_file.name}")
    
    def close_logging(self):
        """Close the log file and restore stdout"""
        if self.tee_logger:
            # Write end separator to log file before closing
            with open(self.log_file, 'a', encoding='utf-8') as f:
                f.write("\n" + "=" * 80 + "\n")
                f.write(f"Run completed: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
                f.write("=" * 80 + "\n")
            
            sys.stdout = self.tee_logger.terminal
            self.tee_logger.close()
            print(f"\n📝 Log saved to: {self.log_file}")
    
    def log_error(self, error_msg, exception=None):
        """Log an error with optional exception traceback"""
        print(f"\n{'='*80}")
        print(f"❌ ERROR: {error_msg}")
        if exception:
            print(f"Exception: {type(exception).__name__}: {exception}")
            if self.debug:
                traceback.print_exc()
        print(f"{'='*80}\n")
    
    def _check_and_resize_frame(self, frame_path, output_folder, dlc_width=1920, dlc_height=1080):
        """
        Check if frame resolution matches DLC video resolution.
        If not, resize and save a copy.
        
        Parameters:
        -----------
        frame_path : Path
            Path to frame.png
        output_folder : Path
            Output folder to save resized frame
        dlc_width : int
            DLC video width (from trial info)
        dlc_height : int
            DLC video height (from trial info)
            
        Returns:
        --------
        Path : Path to frame (original or resized)
        """
        import cv2
        
        # Load frame to check dimensions
        frame = cv2.imread(str(frame_path))
        if frame is None:
            raise ValueError(f"Failed to load frame: {frame_path}")
        
        h, w = frame.shape[:2]
        
        if w == dlc_width and h == dlc_height:
            print(f"   ✅ Frame resolution matches DLC: {w}×{h}")
            return frame_path
        
        # Resolution mismatch - need to resize
        print(f"   ⚠️  Frame resolution mismatch!")
        print(f"      Frame: {w}×{h}")
        print(f"      DLC:   {dlc_width}×{dlc_height}")
        print(f"   🔄 Resizing frame to match DLC resolution...")
        
        # Resize frame
        frame_resized = cv2.resize(frame, (dlc_width, dlc_height))
        
        # Save resized frame
        resized_path = output_folder / 'frame_resized.png'
        cv2.imwrite(str(resized_path), frame_resized)
        
        print(f"   ✅ Resized frame saved: {resized_path.name}")
        print(f"      Now: {dlc_width}×{dlc_height}")
        
        return resized_path
        
    def _get_arena_coordinates_interactive(self, frame_path, cohort_path):
        """
        Interactive method to get arena coordinates by clicking.
        Shows frame, asks user to click 4 corners, saves config.
        
        Parameters:
        -----------
        frame_path : Path
            Path to frame image
        cohort_path : Path
            Cohort folder to save arena_config.json
            
        Returns:
        --------
        dict : arena_config with arena_bounds, or None if failed
        """
        import cv2
        import matplotlib.pyplot as plt
        from matplotlib.patches import Rectangle
        import json
        
        frame = cv2.imread(str(frame_path))
        if frame is None:
            print(f"❌ Could not load frame for interactive selection")
            return None
        
        print(f"\n{'='*60}")
        print(f"🖱️  INTERACTIVE ARENA SELECTION")
        print(f"{'='*60}")
        print(f"Please click 4 corners of the arena in order:")
        print(f"  1. TOP-LEFT corner")
        print(f"  2. TOP-RIGHT corner")
        print(f"  3. BOTTOM-LEFT corner")
        print(f"  4. BOTTOM-RIGHT corner")
        print(f"\nA window will open - click the 4 corners")
        print(f"Then close the window to continue")
        print(f"{'='*60}\n")
        
        # Show frame
        fig, ax = plt.subplots(1, 1, figsize=(14, 10))
        ax.imshow(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
        ax.set_title('Click 4 corners: 1.TOP-LEFT, 2.TOP-RIGHT, 3.BOTTOM-LEFT, 4.BOTTOM-RIGHT', 
                    fontsize=14, fontweight='bold', pad=20)
        ax.set_xlabel('X Position (pixels)', fontsize=12)
        ax.set_ylabel('Y Position (pixels)', fontsize=12)
        
        # Get 4 clicks
        try:
            print("Waiting for clicks...")
            coords = plt.ginput(4, timeout=0)
            plt.close()
        except Exception as e:
            print(f"❌ Error getting coordinates: {e}")
            plt.close()
            return None
        
        if len(coords) != 4:
            print(f"❌ Need exactly 4 points, got {len(coords)}")
            return None
        
        print(f"\n✓ Got 4 clicks!")
        for i, (x, y) in enumerate(coords, 1):
            print(f"  Point {i}: ({int(x)}, {int(y)})")
        
        # Calculate bounds from clicks
        xs = [c[0] for c in coords]
        ys = [c[1] for c in coords]
        
        arena_bounds = {
            'x_min': int(min(xs)),
            'x_max': int(max(xs)),
            'y_min': int(min(ys)),
            'y_max': int(max(ys))
        }
        
        width = arena_bounds['x_max'] - arena_bounds['x_min']
        height = arena_bounds['y_max'] - arena_bounds['y_min']
        
        print(f"\n✓ Arena bounds calculated:")
        print(f"  X: {arena_bounds['x_min']} to {arena_bounds['x_max']} ({width} pixels)")
        print(f"  Y: {arena_bounds['y_min']} to {arena_bounds['y_max']} ({height} pixels)")
        
        # Show preview
        fig, ax = plt.subplots(1, 1, figsize=(14, 10))
        ax.imshow(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
        
        # Draw arena rectangle
        arena_rect = Rectangle(
            (arena_bounds['x_min'], arena_bounds['y_min']),
            width, height,
            linewidth=4, edgecolor='blue', facecolor='none',
            linestyle='--', label='Your Arena Bounds'
        )
        ax.add_patch(arena_rect)
        
        # Mark clicked points
        for i, (x, y) in enumerate(coords, 1):
            ax.plot(x, y, 'ro', markersize=12, markeredgewidth=2, markeredgecolor='white')
            ax.text(x+25, y-25, f'{i}', fontsize=16, color='red', fontweight='bold',
                    bbox=dict(boxstyle='round', facecolor='white', alpha=0.9))
        
        ax.set_title('✓ Arena Preview - Does this look correct?', 
                    fontsize=16, fontweight='bold', pad=20, color='green')
        ax.legend(fontsize=14)
        ax.set_xlabel('X Position (pixels)', fontsize=12)
        ax.set_ylabel('Y Position (pixels)', fontsize=12)
        
        plt.tight_layout()
        preview_path = cohort_path / 'arena_preview.png'
        plt.savefig(str(preview_path), dpi=150, bbox_inches='tight')
        print(f"✓ Preview saved: {preview_path.name}")
        plt.show()
        
        # Save config
        arena_config = {
            '_comment': 'Arena coordinates for this cohort - manually selected',
            '_created': 'By clicking 4 corners interactively',
            'arena_bounds': arena_bounds
        }
        
        config_path = cohort_path / 'arena_config.json'
        with open(config_path, 'w') as f:
            json.dump(arena_config, f, indent=2)
        
        print(f"\n✅ Saved: arena_config.json")
        print(f"   Location: {config_path}")
        print(f"   (Will be used automatically next time!)")
        
        return arena_config
        
    def discover_experiments(self):
        """
        Discover all experiment folders in input directory.
        
        Returns:
        --------
        list : List of experiment folder names
        """
        experiments = []
        
        for item in self.input_folder.iterdir():
            if item.is_dir():
                # Check if it looks like an experiment folder
                # (has cohort Excel or has cohort subfolders)
                has_cohort_excel = find_cohort_excel(str(item)) is not None
                has_cohort_folders = any(
                    subdir.is_dir() and subdir.name.startswith('Cohort')
                    for subdir in item.iterdir()
                )
                
                if has_cohort_excel or has_cohort_folders:
                    experiments.append(item.name)
        
        return sorted(experiments)
    
    def discover_cohorts(self, experiment_folder):
        """
        Discover all cohort folders in an experiment.
        
        Parameters:
        -----------
        experiment_folder : Path
            Path to experiment folder
            
        Returns:
        --------
        list : List of cohort folder names
        """
        cohorts = []
        
        for item in experiment_folder.iterdir():
            if not item.is_dir():
                continue
            
            # Skip common non-cohort folders
            skip_names = ['__pycache__', '.git', '.DS_Store', 'temp', 'tmp']
            if item.name in skip_names or item.name.startswith('.'):
                continue
            
            # Check if folder has CSV files (indicates it's a cohort folder)
            csv_files = list(item.glob('*.csv'))
            if csv_files:
                cohorts.append(item.name)
                if self.debug:
                    print(f"   Found cohort folder: {item.name} ({len(csv_files)} CSV files)")
        
        return sorted(cohorts)
    
    def process_all_experiments(self):
        """
        Process all experiments in the input folder.
        
        Returns:
        --------
        int : Number of successfully processed experiments
        """
        experiments = self.discover_experiments()
        
        if not experiments:
            print("⚠️  No experiments found in input folder")
            return 0
        
        print(f"\n✅ Found {len(experiments)} experiment(s):")
        for exp in experiments:
            print(f"   • {exp}")
        
        success_count = 0
        
        for exp_name in experiments:
            print(f"\n{'='*80}")
            print(f"PROCESSING EXPERIMENT: {exp_name}")
            print(f"{'='*80}")
            
            try:
                if self.process_experiment(exp_name):
                    success_count += 1
            except Exception as e:
                print(f"❌ Failed to process experiment '{exp_name}': {e}")
                if self.debug:
                    traceback.print_exc()
        
        return success_count
    
    def process_experiment(self, experiment_name):
        """
        Process a single experiment.
        
        Parameters:
        -----------
        experiment_name : str
            Name of the experiment folder
            
        Returns:
        --------
        bool : True if successful
        """
        exp_input_path = self.input_folder / experiment_name
        exp_output_path = self.output_folder / experiment_name
        
        if not exp_input_path.exists():
            print(f"❌ Experiment folder not found: {exp_input_path}")
            return False
        
        # Detect experiment type
        try:
            experiment_type = detect_experiment_type(experiment_name)
            print(f"🔬 Experiment type: {experiment_type}")
        except ValueError as e:
            print(f"❌ {e}")
            return False
        
        # Create output folder
        exp_output_path.mkdir(parents=True, exist_ok=True)
        
        # Find cohort info Excel
        cohort_excel = find_cohort_excel(str(exp_input_path))
        if not cohort_excel:
            print(f"⚠️  No cohort info Excel found in {exp_input_path}")
            return False
        
        print(f"📄 Cohort info: {Path(cohort_excel).name}")
        
        # Find trial frame info Excel
        trial_excel = None
        for name in ['Trials_Frame.xlsx', 'Trial_Frame.xlsx', 'trials_frame.xlsx']:
            path = exp_input_path / name
            if path.exists():
                trial_excel = str(path)
                break
        
        if not trial_excel:
            print(f"⚠️  No Trials_Frame.xlsx found in {exp_input_path}")
            return False
        
        print(f"📄 Trial info: {Path(trial_excel).name}")
        
        # Read trial info
        try:
            trial_info = read_trial_info(trial_excel)
            print(f"✅ Loaded trial info for {len(trial_info)} trial(s)")
        except Exception as e:
            print(f"❌ Failed to read trial info: {e}")
            return False
        
        # Discover cohorts
        cohorts = self.discover_cohorts(exp_input_path)
        
        if not cohorts:
            print(f"⚠️  No cohort folders found in {exp_input_path}")
            return False
        
        print(f"\n✅ Found {len(cohorts)} cohort(s):")
        for cohort in cohorts:
            print(f"   • {cohort}")
        
        # Process each cohort
        cohort_success = 0
        for cohort_name in cohorts:
            print(f"\n{'-'*80}")
            print(f"PROCESSING COHORT: {cohort_name}")
            print(f"{'-'*80}")
            
            try:
                if self.process_cohort(
                    exp_input_path, 
                    cohort_name, 
                    cohort_excel,
                    trial_excel,  # Add trial_excel
                    trial_info,
                    exp_output_path,
                    experiment_type  # Add experiment_type
                ):
                    cohort_success += 1
            except Exception as e:
                print(f"❌ Failed to process cohort '{cohort_name}': {e}")
                if self.debug:
                    traceback.print_exc()
        
        print(f"\n{'='*80}")
        print(f"EXPERIMENT SUMMARY: {experiment_name}")
        print(f"{'='*80}")
        print(f"✅ Successfully processed: {cohort_success}/{len(cohorts)} cohort(s)")
        
        # Create consolidated Excel with all animals from all cohorts
        if cohort_success > 0:
            print(f"\n📊 Creating consolidated results Excel...")
            try:
                self._create_consolidated_excel(exp_output_path, experiment_name, experiment_type)
            except Exception as e:
                print(f"⚠️  Failed to create consolidated Excel: {e}")
                if self.debug:
                    traceback.print_exc()
        
        return cohort_success > 0
    
    def process_cohort(self, exp_path, cohort_name, cohort_excel, trial_excel, trial_info, exp_output_path, experiment_type):
        """
        Process a single cohort.
        
        Parameters:
        -----------
        exp_path : Path
            Path to experiment folder
        cohort_name : str
            Name of cohort folder (e.g., 'Cohort_1')
        cohort_excel : str
            Path to cohort info Excel
        trial_excel : str
            Path to Trials_Frame.xlsx
        trial_info : dict
            Trial frame information (all cohorts - for backward compatibility)
        exp_output_path : Path
            Path to experiment output folder
        experiment_type : str
            'NOR' or 'OF'
            
        Returns:
        --------
        bool : True if successful
        """
        cohort_path = exp_path / cohort_name
        cohort_output_path = exp_output_path / cohort_name
        cohort_output_path.mkdir(parents=True, exist_ok=True)
        
        # Extract cohort number from name
        # Try multiple patterns:
        # 1. "Cohort_11" -> 11
        # 2. "CT11" in name -> 11
        # 3. "Cohort 11" -> 11
        cohort_number = None
        
        import re
        
        # Pattern 1: Cohort_N or Cohort-N
        match = re.search(r'Cohort[_-](\d+)', cohort_name, re.IGNORECASE)
        if match:
            cohort_number = int(match.group(1))
        
        # Pattern 2: CTN (e.g., CT11, CT15)
        if cohort_number is None:
            match = re.search(r'CT(\d+)', cohort_name, re.IGNORECASE)
            if match:
                cohort_number = int(match.group(1))
        
        # Pattern 3: Cohort N (with space)
        if cohort_number is None:
            match = re.search(r'Cohort\s+(\d+)', cohort_name, re.IGNORECASE)
            if match:
                cohort_number = int(match.group(1))
        
        if cohort_number is None:
            print(f"⚠️  Cannot extract cohort number from '{cohort_name}'")
            print(f"    Expected patterns: 'Cohort_N', 'CTN', or 'Cohort N'")
            return False
        
        # Read cohort info
        try:
            cohort_data = read_cohort_info(cohort_excel, cohort_number)
            cohort_full_name = cohort_data['cohort_name']
            cohort_trials = cohort_data['trials']
            
            # Object info only for NOR experiments
            if experiment_type == 'NOR':
                object_info = cohort_data.get('object_info', {'FO': 'green', 'NO': 'white'})
                print(f"📋 Cohort: {cohort_full_name}")
                print(f"📋 Trials in cohort: {len(cohort_trials)}")
                print(f"🎨 Objects: FO = {object_info['FO']}, NO = {object_info['NO']}")
            else:
                object_info = None
                print(f"📋 Cohort: {cohort_full_name}")
                print(f"📋 Trials in cohort: {len(cohort_trials)}")
        except Exception as e:
            print(f"❌ Failed to read cohort info for cohort {cohort_number}: {e}")
            return False
        
        # Find frame.png in cohort folder
        frame_path = cohort_path / 'frame.png'
        if not frame_path.exists():
            print(f"❌ frame.png not found in {cohort_path}")
            return False
        
        print(f"🖼️  Frame: {frame_path.name}")
        
        # Get DLC resolution from trial info FOR THIS COHORT ONLY
        # Load trial info filtered for this cohort
        cohort_trial_info = read_trial_info(trial_excel, cohort_full_name)
        
        dlc_width, dlc_height = 1920, 1080  # Default
        if cohort_trial_info:
            # Get first trial's resolution from THIS cohort
            first_trial = next(iter(cohort_trial_info.values()), None)
            if first_trial:
                dlc_width = first_trial.get('width', 1920)
                dlc_height = first_trial.get('height', 1080)
                print(f"📐 DLC resolution for {cohort_full_name}: {dlc_width}×{dlc_height}")
        else:
            print(f"⚠️  No trial info found for this cohort, using default: {dlc_width}×{dlc_height}")
        
        # Check and resize frame if needed to match DLC resolution
        frame_path = self._check_and_resize_frame(frame_path, cohort_output_path, dlc_width, dlc_height)
        
        # Arena Detection (Manual or from saved config)
        print(f"\n{'─'*60}")
        print("ARENA DETECTION")
        print(f"{'─'*60}")
        
        # Check if arena_config.json exists in this cohort folder
        arena_config_path = cohort_path / 'arena_config.json'
        arena_config = None
        
        if arena_config_path.exists():
            print(f"✓ Found arena_config.json, using saved coordinates...")
            import json
            with open(arena_config_path, 'r') as f:
                arena_config = json.load(f)
        else:
            print(f"⚠️  No arena_config.json found")
            print(f"   Will ask you to click arena corners...")
            
            # Interactive coordinate selection
            arena_config = self._get_arena_coordinates_interactive(frame_path, cohort_path)
            
            if arena_config is None:
                print(f"❌ Failed to get arena coordinates")
                return False
        
        try:
            detector = ArenaDetector(str(frame_path), rim_bounds=None, 
                                    debug=self.debug, arena_config=arena_config)
            arena_bounds = detector.detect_and_validate()
            
            # Save arena detection visualization
            viz_path = cohort_output_path / 'arena_detection.png'
            detector.create_visualization(str(viz_path))
            
            print(f"✅ Arena detected: x=[{arena_bounds['x_min']}-{arena_bounds['x_max']}], "
                  f"y=[{arena_bounds['y_min']}-{arena_bounds['y_max']}]")
        except Exception as e:
            print(f"❌ Arena detection failed: {e}")
            if self.debug:
                traceback.print_exc()
            return False
        
        # Step 2: Process trials
        print(f"\n{'─'*60}")
        print(f"STEP 2: PROCESSING TRIALS")
        print(f"{'─'*60}")
        
        all_results = []
        processed_count = 0
        
        # Get NOR trial numbers from cohort data
        nor_trial_numbers = cohort_data.get('nor_trial_numbers', [])
        
        # Get list of CSV files
        all_csv_files = list(cohort_path.glob('Trial*.csv'))
        print(f"📁 Found {len(all_csv_files)} CSV file(s) in cohort folder")
        
        # Determine which trials to process
        trials_to_process = []
        
        if nor_trial_numbers:
            print(f"📋 NOR trials specified in Excel: {nor_trial_numbers}")
            # Process only trials listed in NOR column
            for trial_num in nor_trial_numbers:
                # Find CSV file for this trial number - match DLC naming pattern
                # Pattern: Trial{num}DLC*.csv or Trial{num}_*.csv or Trial{num}.csv
                csv_files = list(cohort_path.glob(f'Trial{trial_num}DLC*.csv')) + \
                           list(cohort_path.glob(f'Trial{trial_num}_*.csv')) + \
                           list(cohort_path.glob(f'Trial{trial_num}.csv'))
                
                if not csv_files:
                    print(f"⚠️  No CSV found for Trial {trial_num} (specified in Excel), skipping")
                    continue
                
                csv_file = csv_files[0]
                trial_name = csv_file.stem.split('DLC')[0]
                
                # Find the animal info for this trial
                trial_data = None
                sn = None
                for animal_sn, animal_data in cohort_trials.items():
                    if animal_data.get('nor_trial') == trial_num:
                        trial_data = animal_data
                        sn = animal_sn
                        break
                
                if trial_data is None:
                    print(f"⚠️  No animal info found for Trial {trial_num}, using defaults")
                    trial_data = {
                        'animal': f'Unknown_{trial_num}',
                        'sex': 'Unknown',
                        'subject_id': f'Trial_{trial_num}',
                        'group': 'Unknown'
                    }
                    sn = str(trial_num)
                
                trials_to_process.append((trial_num, sn, trial_data, csv_file, trial_name))
        else:
            print(f"⚠️  No NOR trial numbers found in Excel, processing by SN")
            # Fall back to old behavior - process based on SN
            for sn, trial_data in cohort_trials.items():
                # Match DLC naming pattern
                csv_files = list(cohort_path.glob(f'Trial{sn}DLC*.csv')) + \
                           list(cohort_path.glob(f'Trial{sn}_*.csv')) + \
                           list(cohort_path.glob(f'Trial{sn}.csv'))
                
                if not csv_files:
                    print(f"⚠️  No CSV found for SN {sn}, skipping")
                    continue
                
                csv_file = csv_files[0]
                trial_name = csv_file.stem.split('DLC')[0]
                trial_num = sn  # Use SN as trial number
                
                trials_to_process.append((trial_num, sn, trial_data, csv_file, trial_name))
        
        # Process each trial
        for trial_num, sn, trial_data, csv_file, trial_name in trials_to_process:
            # Get trial metadata from cohort-specific trial_info
            if trial_name in cohort_trial_info:
                info = cohort_trial_info[trial_name]
                if nor_trial_numbers:
                    print(f"\n📊 Processing Trial {trial_num} ({trial_name}) - Animal: {trial_data['animal']} (SN {sn}) with metadata...")
                else:
                    print(f"\n📊 Processing Trial {sn} ({trial_name}) with metadata...")
            else:
                if nor_trial_numbers:
                    print(f"\n📊 Processing Trial {trial_num} ({trial_name}) - Animal: {trial_data['animal']} (SN {sn}) with default metadata...")
                else:
                    print(f"\n📊 Processing Trial {sn} ({trial_name}) with default metadata...")
                print(f"   ⚠️  No frame info found, using defaults:")
                
                # Set defaults based on experiment type
                if experiment_type == 'NOR':
                    print(f"      FPS: 30, Duration: 300s, FO: Left, NO: Right")
                    info = {
                        'fps': 30.0,
                        'duration': 300.0,
                        'total_frames': 9000,
                        'fo_position': 'L',
                        'no_position': 'R'
                    }
                else:  # OF
                    print(f"      FPS: 30, Duration: 900s (15 min)")
                    info = {
                        'fps': 30.0,
                        'duration': 900.0,  # 15 minutes for OF
                        'total_frames': 27000
                    }
            
            try:
                # Create trial output folder
                trial_output_path = cohort_output_path / f"{trial_name}_graphs"
                trial_output_path.mkdir(parents=True, exist_ok=True)
                
                # ========== EXPERIMENT-SPECIFIC PROCESSING ==========
                if experiment_type == 'NOR':
                    # --- NOR PROCESSING ---
                    print(f"   🔬 NOR Analysis")
                    
                    # Initialize NOR analyzer
                    analyzer = MouseObjectInteractionAnalyzer(
                        arena_bounds,
                        self.arena_real_size_nor,
                        video_fps=info['fps'],
                        video_duration=info['duration'],
                        total_frames=info['total_frames']
                    )
                    
                    # Detect objects
                    print(f"   🔍 Detecting objects (FO: {object_info['FO']} on {info['fo_position']}, NO: {object_info['NO']} on {info['no_position']})...")
                    
                    # Save object detection visualization to cohort output folder
                    object_detection_viz_path = cohort_output_path / 'object_detection.png'
                    
                    fo_center, fo_boundary, no_center, no_boundary = analyzer.detect_all_objects(
                        str(frame_path),
                        fo_position=info['fo_position'],
                        no_position=info['no_position'],
                        fo_color=object_info['FO'],
                        no_color=object_info['NO'],
                        debug=False,
                        save_path=str(object_detection_viz_path)
                    )
                    print(f"   ✅ Objects detected - FO: {fo_center}, NO: {no_center}")
                    
                    # Load and analyze tracking data
                    df = analyzer.load_tracking_data(str(csv_file))
                    results, df_with_interactions = analyzer.analyze_interactions(df)
                    
                    # Create plots
                    analyzer.create_publication_plots(
                        df_with_interactions, 
                        results, 
                        str(frame_path), 
                        trial_name, 
                        str(trial_output_path)
                    )
                    
                    # Collect NOR results
                    all_results.append({
                        'SN': sn,
                        'Animal': trial_data['animal'],
                        'Sex': trial_data['sex'],
                        'Subject_ID': trial_data['subject_id'],
                        'Group': trial_data['group'],
                        'Total_Distance_cm': results['total_distance_cm'],
                        'FO_Latency_sec': results['fo_latency_sec'],
                        'FO_Duration_sec': results['fo_time_in_boundary_sec'],
                        'FO_Frequency': results['fo_entries'],
                        'NO_Latency_sec': results['no_latency_sec'],
                        'NO_Duration_sec': results['no_time_in_boundary_sec'],
                        'NO_Frequency': results['no_entries'],
                        'FO_Bouts': results['fo_bouts'],
                        'NO_Bouts': results['no_bouts']
                    })
                    
                elif experiment_type == 'OF':
                    # --- OPEN FIELD PROCESSING ---
                    print(f"   🔬 Open Field Analysis")
                    
                    # Initialize OF analyzer
                    analyzer = OpenFieldAnalyzer(
                        arena_bounds,
                        self.arena_real_size_of,
                        video_fps=info['fps'],
                        video_duration=info['duration'],
                        total_frames=info['total_frames']
                    )
                    
                    # Load trajectory (middle_part coordinates only)
                    analyzer.load_trajectory(str(csv_file), confidence_threshold=0.9)
                    
                    # Classify zones
                    analyzer.classify_zones()
                    
                    # Calculate metrics
                    analyzer.calculate_metrics()
                    
                    # Create visualization
                    viz_path = trial_output_path / f'{trial_name}_zones_trajectory.png'
                    analyzer.create_visualization(str(frame_path), str(viz_path))
                    
                    # Collect OF results
                    result_dict = analyzer.to_dict({
                        'sn': sn,
                        'animal': trial_data['animal'],
                        'sex': trial_data['sex'],
                        'subject_id': trial_data['subject_id'],
                        'group': trial_data['group']
                    })
                    all_results.append(result_dict)
                
                else:
                    raise ValueError(f"Unknown experiment type: {experiment_type}")
                
                processed_count += 1
                print(f"   ✅ Trial {sn} completed")
                
            except Exception as e:
                print(f"   ❌ Trial {sn} failed: {e}")
                if self.debug:
                    traceback.print_exc()
        
        # Create Excel report
        if all_results:
            excel_name = f"{cohort_name}_results.xlsx"
            excel_path = cohort_output_path / excel_name
            
            if experiment_type == 'NOR':
                create_two_sheet_excel(all_results, str(excel_path))
            elif experiment_type == 'OF':
                create_openfield_excel(all_results, str(excel_path))
            
            print(f"\n✅ Cohort {cohort_name} completed:")
            print(f"   • Processed trials: {processed_count}/{len(cohort_trials)}")
            print(f"   • Results saved: {excel_name}")
            print(f"   • Output folder: {cohort_output_path}")
            
            return True
        else:
            print(f"\n⚠️  No trials successfully processed for cohort {cohort_name}")
            return False
    
    def _create_consolidated_excel(self, exp_output_path, experiment_name, experiment_type):
        """
        Create consolidated Excel with all animals from all cohorts.
        
        For NOR: Two sheets ('All Animals' + 'Summary' with PI calculations)
        For OF: Single sheet with all animals in template format
        
        Parameters:
        -----------
        exp_output_path : Path
            Path to experiment output folder
        experiment_name : str
            Name of the experiment
        experiment_type : str
            'NOR' or 'OF'
        """
        import pandas as pd
        import numpy as np
        from openpyxl import load_workbook
        from openpyxl.styles import Font, PatternFill, Alignment
        
        print(f"  📁 Scanning cohort folders in: {exp_output_path}")
        
        # Find all cohort result Excel files
        cohort_excels = [
            p for p in exp_output_path.glob("*/*_results.xlsx")
            if "consolidated" not in p.name.lower()
        ]
        
        if not cohort_excels:
            print(f"  ⚠️  No cohort result files found")
            return
        
        # Sort by folder name for consistent ordering
        cohort_excels = sorted(cohort_excels, key=lambda p: p.parent.name)
        
        print(f"  ✓ Found {len(cohort_excels)} cohort result file(s)")
        
        # ========== OPEN FIELD CONSOLIDATION ==========
        if experiment_type == 'OF':
            print(f"  🔬 Open Field consolidation - collecting all animals...")
            
            from excel_writer_of import consolidate_openfield_results
            
            output_file = exp_output_path / f"{experiment_name}_consolidated_results.xlsx"
            
            # Convert Path objects to strings
            excel_files_str = [str(f) for f in cohort_excels]
            
            # Use the proper consolidation function
            consolidate_openfield_results(excel_files_str, str(output_file))
            
            print(f"  ✅ Consolidated Open Field Excel created: {output_file.name}")
            
            return
        
        # ========== NOR CONSOLIDATION ==========
        # Collect all data from all cohorts
        all_data = []
        
        for excel_path in cohort_excels:
            cohort_name = excel_path.parent.name
            print(f"  📋 Reading: {cohort_name}")
            
            try:
                # Read first sheet (raw data)
                df = pd.read_excel(excel_path, sheet_name=0)
                all_data.append(df)
                
            except Exception as e:
                print(f"  ⚠️  Failed to read {excel_path.name}: {e}")
                continue
        
        if not all_data:
            print(f"  ⚠️  No data collected")
            return
        
        # Combine all data
        combined_df = pd.concat(all_data, ignore_index=True)
        
        print(f"  ✓ Combined {len(combined_df)} rows from {len(all_data)} cohort(s)")
        
        # Convert numeric columns to proper types (coerce errors to NaN)
        numeric_cols = ['Total Distance (cm)', 'FO Latency (s)', 'FO Duration (s)', 'FO Frequency',
                       'NO Latency (s)', 'NO Duration (s)', 'NO Frequency']
        
        for col in numeric_cols:
            if col in combined_df.columns:
                combined_df[col] = pd.to_numeric(combined_df[col], errors='coerce')
        
        # Calculate PI columns with error handling
        def calculate_pi(row, fo_col, no_col):
            """Calculate Preference Index with error handling."""
            try:
                fo_val = row[fo_col]
                no_val = row[no_col]
                
                # Check if values are NaN
                if pd.isna(fo_val) or pd.isna(no_val):
                    return np.nan
                
                fo = float(fo_val)
                no = float(no_val)
                
                # Check for zero denominator
                denominator = fo + no
                if denominator == 0:
                    return np.nan  # Return blank
                
                pi = (no - fo) / denominator
                return pi
            except (ValueError, TypeError, ZeroDivisionError):
                return np.nan  # Return blank for errors
        
        # Add PI columns
        combined_df['PI - Latency'] = combined_df.apply(
            lambda row: calculate_pi(row, 'FO Latency (s)', 'NO Latency (s)'), axis=1
        )
        combined_df['PI - Duration'] = combined_df.apply(
            lambda row: calculate_pi(row, 'FO Duration (s)', 'NO Duration (s)'), axis=1
        )
        combined_df['PI - Frequency'] = combined_df.apply(
            lambda row: calculate_pi(row, 'FO Frequency', 'NO Frequency'), axis=1
        )
        
        # Round all numeric columns to 2 decimal places
        numeric_columns = ['Total Distance (cm)', 'FO Latency (s)', 'FO Duration (s)', 'FO Frequency',
                          'NO Latency (s)', 'NO Duration (s)', 'NO Frequency',
                          'PI - Latency', 'PI - Duration', 'PI - Frequency']
        
        for col in numeric_columns:
            if col in combined_df.columns:
                combined_df[col] = combined_df[col].round(2)
        
        # Sort by Group
        combined_df = combined_df.sort_values(by='Group', ascending=True)
        
        # Reset SN to sequential 1, 2, 3...
        combined_df['SN'] = range(1, len(combined_df) + 1)
        
        # Create Summary sheet data
        summary_data = []
        
        for group_name in sorted(combined_df['Group'].unique()):
            group_df = combined_df[combined_df['Group'] == group_name]
            
            summary_row = {
                'Group': group_name,
                'Total Distance (cm)': group_df['Total Distance (cm)'].mean(),
                'FO Latency (s)': group_df['FO Latency (s)'].mean(),
                'FO Duration (s)': group_df['FO Duration (s)'].mean(),
                'FO Frequency': group_df['FO Frequency'].mean(),
                'NO Latency (s)': group_df['NO Latency (s)'].mean(),
                'NO Duration (s)': group_df['NO Duration (s)'].mean(),
                'NO Frequency': group_df['NO Frequency'].mean(),
                # Use nanmean to exclude NaN values from PI averages
                'PI - Latency': group_df['PI - Latency'].mean(),  # pandas mean automatically excludes NaN
                'PI - Duration': group_df['PI - Duration'].mean(),
                'PI - Frequency': group_df['PI - Frequency'].mean()
            }
            summary_data.append(summary_row)
        
        summary_df = pd.DataFrame(summary_data)
        
        # Round all numeric columns to 2 decimal places
        summary_numeric_columns = ['Total Distance (cm)', 'FO Latency (s)', 'FO Duration (s)', 'FO Frequency',
                                   'NO Latency (s)', 'NO Duration (s)', 'NO Frequency',
                                   'PI - Latency', 'PI - Duration', 'PI - Frequency']
        
        for col in summary_numeric_columns:
            if col in summary_df.columns:
                summary_df[col] = summary_df[col].round(2)
        
        # Create output Excel
        output_file = exp_output_path / f"{experiment_name}_consolidated_results.xlsx"
        
        # Write to Excel with formatting
        with pd.ExcelWriter(output_file, engine='openpyxl') as writer:
            # Write All Animals sheet
            combined_df.to_excel(writer, sheet_name='All Animals', index=False)
            
            # Write Summary sheet
            summary_df.to_excel(writer, sheet_name='Summary', index=False)
            
            # Get workbook
            workbook = writer.book
            
            # Format "All Animals" sheet
            worksheet_all = writer.sheets['All Animals']
            
            # Set font to Arial 11 for all cells
            arial_font = Font(name='Arial', size=11)
            for row in worksheet_all.iter_rows():
                for cell in row:
                    cell.font = arial_font
            
            # Format header row (All Animals)
            header_fill = PatternFill(start_color="366092", end_color="366092", fill_type="solid")
            header_font = Font(name='Arial', size=11, bold=True, color="FFFFFF")
            
            for cell in worksheet_all[1]:
                cell.fill = header_fill
                cell.font = header_font
                cell.alignment = Alignment(horizontal='center', vertical='center')
            
            # Apply number format (0.00) to numeric columns (All Animals)
            numeric_col_names = ['Total Distance (cm)', 'FO Latency (s)', 'FO Duration (s)', 'FO Frequency',
                                'NO Latency (s)', 'NO Duration (s)', 'NO Frequency',
                                'PI - Latency', 'PI - Duration', 'PI - Frequency']
            
            # Get column indices for numeric columns
            header_row = [cell.value for cell in worksheet_all[1]]
            for col_name in numeric_col_names:
                if col_name in header_row:
                    col_idx = header_row.index(col_name) + 1  # 1-indexed
                    col_letter = worksheet_all.cell(row=1, column=col_idx).column_letter
                    
                    # Apply number format to all data rows (skip header)
                    for row_idx in range(2, worksheet_all.max_row + 1):
                        cell = worksheet_all[f'{col_letter}{row_idx}']
                        if cell.value is not None and not isinstance(cell.value, str):
                            cell.number_format = '0.00'
            
            # Auto-size columns (All Animals)
            for column in worksheet_all.columns:
                max_length = 0
                column_letter = column[0].column_letter
                
                for cell in column:
                    try:
                        if cell.value:
                            max_length = max(max_length, len(str(cell.value)))
                    except:
                        pass
                
                adjusted_width = min(max_length + 2, 50)
                worksheet_all.column_dimensions[column_letter].width = adjusted_width
            
            # Format "Summary" sheet
            worksheet_summary = writer.sheets['Summary']
            
            # Set font to Arial 11 for all cells
            for row in worksheet_summary.iter_rows():
                for cell in row:
                    cell.font = arial_font
            
            # Format header row (Summary)
            for cell in worksheet_summary[1]:
                cell.fill = header_fill
                cell.font = header_font
                cell.alignment = Alignment(horizontal='center', vertical='center')
            
            # Apply number format (0.00) to numeric columns (Summary)
            summary_numeric_col_names = ['Total Distance (cm)', 'FO Latency (s)', 'FO Duration (s)', 'FO Frequency',
                                        'NO Latency (s)', 'NO Duration (s)', 'NO Frequency',
                                        'PI - Latency', 'PI - Duration', 'PI - Frequency']
            
            # Get column indices for numeric columns
            summary_header_row = [cell.value for cell in worksheet_summary[1]]
            for col_name in summary_numeric_col_names:
                if col_name in summary_header_row:
                    col_idx = summary_header_row.index(col_name) + 1  # 1-indexed
                    col_letter = worksheet_summary.cell(row=1, column=col_idx).column_letter
                    
                    # Apply number format to all data rows (skip header)
                    for row_idx in range(2, worksheet_summary.max_row + 1):
                        cell = worksheet_summary[f'{col_letter}{row_idx}']
                        if cell.value is not None and not isinstance(cell.value, str):
                            cell.number_format = '0.00'
            
            # Auto-size columns (Summary)
            for column in worksheet_summary.columns:
                max_length = 0
                column_letter = column[0].column_letter
                
                for cell in column:
                    try:
                        if cell.value:
                            max_length = max(max_length, len(str(cell.value)))
                    except:
                        pass
                
                adjusted_width = min(max_length + 2, 50)
                worksheet_summary.column_dimensions[column_letter].width = adjusted_width
        
        # Count unique animals and groups
        unique_animals = combined_df['Animal'].nunique()
        unique_groups = combined_df['Group'].nunique()
        
        print(f"  ✅ Consolidated Excel created: {output_file.name}")
        print(f"     • Total animals: {unique_animals}")
        print(f"     • Total groups: {unique_groups}")
        print(f"     • Total rows: {len(combined_df)}")
        print(f"     • Sorted by Group")
        print(f"     • All values formatted to display exactly 2 decimal places (e.g., 12.00, 9.20)")
        print(f"     • PI columns calculated (blanks for errors)")
        print(f"     • Summary sheet with group averages created")