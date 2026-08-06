"""
Open Field Analyzer
Analyzes mouse movement tracking data and calculates Open Field behavioral metrics
Uses ONLY middle_part coordinates from DLC tracking
"""

import os
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Circle, Wedge
from matplotlib.backends.backend_pdf import PdfPages
import cv2
import math


class OpenFieldAnalyzer:
    """
    Analyzes Open Field behavior from mouse tracking data.
    
    Calculates metrics across three time bins (T1: 0-5min, T2: 5-10min, T3: 10-15min):
    - Ambulatory Distance (Zone 1 center, Zone 0 periphery, Total, Center/Total ratio)
    - Speed (Zone 1, Zone 0)
    - Frequency (Zone 1 entries, Corner entries)
    - Duration (Zone 1, Zone 0, Corners)
    """
    
    # Arena specifications
    ARENA_SIZE_CM = 43.0  # 43cm × 43cm square arena
    CORNER_RADIUS_CM = 7.0  # 7cm radius for corner detection
    
    def __init__(self, arena_bounds, arena_real_size_cm, frame_size=(1920, 1080), 
                 video_fps=30.0, video_duration=900.0, total_frames=27000):
        """
        Initialize Open Field analyzer.
        
        Parameters:
        -----------
        arena_bounds : dict
            Arena boundaries with keys 'x_min', 'x_max', 'y_min', 'y_max' in pixels
        arena_real_size_cm : tuple
            Real arena dimensions (length_cm, width_cm) - should be (43, 43)
        frame_size : tuple
            (width, height) of video frame
        video_fps : float
            Frames per second
        video_duration : float
            Duration in seconds
        total_frames : int
            Total number of frames
        """
        self.arena_bounds = arena_bounds
        self.arena_real_size_cm = arena_real_size_cm
        self.frame_size = frame_size
        self.video_fps = video_fps
        self.video_duration = video_duration
        self.total_frames = total_frames
        
        # Calculate pixels per cm
        arena_width_pixels = arena_bounds['x_max'] - arena_bounds['x_min']
        arena_height_pixels = arena_bounds['y_max'] - arena_bounds['y_min']
        
        self.pixels_per_cm_x = arena_width_pixels / arena_real_size_cm[0]
        self.pixels_per_cm_y = arena_height_pixels / arena_real_size_cm[1]
        self.pixels_per_cm = (self.pixels_per_cm_x + self.pixels_per_cm_y) / 2
        
        # Calculate Zone 1 (Center) - 50% of arena side length (linear dimension)
        # Center side = 43 × 0.5 = 21.5 cm (this gives 25% of area, but 50% of linear dimension)
        self.zone1_side_cm = self.ARENA_SIZE_CM * 0.5
        
        # Arena center in pixels
        self.arena_center_x = (arena_bounds['x_min'] + arena_bounds['x_max']) / 2
        self.arena_center_y = (arena_bounds['y_min'] + arena_bounds['y_max']) / 2
        
        # Zone 1 bounds in pixels
        zone1_half_side_px = (self.zone1_side_cm / 2) * self.pixels_per_cm
        self.zone1_bounds = {
            'x_min': self.arena_center_x - zone1_half_side_px,
            'x_max': self.arena_center_x + zone1_half_side_px,
            'y_min': self.arena_center_y - zone1_half_side_px,
            'y_max': self.arena_center_y + zone1_half_side_px
        }
        
        # Corner radius in pixels
        self.corner_radius_px = self.CORNER_RADIUS_CM * self.pixels_per_cm
        
        # Define 4 corner centers
        self.corners = [
            {'x': arena_bounds['x_min'], 'y': arena_bounds['y_min'], 'name': 'top-left'},
            {'x': arena_bounds['x_max'], 'y': arena_bounds['y_min'], 'name': 'top-right'},
            {'x': arena_bounds['x_min'], 'y': arena_bounds['y_max'], 'name': 'bottom-left'},
            {'x': arena_bounds['x_max'], 'y': arena_bounds['y_max'], 'name': 'bottom-right'}
        ]
        
        print(f"\n{'='*80}")
        print(f"OPEN FIELD ANALYZER INITIALIZED")
        print(f"{'='*80}")
        print(f"Arena Specifications:")
        print(f"   • Pixel bounds: x=({arena_bounds['x_min']:.0f}-{arena_bounds['x_max']:.0f}), "
              f"y=({arena_bounds['y_min']:.0f}-{arena_bounds['y_max']:.0f})")
        print(f"   • Arena size: {arena_real_size_cm[0]}×{arena_real_size_cm[1]} cm")
        print(f"   • Zone 1 (Center): {self.zone1_side_cm:.1f}×{self.zone1_side_cm:.1f} cm")
        print(f"   • Corner radius: {self.CORNER_RADIUS_CM} cm")
        print(f"   • Pixels per cm: {self.pixels_per_cm:.2f}")
        print(f"   • Video: {video_fps:.2f} fps, {video_duration:.1f}s, {total_frames} frames")
        
        # Data storage
        self.middle_x = None
        self.middle_y = None
        self.likelihood = None
        self.zones = None  # Array storing zone for each frame
        self.results = None
    
    def load_trajectory(self, csv_path, confidence_threshold=0.9):
        """
        Load DLC tracking data and extract middle_part coordinates.
        
        Parameters:
        -----------
        csv_path : str
            Path to DLC CSV file
        confidence_threshold : float
            Minimum likelihood threshold for valid tracking
        """
        print(f"\n{'='*80}")
        print(f"LOADING TRAJECTORY DATA")
        print(f"{'='*80}")
        print(f"CSV: {os.path.basename(csv_path)}")
        
        # Read DLC CSV (has multi-level header)
        df = pd.read_csv(csv_path, header=[1, 2])
        
        # Extract middle_part coordinates
        self.middle_x = df[('middle_part', 'x')].values.astype(float)
        self.middle_y = df[('middle_part', 'y')].values.astype(float)
        self.likelihood = df[('middle_part', 'likelihood')].values.astype(float)
        
        # Filter low confidence points
        low_conf_count = (self.likelihood < confidence_threshold).sum()
        
        print(f"   • Total frames: {len(self.middle_x)}")
        print(f"   • Confidence threshold: {confidence_threshold}")
        print(f"   • Low confidence frames: {low_conf_count} ({low_conf_count/len(self.middle_x)*100:.1f}%)")
        
        # Clamp coordinates to arena
        self._clamp_to_arena()
        
        return self.middle_x, self.middle_y
    
    def _clamp_to_arena(self):
        """Clamp coordinates to arena boundaries."""
        outside_x = ((self.middle_x < self.arena_bounds['x_min']) | 
                     (self.middle_x > self.arena_bounds['x_max'])).sum()
        outside_y = ((self.middle_y < self.arena_bounds['y_min']) | 
                     (self.middle_y > self.arena_bounds['y_max'])).sum()
        
        if outside_x > 0 or outside_y > 0:
            print(f"   • Points outside arena: X={outside_x}, Y={outside_y}")
            print(f"   • Clamping to arena boundaries...")
            
            self.middle_x = np.clip(self.middle_x, 
                                   self.arena_bounds['x_min'], 
                                   self.arena_bounds['x_max'])
            self.middle_y = np.clip(self.middle_y,
                                   self.arena_bounds['y_min'],
                                   self.arena_bounds['y_max'])
    
    def _is_in_zone1(self, x, y):
        """Check if point is in Zone 1 (Center)."""
        return (self.zone1_bounds['x_min'] <= x <= self.zone1_bounds['x_max'] and
                self.zone1_bounds['y_min'] <= y <= self.zone1_bounds['y_max'])
    
    def _is_in_corners(self, x, y):
        """Check if point is in any of the 4 corners."""
        for corner in self.corners:
            dist = math.sqrt((x - corner['x'])**2 + (y - corner['y'])**2)
            if dist <= self.corner_radius_px:
                return True
        return False
    
    def classify_zones(self):
        """
        Classify each frame into zones:
        - 'zone1': Center square
        - 'zone0': Periphery (outside zone1 but inside arena)
        - 'corners': Within corner radius of any corner
        """
        print(f"\n{'='*80}")
        print(f"CLASSIFYING ZONES")
        print(f"{'='*80}")
        
        self.zones = np.empty(len(self.middle_x), dtype=object)
        
        zone1_count = 0
        zone0_count = 0
        corners_count = 0
        
        for i in range(len(self.middle_x)):
            x, y = self.middle_x[i], self.middle_y[i]
            
            # Check corners first (highest priority)
            if self._is_in_corners(x, y):
                self.zones[i] = 'corners'
                corners_count += 1
            # Then check Zone 1
            elif self._is_in_zone1(x, y):
                self.zones[i] = 'zone1'
                zone1_count += 1
            # Everything else is Zone 0
            else:
                self.zones[i] = 'zone0'
                zone0_count += 1
        
        print(f"   • Zone 1 (Center): {zone1_count} frames ({zone1_count/len(self.zones)*100:.1f}%)")
        print(f"   • Zone 0 (Periphery): {zone0_count} frames ({zone0_count/len(self.zones)*100:.1f}%)")
        print(f"   • Corners: {corners_count} frames ({corners_count/len(self.zones)*100:.1f}%)")
    
    def _get_time_bin_frames(self, time_bin):
        """
        Get frame range for time bin.
        
        Parameters:
        -----------
        time_bin : str
            'T1' (0-5min), 'T2' (5-10min), or 'T3' (10-15min)
        
        Returns:
        --------
        tuple : (start_frame, end_frame)
        """
        if time_bin == 'T1':
            start_sec, end_sec = 0, 300  # 0-5 min
        elif time_bin == 'T2':
            start_sec, end_sec = 300, 600  # 5-10 min
        elif time_bin == 'T3':
            start_sec, end_sec = 600, 900  # 10-15 min
        else:
            raise ValueError(f"Invalid time bin: {time_bin}")
        
        start_frame = int(start_sec * self.video_fps)
        end_frame = min(int(end_sec * self.video_fps), len(self.middle_x))
        
        return start_frame, end_frame
    
    def _calculate_distance(self, x, y):
        """
        Calculate total distance traveled in cm.
        
        Parameters:
        -----------
        x, y : array
            Trajectory coordinates in pixels
        
        Returns:
        --------
        float : Distance in cm
        """
        if len(x) < 2:
            return 0.0
        
        dx = np.diff(x)
        dy = np.diff(y)
        distances_px = np.sqrt(dx**2 + dy**2)
        total_distance_cm = np.sum(distances_px) / self.pixels_per_cm
        
        return total_distance_cm
    
    def _calculate_distance_in_zone(self, x, y, zones, target_zone):
        """
        Calculate distance traveled while in specific zone.
        
        Parameters:
        -----------
        x, y : array
            Trajectory coordinates
        zones : array
            Zone classification for each frame
        target_zone : str
            'zone1', 'zone0', or 'corners'
        
        Returns:
        --------
        float : Distance in cm
        """
        distance_cm = 0.0
        
        for i in range(len(x) - 1):
            # Only count movement if BOTH current and next frame are in target zone
            if zones[i] == target_zone and zones[i+1] == target_zone:
                dx = x[i+1] - x[i]
                dy = y[i+1] - y[i]
                dist_px = math.sqrt(dx**2 + dy**2)
                distance_cm += dist_px / self.pixels_per_cm
        
        return distance_cm
    
    def _calculate_time_in_zone(self, zones, target_zone):
        """
        Calculate time spent in specific zone.
        
        Parameters:
        -----------
        zones : array
            Zone classification for each frame
        target_zone : str
            'zone1', 'zone0', or 'corners'
        
        Returns:
        --------
        float : Time in seconds
        """
        frames_in_zone = (zones == target_zone).sum()
        time_sec = frames_in_zone / self.video_fps
        return time_sec
    
    def _count_entries(self, zones, target_zone):
        """
        Count number of entries into a zone.
        Entry = transition from different zone to target zone.
        
        Parameters:
        -----------
        zones : array
            Zone classification for each frame
        target_zone : str
            'zone1', 'zone0', or 'corners'
        
        Returns:
        --------
        int : Number of entries
        """
        entries = 0
        
        for i in range(1, len(zones)):
            # Entry = transition from NOT target_zone to target_zone
            if zones[i-1] != target_zone and zones[i] == target_zone:
                entries += 1
        
        return entries
    
    def calculate_metrics(self):
        """
        Calculate all Open Field metrics for T1, T2, T3 time bins.
        
        Returns:
        --------
        dict : Results with all metrics
        """
        print(f"\n{'='*80}")
        print(f"CALCULATING METRICS")
        print(f"{'='*80}")
        
        if self.zones is None:
            raise ValueError("Must run classify_zones() first")
        
        self.results = {
            'T1': {}, 'T2': {}, 'T3': {},
            'Total': {}, 'Mean': {}
        }
        
        # Calculate for each time bin
        for time_bin in ['T1', 'T2', 'T3']:
            start_frame, end_frame = self._get_time_bin_frames(time_bin)
            
            print(f"\n{time_bin} ({start_frame/self.video_fps:.0f}s - {end_frame/self.video_fps:.0f}s):")
            
            # Extract data for this time bin
            x = self.middle_x[start_frame:end_frame]
            y = self.middle_y[start_frame:end_frame]
            zones = self.zones[start_frame:end_frame]
            
            # 1. AMBULATORY DISTANCE
            dist_zone1 = self._calculate_distance_in_zone(x, y, zones, 'zone1')
            dist_zone0 = self._calculate_distance_in_zone(x, y, zones, 'zone0')
            dist_total = dist_zone1 + dist_zone0
            center_total_ratio = dist_zone1 / dist_total if dist_total > 0 else 0.0
            
            print(f"   • Distance Zone1: {dist_zone1:.2f} cm")
            print(f"   • Distance Zone0: {dist_zone0:.2f} cm")
            print(f"   • Distance Total: {dist_total:.2f} cm")
            print(f"   • Center/Total: {center_total_ratio:.4f}")
            
            # 2. SPEED (only for time spent in each zone)
            time_zone1 = self._calculate_time_in_zone(zones, 'zone1')
            time_zone0 = self._calculate_time_in_zone(zones, 'zone0')
            
            speed_zone1 = dist_zone1 / time_zone1 if time_zone1 > 0 else 0.0
            speed_zone0 = dist_zone0 / time_zone0 if time_zone0 > 0 else 0.0
            
            print(f"   • Speed Zone1: {speed_zone1:.2f} cm/s")
            print(f"   • Speed Zone0: {speed_zone0:.2f} cm/s")
            
            # 3. FREQUENCY (entry count)
            freq_zone1 = self._count_entries(zones, 'zone1')
            freq_corners = self._count_entries(zones, 'corners')
            
            print(f"   • Frequency Zone1: {freq_zone1} entries")
            print(f"   • Frequency Corners: {freq_corners} entries")
            
            # 4. DURATION
            duration_zone1 = time_zone1
            duration_zone0 = time_zone0
            duration_corners = self._calculate_time_in_zone(zones, 'corners')
            
            print(f"   • Duration Zone1: {duration_zone1:.2f} s")
            print(f"   • Duration Zone0: {duration_zone0:.2f} s")
            print(f"   • Duration Corners: {duration_corners:.2f} s")
            
            # Store results
            self.results[time_bin] = {
                'distance_zone1': dist_zone1,
                'distance_zone0': dist_zone0,
                'distance_total': dist_total,
                'center_total_ratio': center_total_ratio,
                'speed_zone1': speed_zone1,
                'speed_zone0': speed_zone0,
                'frequency_zone1': freq_zone1,
                'frequency_corners': freq_corners,
                'duration_zone1': duration_zone1,
                'duration_zone0': duration_zone0,
                'duration_corners': duration_corners
            }
        
        # Calculate Totals
        self.results['Total'] = {
            'distance_zone1': sum(self.results[tb]['distance_zone1'] for tb in ['T1', 'T2', 'T3']),
            'distance_zone0': sum(self.results[tb]['distance_zone0'] for tb in ['T1', 'T2', 'T3']),
            'distance_total': sum(self.results[tb]['distance_total'] for tb in ['T1', 'T2', 'T3']),
            'frequency_zone1': sum(self.results[tb]['frequency_zone1'] for tb in ['T1', 'T2', 'T3']),
            'frequency_corners': sum(self.results[tb]['frequency_corners'] for tb in ['T1', 'T2', 'T3']),
            'duration_zone1': sum(self.results[tb]['duration_zone1'] for tb in ['T1', 'T2', 'T3']),
            'duration_zone0': sum(self.results[tb]['duration_zone0'] for tb in ['T1', 'T2', 'T3']),
            'duration_corners': sum(self.results[tb]['duration_corners'] for tb in ['T1', 'T2', 'T3'])
        }
        
        # Calculate Mean for Center/Total ratio
        self.results['Mean'] = {
            'center_total_ratio': np.mean([self.results[tb]['center_total_ratio'] 
                                          for tb in ['T1', 'T2', 'T3']])
        }
        
        print(f"\n{'='*80}")
        print(f"✅ METRICS CALCULATION COMPLETE")
        print(f"{'='*80}")
        
        return self.results
    
    def create_visualization(self, frame_path, output_path):
        """
        Create simple trajectory visualization - just colored trajectory on arena background.
        No overlays, no zone markings, just clean trajectory.
        Saves as editable PDF (vector format).
        
        Parameters:
        -----------
        frame_path : str
            Path to frame image
        output_path : str
            Path to save visualization (will be .pdf)
        """
        print(f"\n{'='*80}")
        print(f"CREATING VISUALIZATION")
        print(f"{'='*80}")
        
        # Load frame
        frame = cv2.imread(frame_path)
        if frame is None:
            raise ValueError(f"Could not load frame: {frame_path}")
        
        # Crop frame to arena region only (with small margin)
        margin = 20  # pixels
        x_min = max(0, int(self.arena_bounds['x_min']) - margin)
        x_max = min(frame.shape[1], int(self.arena_bounds['x_max']) + margin)
        y_min = max(0, int(self.arena_bounds['y_min']) - margin)
        y_max = min(frame.shape[0], int(self.arena_bounds['y_max']) + margin)
        
        cropped_frame = frame[y_min:y_max, x_min:x_max]
        
        # Adjust coordinates relative to cropped region
        adj_x = self.middle_x - x_min
        adj_y = self.middle_y - y_min
        
        # Create figure - single panel showing trajectory
        fig, ax = plt.subplots(1, 1, figsize=(10, 10))
        
        # Show cropped arena background (white background from actual frame)
        ax.imshow(cv2.cvtColor(cropped_frame, cv2.COLOR_BGR2RGB))
        
        # Plot trajectory colored by zone - THAT'S IT! No overlays!
        zone_colors = {'zone1': 'green', 'zone0': 'blue', 'corners': 'red'}
        zone_labels = {'zone1': 'Zone1', 'zone0': 'Zone0', 'corners': 'Corners'}
        
        for zone_name, color in zone_colors.items():
            mask = self.zones == zone_name
            if mask.sum() > 0:
                ax.scatter(adj_x[mask], adj_y[mask], 
                          c=color, s=3, alpha=0.6, label=zone_labels[zone_name])
        
        # Optional: Add simple legend (can be removed if not needed)
        ax.legend(fontsize=10, loc='upper right', framealpha=0.9)
        
        ax.axis('off')  # No axes
        
        plt.tight_layout()
        
        # Save as PDF (vector format - editable in Adobe)
        pdf_path = output_path.replace('.png', '.pdf')
        plt.savefig(pdf_path, format='pdf', dpi=300, bbox_inches='tight')
        
        # Also save as PNG for quick preview
        plt.savefig(output_path, dpi=150, bbox_inches='tight')
        
        plt.close()
        
        print(f"   ✅ Trajectory PDF saved: {os.path.basename(pdf_path)}")
        print(f"   ✅ Trajectory PNG saved: {os.path.basename(output_path)}")
    
    def to_dict(self, animal_info):
        """
        Convert results to dictionary format for Excel output.
        
        Parameters:
        -----------
        animal_info : dict
            Dictionary with 'sn', 'animal', 'sex', 'subject_id', 'group'
        
        Returns:
        --------
        dict : Results formatted for Excel
        """
        if self.results is None:
            raise ValueError("Must run calculate_metrics() first")
        
        result_dict = {
            'SN': animal_info['sn'],
            'Animal': animal_info['animal'],
            'Sex': animal_info['sex'],
            'Group_ID': animal_info['group'],
            'Subject_ID': animal_info['subject_id'],
            
            # Ambulatory Distance - Zone 1
            'Distance_Zone1_T1': self.results['T1']['distance_zone1'],
            'Distance_Zone1_T2': self.results['T2']['distance_zone1'],
            'Distance_Zone1_T3': self.results['T3']['distance_zone1'],
            'Distance_Zone1_Total': self.results['Total']['distance_zone1'],
            
            # Ambulatory Distance - Zone 0
            'Distance_Zone0_T1': self.results['T1']['distance_zone0'],
            'Distance_Zone0_T2': self.results['T2']['distance_zone0'],
            'Distance_Zone0_T3': self.results['T3']['distance_zone0'],
            'Distance_Zone0_Total': self.results['Total']['distance_zone0'],
            
            # Ambulatory Distance - Total
            'Distance_Total_T1': self.results['T1']['distance_total'],
            'Distance_Total_T2': self.results['T2']['distance_total'],
            'Distance_Total_T3': self.results['T3']['distance_total'],
            'Distance_Total_Total': self.results['Total']['distance_total'],
            
            # Center/Total Distance Ratio
            'Center_Total_T1': self.results['T1']['center_total_ratio'],
            'Center_Total_T2': self.results['T2']['center_total_ratio'],
            'Center_Total_T3': self.results['T3']['center_total_ratio'],
            'Center_Total_Mean': self.results['Mean']['center_total_ratio'],
            
            # Speed - Zone 1
            'Speed_Zone1_T1': self.results['T1']['speed_zone1'],
            'Speed_Zone1_T2': self.results['T2']['speed_zone1'],
            'Speed_Zone1_T3': self.results['T3']['speed_zone1'],
            
            # Speed - Zone 0
            'Speed_Zone0_T1': self.results['T1']['speed_zone0'],
            'Speed_Zone0_T2': self.results['T2']['speed_zone0'],
            'Speed_Zone0_T3': self.results['T3']['speed_zone0'],
            
            # Frequency - Zone 1
            'Frequency_Zone1_T1': self.results['T1']['frequency_zone1'],
            'Frequency_Zone1_T2': self.results['T2']['frequency_zone1'],
            'Frequency_Zone1_T3': self.results['T3']['frequency_zone1'],
            'Frequency_Zone1_Total': self.results['Total']['frequency_zone1'],
            
            # Frequency - Corners
            'Frequency_Corners_T1': self.results['T1']['frequency_corners'],
            'Frequency_Corners_T2': self.results['T2']['frequency_corners'],
            'Frequency_Corners_T3': self.results['T3']['frequency_corners'],
            'Frequency_Corners_Total': self.results['Total']['frequency_corners'],
            
            # Duration - Zone 1
            'Duration_Zone1_T1': self.results['T1']['duration_zone1'],
            'Duration_Zone1_T2': self.results['T2']['duration_zone1'],
            'Duration_Zone1_T3': self.results['T3']['duration_zone1'],
            'Duration_Zone1_Total': self.results['Total']['duration_zone1'],
            
            # Duration - Zone 0
            'Duration_Zone0_T1': self.results['T1']['duration_zone0'],
            'Duration_Zone0_T2': self.results['T2']['duration_zone0'],
            'Duration_Zone0_T3': self.results['T3']['duration_zone0'],
            'Duration_Zone0_Total': self.results['Total']['duration_zone0'],
            
            # Duration - Corners
            'Duration_Corners_T1': self.results['T1']['duration_corners'],
            'Duration_Corners_T2': self.results['T2']['duration_corners'],
            'Duration_Corners_T3': self.results['T3']['duration_corners'],
            'Duration_Corners_Total': self.results['Total']['duration_corners']
        }
        
        return result_dict