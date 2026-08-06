#!/usr/bin/env python3
"""
Novel Object Recognition (NOR) Analysis Pipeline
Main entry point for processing multiple experiments and cohorts

Usage:
    python main.py --input /path/to/Experiments --output /path/to/Output
    python main.py --input ./Experiments --output ./Results
"""

import argparse
import os
import sys
from pathlib import Path
from processor import ExperimentProcessor


def main():
    """Main entry point for the NOR analysis pipeline."""
    
    parser = argparse.ArgumentParser(
        description='Novel Object Recognition (NOR) Analysis Pipeline',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python main.py --input ./Experiments --output ./Results
  python main.py --input /data/experiments --output /data/output
  
Structure:
  Experiments/
  └── mPFC_SIStag.TSC_NOR/
      ├── PL_SIStag_TSC_NOR_cohorts.xlsx
      ├── Trials_Frame.xlsx
      ├── Cohort_1/
      │   ├── frame.png
      │   ├── Trial1.csv
      │   └── Trial2.csv
      └── Cohort_2/
          ├── frame.png
          └── Trial3.csv
        """
    )
    
    parser.add_argument(
        '--input', '-i',
        required=True,
        help='Input folder containing experiment folders'
    )
    
    parser.add_argument(
        '--output', '-o',
        required=True,
        help='Output folder for results'
    )
    
    parser.add_argument(
        '--experiment', '-e',
        default=None,
        help='Process only specific experiment folder (optional)'
    )
    
    parser.add_argument(
        '--debug',
        action='store_true',
        help='Enable debug mode with verbose output'
    )
    
    args = parser.parse_args()
    
    # Validate input folder
    input_path = Path(args.input)
    if not input_path.exists():
        print(f"❌ Error: Input folder does not exist: {input_path}")
        return 1
    
    if not input_path.is_dir():
        print(f"❌ Error: Input path is not a directory: {input_path}")
        return 1
    
    # Create output folder
    output_path = Path(args.output)
    output_path.mkdir(parents=True, exist_ok=True)
    
    print("=" * 80)
    print("NOVEL OBJECT RECOGNITION (NOR) ANALYSIS PIPELINE")
    print("=" * 80)
    print(f"Input folder:  {input_path.absolute()}")
    print(f"Output folder: {output_path.absolute()}")
    print("=" * 80)
    
    # Initialize processor
    processor = ExperimentProcessor(
        input_folder=str(input_path),
        output_folder=str(output_path),
        debug=args.debug
    )
    
    # Process experiments
    try:
        if args.experiment:
            # Process single experiment
            print(f"\n📁 Processing single experiment: {args.experiment}")
            success = processor.process_experiment(args.experiment)
            return 0 if success else 1
        else:
            # Process all experiments
            print(f"\n📁 Discovering experiments in: {input_path}")
            success_count = processor.process_all_experiments()
            
            print("\n" + "=" * 80)
            print("PIPELINE COMPLETE")
            print("=" * 80)
            print(f"✅ Successfully processed: {success_count} experiment(s)")
            print(f"📂 Results saved to: {output_path.absolute()}")
            
            return 0 if success_count > 0 else 1
            
    except KeyboardInterrupt:
        print("\n\n⚠️  Pipeline interrupted by user")
        return 130
    except Exception as e:
        print(f"\n❌ CRITICAL ERROR: {e}")
        if args.debug:
            import traceback
            traceback.print_exc()
        return 1
    finally:
        # Always close logging before exiting
        processor.close_logging()


if __name__ == "__main__":
    sys.exit(main())