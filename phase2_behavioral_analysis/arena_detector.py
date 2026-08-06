"""
Arena Detector - SIMPLE MARGIN-BASED APPROACH
Uses fixed margins from rim OR manual coordinates
Most reliable for consistent experimental setup
"""
import cv2
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
import os
import json

class ArenaDetector:
    """Detects arena using margin-based approach or manual coordinates."""
    
    ARENA_WIDTH_CM = 45.7
    ARENA_HEIGHT_CM = 35.0
    EXPECTED_ASPECT_RATIO = ARENA_WIDTH_CM / ARENA_HEIGHT_CM
    
    # Default margins from rim (in pixels or percentage)
    DEFAULT_MARGIN_PERCENT = 0.10  # 10% of rim size
    
    def __init__(self, frame_path, rim_bounds=None, debug=True, arena_config=None):
        self.frame_path = frame_path
        self.rim_bounds = rim_bounds
        self.debug = debug
        self.arena_config = arena_config  # Can provide manual coordinates
        self.frame = None
        self.arena_bounds = None
        self.pixels_per_cm = None
        
    def load_frame(self):
        self.frame = cv2.imread(self.frame_path)
        if self.frame is None:
            raise ValueError(f"Failed to load frame: {self.frame_path}")
        if self.debug:
            print(f"✓ Frame loaded: {self.frame.shape[1]}×{self.frame.shape[0]} pixels")
        return self.frame
    
    def detect_inner_arena(self):
        """
        Detect arena using the most reliable method available:
        1. Manual coordinates (if provided)
        2. Margin-based from rim
        3. Margin-based from full frame
        """
        if self.frame is None:
            self.load_frame()
        
        # Method 1: Manual coordinates (most reliable)
        if self.arena_config and 'arena_bounds' in self.arena_config:
            if self.debug:
                print(f"\nUsing manual arena coordinates from config...")
            
            self.arena_bounds = self.arena_config['arena_bounds']
            
            w = self.arena_bounds['x_max'] - self.arena_bounds['x_min']
            h = self.arena_bounds['y_max'] - self.arena_bounds['y_min']
            self.pixels_per_cm = ((w/self.ARENA_WIDTH_CM) + (h/self.ARENA_HEIGHT_CM)) / 2
            
            if self.debug:
                print(f"  Manual arena bounds loaded")
                print(f"  X: {self.arena_bounds['x_min']} to {self.arena_bounds['x_max']} ({w} pixels)")
                print(f"  Y: {self.arena_bounds['y_min']} to {self.arena_bounds['y_max']} ({h} pixels)")
            
            return self.arena_bounds
        
        # Method 2: Margin-based from rim (second best)
        if self.rim_bounds:
            if self.debug:
                print(f"\nCalculating arena from rim with margins...")
            
            rim_w = self.rim_bounds['x_max'] - self.rim_bounds['x_min']
            rim_h = self.rim_bounds['y_max'] - self.rim_bounds['y_min']
            
            # Calculate margins
            margin_x = int(rim_w * self.DEFAULT_MARGIN_PERCENT)
            margin_y = int(rim_h * self.DEFAULT_MARGIN_PERCENT)
            
            self.arena_bounds = {
                'x_min': self.rim_bounds['x_min'] + margin_x,
                'x_max': self.rim_bounds['x_max'] - margin_x,
                'y_min': self.rim_bounds['y_min'] + margin_y,
                'y_max': self.rim_bounds['y_max'] - margin_y
            }
            
            if self.debug:
                print(f"  Rim size: {rim_w}×{rim_h} pixels")
                print(f"  Applied margins: X={margin_x}px, Y={margin_y}px")
        
        # Method 3: Margin-based from full frame (fallback)
        else:
            if self.debug:
                print(f"\nNo rim detected, using frame margins...")
            
            h, w = self.frame.shape[:2]
            margin_x = int(w * 0.15)
            margin_y = int(h * 0.15)
            
            self.arena_bounds = {
                'x_min': margin_x,
                'x_max': w - margin_x,
                'y_min': margin_y,
                'y_max': h - margin_y
            }
        
        # Calculate scale
        w = self.arena_bounds['x_max'] - self.arena_bounds['x_min']
        h = self.arena_bounds['y_max'] - self.arena_bounds['y_min']
        self.pixels_per_cm = ((w/self.ARENA_WIDTH_CM) + (h/self.ARENA_HEIGHT_CM)) / 2
        
        if self.debug:
            print(f"\n✓ Arena bounds:")
            print(f"  X: {self.arena_bounds['x_min']} to {self.arena_bounds['x_max']} ({w} pixels)")
            print(f"  Y: {self.arena_bounds['y_min']} to {self.arena_bounds['y_max']} ({h} pixels)")
            print(f"  Size: {w/self.pixels_per_cm:.1f}×{h/self.pixels_per_cm:.1f} cm")
            print(f"  Scale: {self.pixels_per_cm:.2f} px/cm")
        
        return self.arena_bounds
    
    def detect_and_validate(self):
        self.detect_inner_arena()
        w = self.arena_bounds['x_max'] - self.arena_bounds['x_min']
        h = self.arena_bounds['y_max'] - self.arena_bounds['y_min']
        ratio = w / h
        error = abs(ratio - self.EXPECTED_ASPECT_RATIO) / self.EXPECTED_ASPECT_RATIO
        
        if self.debug:
            print(f"\n✓ Validation:")
            print(f"  Aspect ratio: {ratio:.3f} (expected: {self.EXPECTED_ASPECT_RATIO:.3f})")
            print(f"  Error: {error*100:.1f}%")
            if error > 0.25:
                print(f"  ⚠️  Warning: High aspect ratio error")
                print(f"  ⚠️  Consider providing manual arena coordinates in config")
        
        return self.arena_bounds
    
    def create_visualization(self, output_path):
        if self.frame is None or self.arena_bounds is None:
            raise ValueError("Must load frame and detect arena first")
        
        fig, ax = plt.subplots(1, 1, figsize=(16, 12))
        ax.imshow(cv2.cvtColor(self.frame, cv2.COLOR_BGR2RGB))
        
        if self.rim_bounds:
            rim = Rectangle((self.rim_bounds['x_min'], self.rim_bounds['y_min']),
                          self.rim_bounds['x_max'] - self.rim_bounds['x_min'],
                          self.rim_bounds['y_max'] - self.rim_bounds['y_min'],
                          linewidth=2, edgecolor='red', facecolor='none',
                          linestyle='-.', label='Container Rim', alpha=0.7)
            ax.add_patch(rim)
        
        arena = Rectangle((self.arena_bounds['x_min'], self.arena_bounds['y_min']),
                         self.arena_bounds['x_max'] - self.arena_bounds['x_min'],
                         self.arena_bounds['y_max'] - self.arena_bounds['y_min'],
                         linewidth=4, edgecolor='blue', facecolor='none',
                         linestyle='--', label='Arena bounds')
        ax.add_patch(arena)
        
        w = self.arena_bounds['x_max'] - self.arena_bounds['x_min']
        h = self.arena_bounds['y_max'] - self.arena_bounds['y_min']
        
        info = f"Arena: ({self.arena_bounds['x_min']}, {self.arena_bounds['y_min']}) to ({self.arena_bounds['x_max']}, {self.arena_bounds['y_max']})\n"
        info += f"Size: {w}×{h} pixels = {w/self.pixels_per_cm:.1f}×{h/self.pixels_per_cm:.1f} cm\n"
        info += f"Scale: {self.pixels_per_cm:.2f} pixels/cm"
        
        method = "Manual" if self.arena_config else ("Rim-based" if self.rim_bounds else "Frame-based")
        info += f"\nMethod: {method}"
        
        ax.text(0.02, 0.98, info, transform=ax.transAxes, fontsize=12,
                verticalalignment='top', bbox=dict(boxstyle='round', facecolor='wheat', alpha=0.8))
        
        ax.set_title('Arena Detection Results', fontsize=18, fontweight='bold')
        ax.legend(fontsize=12)
        ax.set_xlabel('X Position (pixels)', fontsize=12)
        ax.set_ylabel('Y Position (pixels)', fontsize=12)
        
        plt.tight_layout()
        plt.savefig(output_path, dpi=150, bbox_inches='tight')
        plt.close()
        
        if self.debug:
            print(f"\n✓ Visualization saved: {output_path}")
    
    @staticmethod
    def create_arena_config_template(frame_path, rim_bounds, output_path='arena_config.json'):
        """
        Helper: Create a template config file for manual arena coordinates.
        User can edit this file to provide exact arena boundaries.
        """
        if rim_bounds:
            # Suggest 10% margins
            rim_w = rim_bounds['x_max'] - rim_bounds['x_min']
            rim_h = rim_bounds['y_max'] - rim_bounds['y_min']
            margin_x = int(rim_w * 0.10)
            margin_y = int(rim_h * 0.10)
            
            suggested = {
                'x_min': rim_bounds['x_min'] + margin_x,
                'x_max': rim_bounds['x_max'] - margin_x,
                'y_min': rim_bounds['y_min'] + margin_y,
                'y_max': rim_bounds['y_max'] - margin_y
            }
        else:
            suggested = {
                'x_min': 600,
                'x_max': 1200,
                'y_min': 350,
                'y_max': 800
            }
        
        config = {
            '_comment': 'Manual arena coordinates for reliable detection',
            '_instructions': 'Edit x_min, x_max, y_min, y_max to match your arena boundary',
            'arena_bounds': suggested
        }
        
        with open(output_path, 'w') as f:
            json.dump(config, f, indent=2)
        
        print(f"✓ Created arena config template: {output_path}")
        print(f"  Edit this file to set manual arena coordinates")
        return config

def detect_arena(frame_path, rim_bounds=None, debug=True, arena_config=None):
    detector = ArenaDetector(frame_path, rim_bounds, debug, arena_config)
    detector.load_frame()
    arena_bounds = detector.detect_and_validate()
    return arena_bounds, detector.pixels_per_cm, True
