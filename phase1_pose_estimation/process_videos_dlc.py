#!/usr/bin/env python3
"""
Open Field Video Processing and DLC Analysis Script
Handles video conversion from MPG/AVI to MP4 and DeepLabCut analysis
"""

import os
import subprocess
import glob
import sys
import argparse
from pathlib import Path
import pandas as pd
import deeplabcut

def get_frame_rate(video_path):
    """
    Get the frame rate of a video using ffprobe
    
    Args:
        video_path: Path to the video file
    
    Returns:
        Frame rate as string (e.g., "30000/1001")
    """
    cmd = [
        'ffprobe', '-v', 'error',
        '-select_streams', 'v:0',
        '-show_entries', 'stream=r_frame_rate',
        '-of', 'csv=p=0',
        video_path
    ]
    
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, check=True)
        frame_rate = result.stdout.strip()
        print(f"  Frame rate detected: {frame_rate}")
        return frame_rate
    except subprocess.CalledProcessError as e:
        print(f"  ERROR: Could not get frame rate for {video_path}")
        print(f"  Error message: {e.stderr}")
        return None

def convert_to_mp4(input_video, output_video, frame_rate):
    """
    Convert video to MP4 using ffmpeg with specified frame rate
    
    Args:
        input_video: Input video path (.mpg or .avi)
        output_video: Output video path (.mp4)
        frame_rate: Frame rate string from ffprobe
    
    Returns:
        True if successful, False otherwise
    """
    cmd = [
        'ffmpeg', '-v', 'error', '-y',
        '-fflags', '+genpts',
        '-i', input_video,
        '-map', '0:v:0', '-sn', '-dn',
        '-c:v', 'libx264',
        '-preset', 'slow',
        '-crf', '18',
        '-pix_fmt', 'yuv420p',
        '-vsync', 'cfr',
        '-r', frame_rate,
        '-movflags', '+faststart',
        '-an',
        output_video
    ]
    
    try:
        print(f"  Converting: {os.path.basename(input_video)} -> {os.path.basename(output_video)}")
        subprocess.run(cmd, check=True, capture_output=True)
        print(f"  ✓ Conversion successful")
        return True
    except subprocess.CalledProcessError as e:
        print(f"  ERROR: Conversion failed for {input_video}")
        print(f"  Error message: {e.stderr.decode()}")
        return False

def process_videos_in_cohort(cohort_path):
    """
    Find all .mpg and .avi videos in a cohort folder and convert them to .mp4
    
    Args:
        cohort_path: Path to cohort folder
    
    Returns:
        List of successfully converted .mp4 file paths
    """
    # Find both .mpg and .avi videos
    mpg_videos = glob.glob(os.path.join(cohort_path, "*.mpg"))
    avi_videos = glob.glob(os.path.join(cohort_path, "*.avi"))
    
    # Combine both lists
    all_videos = mpg_videos + avi_videos
    
    if not all_videos:
        print(f"  No .mpg or .avi videos found in {cohort_path}")
        return []
    
    print(f"\nFound {len(all_videos)} video(s) in {os.path.basename(cohort_path)}")
    print(f"  - {len(mpg_videos)} .mpg file(s)")
    print(f"  - {len(avi_videos)} .avi file(s)")
    
    converted_videos = []
    
    for input_video in sorted(all_videos):
        print(f"\nProcessing: {os.path.basename(input_video)}")
        
        # Get frame rate
        frame_rate = get_frame_rate(input_video)
        if frame_rate is None:
            continue
        
        # Define output path (replace .mpg or .avi with .mp4)
        if input_video.endswith('.mpg'):
            mp4_video = input_video.replace('.mpg', '.mp4')
        elif input_video.endswith('.avi'):
            mp4_video = input_video.replace('.avi', '.mp4')
        else:
            print(f"  WARNING: Unknown video format, skipping")
            continue
        
        # Check if already exists
        if os.path.exists(mp4_video):
            print(f"  MP4 already exists, skipping conversion")
            converted_videos.append(mp4_video)
            continue
        
        # Convert
        if convert_to_mp4(input_video, mp4_video, frame_rate):
            converted_videos.append(mp4_video)
    
    return converted_videos

def analyze_videos_with_dlc(config_path, video_list, cohort_name, create_labeled=True):
    """
    Analyze videos using DeepLabCut
    
    Args:
        config_path: Path to DLC config.yaml
        video_list: List of video paths to analyze
        cohort_name: Name of the cohort (for logging)
        create_labeled: Whether to create labeled videos
    """
    if not video_list:
        print(f"\nNo videos to analyze for {cohort_name}")
        return
    
    print(f"\n{'='*80}")
    print(f"DEEPLABCUT ANALYSIS - {cohort_name}")
    print(f"{'='*80}")
    print(f"Config file: {config_path}")
    print(f"Number of videos: {len(video_list)}")
    
    try:
        # Analyze videos
        print("\n--- Running DLC Analysis ---")
        deeplabcut.analyze_videos(
            config_path,
            video_list,
            videotype='.mp4',
            save_as_csv=True,
            destfolder=None  # Save in same folder as videos
        )
        print("✓ Video analysis complete")
        
        # Create labeled videos
        if create_labeled:
            print("\n--- Creating Labeled Videos ---")
            deeplabcut.create_labeled_video(
                config_path,
                video_list,
                videotype='.mp4',
                save_frames=False,
                destfolder=None  # Save in same folder as videos
            )
            print("✓ Labeled videos created")
        
        print(f"\n✓ DLC processing complete for {cohort_name}")
        
    except Exception as e:
        print(f"\nERROR during DLC analysis for {cohort_name}:")
        print(f"Error message: {str(e)}")
        import traceback
        traceback.print_exc()

def create_trials_frame_csv(experiment_folder, all_converted_videos):
    """
    Create Trials_Frame CSV using cv2 for video metadata
    Columns: Cohort, Video, Frame, Video_fps, Video_Duration_Sec, Total_Frames, Width, Height
    """
    import cv2
    
    print(f"\n{'='*80}")
    print("CREATING TRIALS_FRAME CSV")
    print(f"{'='*80}")
    
    all_data = []
    
    for cohort_name, video_list in all_converted_videos.items():
        if not video_list:
            continue
        
        for video_path in video_list:
            print(f"Processing: {os.path.basename(video_path)}")
            
            try:
                # Open video with OpenCV
                cap = cv2.VideoCapture(video_path)
                
                # Get video properties
                fps = cap.get(cv2.CAP_PROP_FPS)
                total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
                width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
                height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
                duration = total_frames / fps if fps > 0 else 0
                
                cap.release()
                
                video_name = os.path.basename(video_path).replace('.mp4', '')
                
                # Create frame entries
                frame_data = pd.DataFrame({
                    'Cohort': cohort_name,
                    'Video': video_name,
                    'Frame': range(total_frames),
                    'Video_fps': fps,
                    'Video_Duration_Sec': round(duration, 2),
                    'Total_Frames': total_frames,
                    'Width': width,
                    'Height': height
                })
                
                all_data.append(frame_data)
                print(f"  Added {total_frames} frames (fps={fps:.2f}, {duration:.2f}s, {width}x{height})")
                
            except Exception as e:
                print(f"  ERROR: {e}")
                continue
    
    if not all_data:
        print("\n⚠ No data found")
        return None
    
    # Concatenate all dataframes
    consolidated_df = pd.concat(all_data, ignore_index=True)
    
    # Save
    output_file = os.path.join(experiment_folder, "Trials_Frame.csv")
    consolidated_df.to_csv(output_file, index=False)
    
    print(f"\n✓ Trials_Frame.csv saved: {output_file}")
    print(f"  Total frames: {len(consolidated_df)}")
    print(f"  Total videos: {consolidated_df['Video'].nunique()}")
    
    return output_file

def main():
    parser = argparse.ArgumentParser(
        description='Process Open Field videos: convert MPG/AVI to MP4 and analyze with DeepLabCut'
    )
    parser.add_argument(
        'experiment_folder',
        type=str,
        help='Path to experiment folder (e.g., "mPFC_hSyn.TSC OF")'
    )
    parser.add_argument(
        'dlc_config',
        type=str,
        help='Path to DeepLabCut config.yaml file'
    )
    parser.add_argument(
        '--no-labeled-videos',
        action='store_true',
        help='Skip creation of labeled videos (faster)'
    )
    parser.add_argument(
        '--convert-only',
        action='store_true',
        help='Only convert videos, skip DLC analysis'
    )
    parser.add_argument(
        '--create-trials-frame',
        action='store_true',
        help='Create Trials_Frame.csv with video metadata'
    )
    
    args = parser.parse_args()
    
    # Validate paths
    if not os.path.exists(args.experiment_folder):
        print(f"ERROR: Experiment folder not found: {args.experiment_folder}")
        sys.exit(1)
    
    if not args.convert_only and not os.path.exists(args.dlc_config):
        print(f"ERROR: DLC config file not found: {args.dlc_config}")
        sys.exit(1)
    
    print("="*80)
    print("OPEN FIELD VIDEO PROCESSING AND DLC ANALYSIS")
    print("="*80)
    print(f"Experiment folder: {args.experiment_folder}")
    print(f"DLC config: {args.dlc_config}")
    print(f"Create labeled videos: {not args.no_labeled_videos}")
    print(f"Convert only: {args.convert_only}")
    print(f"Create Trials_Frame CSV: {args.create_trials_frame}")
    print("="*80)
    
    # Find cohort folders
    cohort_folders = [
        d for d in glob.glob(os.path.join(args.experiment_folder, "*"))
        if os.path.isdir(d)
    ]
    
    if not cohort_folders:
        print(f"\nERROR: No cohort folders found in {args.experiment_folder}")
        sys.exit(1)
    
    print(f"\nFound {len(cohort_folders)} cohort folder(s):")
    for cohort in cohort_folders:
        print(f"  - {os.path.basename(cohort)}")
    
    # Process each cohort
    all_converted_videos = {}
    
    for cohort_path in sorted(cohort_folders):
        cohort_name = os.path.basename(cohort_path)
        print(f"\n{'='*80}")
        print(f"PROCESSING COHORT: {cohort_name}")
        print(f"{'='*80}")
        
        # Convert videos
        converted_videos = process_videos_in_cohort(cohort_path)
        all_converted_videos[cohort_name] = converted_videos
        
        print(f"\nConversion summary for {cohort_name}:")
        print(f"  Total converted/existing: {len(converted_videos)}")
    
    # DLC Analysis
    if not args.convert_only:
        print(f"\n\n{'='*80}")
        print("STARTING DEEPLABCUT ANALYSIS")
        print(f"{'='*80}")
        
        for cohort_name, video_list in all_converted_videos.items():
            analyze_videos_with_dlc(
                args.dlc_config,
                video_list,
                cohort_name,
                create_labeled=not args.no_labeled_videos
            )
        
        # Create Trials_Frame CSV if requested
        if args.create_trials_frame:
            trials_frame_file = create_trials_frame_csv(
                args.experiment_folder,
                all_converted_videos
            )
    
    # Final summary
    print(f"\n\n{'='*80}")
    print("PROCESSING COMPLETE")
    print(f"{'='*80}")
    print(f"Total cohorts processed: {len(cohort_folders)}")
    
    for cohort_name, video_list in all_converted_videos.items():
        print(f"\n{cohort_name}:")
        print(f"  Videos processed: {len(video_list)}")
        if video_list and not args.convert_only:
            print(f"  Individual CSV files in cohort folder")
            if not args.no_labeled_videos:
                print(f"  Labeled videos in cohort folder")
    
    if not args.convert_only and args.create_trials_frame and 'trials_frame_file' in locals() and trials_frame_file:
        print(f"\n✓ Trials_Frame CSV: {trials_frame_file}")

if __name__ == "__main__":
    main()