"""
Mouse Object Interaction Analyzer
Analyzes mouse tracking data and calculates NOR metrics
"""

import os
import cv2
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Circle
from matplotlib.backends.backend_pdf import PdfPages
import openpyxl
from openpyxl import Workbook


class MouseObjectInteractionAnalyzer:
    def __init__(self, arena_bounds, arena_real_size_cm, frame_size=(1920, 1080), video_fps=25.99, video_duration=300.85, total_frames=7819):
        """
        Initialize analyzer with arena specifications
        
        Parameters:
        arena_bounds: dict with keys 'x_min', 'x_max', 'y_min', 'y_max' in pixels
        arena_real_size_cm: tuple (length_cm, width_cm) - real arena dimensions
        frame_size: tuple (width, height) of full video frame
        video_fps: frames per second for this trial
        video_duration: duration in seconds for this trial
        total_frames: total frames for this trial
        """
        self.arena_bounds = arena_bounds
        self.arena_real_size_cm = arena_real_size_cm
        self.frame_size = frame_size
        self.video_fps = video_fps
        self.video_duration = video_duration
        self.total_frames = total_frames
        
        # Calculate pixels per cm for the arena dimensions
        arena_width_pixels = arena_bounds['x_max'] - arena_bounds['x_min']
        arena_height_pixels = arena_bounds['y_max'] - arena_bounds['y_min']
        
        self.pixels_per_cm_x = arena_width_pixels / arena_real_size_cm[0]
        self.pixels_per_cm_y = arena_height_pixels / arena_real_size_cm[1]
        self.pixels_per_cm = (self.pixels_per_cm_x + self.pixels_per_cm_y) / 2
        
        print(f"Arena Specifications:")
        print(f"   • Pixel bounds: x=({arena_bounds['x_min']}-{arena_bounds['x_max']}), y=({arena_bounds['y_min']}-{arena_bounds['y_max']})")
        print(f"   • Arena size in pixels: {arena_width_pixels} x {arena_height_pixels}")
        print(f"   • Real arena size: {arena_real_size_cm[0]} x {arena_real_size_cm[1]} cm")
        print(f"   • Pixels per cm: X={self.pixels_per_cm_x:.2f}, Y={self.pixels_per_cm_y:.2f}, Average={self.pixels_per_cm:.2f}")
        print(f"   • Video specs: {video_fps:.2f} fps, {video_duration:.2f}s, {total_frames} frames")
        
        # Object detection results
        self.fo_center = None
        self.fo_boundary = None
        self.no_center = None  
        self.no_boundary = None
        self.green_object = None
        self.white_object = None
        
    def clamp_coordinates_to_arena(self, df):
        """
        Clamp nose coordinates outside arena to nearest boundary point
        
        Parameters:
        df: dataframe with nose_x, nose_y columns
        
        Returns:
        df: dataframe with clamped coordinates
        """
        print(f"Clamping coordinates to arena boundaries...")
        
        # Count how many points are outside
        outside_x = ((df['nose_x'] < self.arena_bounds['x_min']) | 
                     (df['nose_x'] > self.arena_bounds['x_max'])).sum()
        outside_y = ((df['nose_y'] < self.arena_bounds['y_min']) | 
                     (df['nose_y'] > self.arena_bounds['y_max'])).sum()
        
        print(f"   • Points outside X bounds: {outside_x}")
        print(f"   • Points outside Y bounds: {outside_y}")
        
        # Create clamped coordinates
        df_clamped = df.copy()
        
        # Clamp X coordinates
        df_clamped['nose_x'] = df_clamped['nose_x'].clip(
            lower=self.arena_bounds['x_min'], 
            upper=self.arena_bounds['x_max']
        )
        
        # Clamp Y coordinates  
        df_clamped['nose_y'] = df_clamped['nose_y'].clip(
            lower=self.arena_bounds['y_min'], 
            upper=self.arena_bounds['y_max']
        )
        
        # Count clamped points for verification
        clamped_points = ((df['nose_x'] != df_clamped['nose_x']) | 
                         (df['nose_y'] != df_clamped['nose_y'])).sum()
        
        print(f"   • Total clamped points: {clamped_points}")
        print(f"   Coordinates successfully clamped to arena boundaries")
        
        return df_clamped
        
    def detect_all_objects(self, image_path, fo_position, no_position, fo_color='green', no_color='white', debug=False, save_path=None):
        """
        Detect objects dynamically based on specified colors, then assign as FO/NO based on positions
        
        Parameters:
        -----------
        image_path : str
            Path to video frame image
        fo_position : str
            'L' for left side, 'R' for right side 
        no_position : str
            'L' for left side, 'R' for right side
        fo_color : str
            Color of familiar object: 'green', 'white', 'orange', 'blue'
        no_color : str
            Color of novel object: 'green', 'white', 'orange', 'blue'
        debug : bool
            Show detection process
        save_path : str
            Path to save object detection visualization PNG
            
        Returns:
        --------
        tuple : (fo_center, fo_boundary, no_center, no_boundary)
        """
        # Load image
        img = cv2.imread(image_path)
        if img is None:
            raise ValueError(f"Could not load image: {image_path}")
        
        # Convert to different color spaces
        hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        
        # Define arena center for position determination
        arena_center_x = (self.arena_bounds['x_min'] + self.arena_bounds['x_max']) // 2
        
        print(f"Detecting objects - FO: {fo_color} on {fo_position}, NO: {no_color} on {no_position}")
        
        # Map colors to detection functions
        detection_map = {
            'green': self._detect_green_square,
            'white': self._detect_white_circle,
            'orange': self._detect_orange_circle,
            # 'blue': self._detect_blue_object,  # Can add if needed
        }
        
        # Detect FO object
        if fo_color not in detection_map:
            raise ValueError(f"Unsupported FO color: {fo_color}. Supported: {list(detection_map.keys())}")
        
        print(f"  🔍 Detecting FO ({fo_color})...")
        fo_object = detection_map[fo_color](img, hsv) if fo_color == 'green' else detection_map[fo_color](img, hsv, gray)
        
        # Detect NO object
        if no_color not in detection_map:
            raise ValueError(f"Unsupported NO color: {no_color}. Supported: {list(detection_map.keys())}")
        
        print(f"  🔍 Detecting NO ({no_color})...")
        no_object = detection_map[no_color](img, hsv) if no_color == 'green' else detection_map[no_color](img, hsv, gray)
        
        if fo_object is None or no_object is None:
            raise ValueError(f"Could not detect both objects. FO ({fo_color}): {fo_object is not None}, NO ({no_color}): {no_object is not None}")
        
        # Print object info
        if fo_object:
            if 'area' in fo_object:
                print(f"  ✓ FO ({fo_color}): center={fo_object['center']}, area={fo_object['area']:.1f}")
            else:
                print(f"  ✓ FO ({fo_color}): center={fo_object['center']}, radius={fo_object.get('radius', 'N/A')}")
        
        if no_object:
            if 'area' in no_object:
                print(f"  ✓ NO ({no_color}): center={no_object['center']}, area={no_object['area']:.1f}")
            else:
                print(f"  ✓ NO ({no_color}): center={no_object['center']}, radius={no_object.get('radius', 'N/A')}")
        
        # Assign objects as FO/NO based on expected positions
        self._assign_objects_by_position(fo_object, no_object, fo_position, no_position, arena_center_x)
        
        # Always save visualization if save_path provided
        if save_path:
            self._visualize_object_detection(img, fo_object, no_object, fo_color, no_color, save_path)
        
        if debug:
            self._visualize_object_detection(img, fo_object, no_object, fo_color, no_color, None)
        
        return self.fo_center, self.fo_boundary, self.no_center, self.no_boundary
    
    def _detect_green_square(self, img, hsv):
        """Detect green square object with three-pass approach"""
        
        # PASS 1: Try conservative thresholds first (for normal cases)
        result = self._detect_green_square_pass(img, hsv, 
                                                 lower=[35, 50, 50],
                                                 upper=[85, 255, 255],
                                                 min_area=100,
                                                 aspect_range=(0.7, 1.3))
        
        if result is not None:
            return result
        
        # PASS 2: Fallback to tolerant thresholds (for small/distant objects)
        print("  ⚠️  Green square not found with conservative thresholds, trying tolerant...")
        result = self._detect_green_square_pass(img, hsv,
                                                 lower=[30, 30, 30],
                                                 upper=[90, 255, 255],
                                                 min_area=50,
                                                 aspect_range=(0.6, 1.4))
        
        if result is not None:
            print("  ✓ Green square found with tolerant thresholds")
            return result
        
        # PASS 3: Ultra-tolerant for extreme cases (very small, very distant)
        print("  ⚠️  Green square still not found, trying ULTRA-tolerant...")
        result = self._detect_green_square_pass(img, hsv,
                                                 lower=[15, 10, 10],  # RADICALLY WIDE - almost any greenish
                                                 upper=[110, 255, 255],  # Very wide hue range
                                                 min_area=50,  # Reject tiny fragments (was 30)
                                                 aspect_range=(0.5, 1.5))  # Square-ish
        
        if result is not None:
            print("  ✓ Green square found with ULTRA-tolerant thresholds")
            return result
        
        # PASS 4: SCAN ENTIRE ARENA FOR LARGEST GREEN BLOB
        print("  ⚠️  Green square STILL not found, trying ABSOLUTE EXTREME...")
        print("    [DEBUG] Scanning entire arena for largest green blob...")
        
        # Try multiple HSV ranges and combine
        masks = []
        
        # Range 1: Standard green
        mask1 = cv2.inRange(hsv, np.array([35, 40, 40]), np.array([85, 255, 255]))
        masks.append(mask1)
        
        # Range 2: Yellow-green
        mask2 = cv2.inRange(hsv, np.array([25, 30, 30]), np.array([60, 255, 255]))
        masks.append(mask2)
        
        # Range 3: Dark green
        mask3 = cv2.inRange(hsv, np.array([40, 50, 20]), np.array([90, 255, 200]))
        masks.append(mask3)
        
        # Combine all masks
        combined_mask = cv2.bitwise_or(masks[0], masks[1])
        combined_mask = cv2.bitwise_or(combined_mask, masks[2])
        
        # Apply VERY STRONG morphology to connect ANY fragments
        kernel_huge = np.ones((7,7), np.uint8)
        combined_mask = cv2.morphologyEx(combined_mask, cv2.MORPH_CLOSE, kernel_huge, iterations=4)
        combined_mask = cv2.morphologyEx(combined_mask, cv2.MORPH_OPEN, kernel_huge, iterations=2)
        
        # Find all contours
        contours, _ = cv2.findContours(combined_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        print(f"    [DEBUG] After strong morphology: Found {len(contours)} contours")
        
        # Filter for arena ONLY and find LARGEST
        arena_contours = []
        for idx, contour in enumerate(contours):
            x, y, w, h = cv2.boundingRect(contour)
            center_x, center_y = x + w//2, y + h//2
            
            # STRICT arena check
            if (self.arena_bounds['x_min'] <= center_x <= self.arena_bounds['x_max'] and
                self.arena_bounds['y_min'] <= center_y <= self.arena_bounds['y_max']):
                
                area = cv2.contourArea(contour)
                aspect_ratio = w / h if h > 0 else 0
                
                print(f"    [DEBUG] Arena contour {idx}: center=({center_x},{center_y}), area={area:.1f}, aspect={aspect_ratio:.2f}, bbox={w}x{h}")
                
                # Accept ANY reasonable size and shape
                if area >= 30:
                    arena_contours.append((contour, area, center_x, center_y, x, y, w, h, aspect_ratio))
        
        if arena_contours:
            # Sort by area and show top 3
            arena_contours.sort(key=lambda x: x[1], reverse=True)
            print(f"    [DEBUG] Top 3 largest blobs:")
            for i, (cont, area, cx, cy, x, y, w, h, asp) in enumerate(arena_contours[:3]):
                print(f"    [DEBUG]   #{i+1}: center=({cx},{cy}), area={area:.1f}, aspect={asp:.2f}")
            
            # Pick the LARGEST that's reasonably square
            for contour, area, center_x, center_y, x, y, w, h, aspect_ratio in arena_contours:
                if 0.4 <= aspect_ratio <= 1.6:
                    print(f"    [DEBUG] ✓ Selected: center=({center_x},{center_y}), area={area:.1f}")
                    result = {
                        'type': 'green_square',
                        'center': (int(center_x), int(center_y)),
                        'contour': contour,
                        'bbox': (int(x), int(y), int(w), int(h)),
                        'area': float(area)
                    }
                    break
            else:
                result = None
        else:
            print(f"    [DEBUG] No contours found in arena!")
            result = None
        
        if result is not None:
            print("  ✓ Green square found with ULTRA-tolerant thresholds")
        
        return result
    
    def _detect_green_square_pass(self, img, hsv, lower, upper, min_area, aspect_range):
        """Single pass of green square detection with specified thresholds"""
        lower_green = np.array(lower)
        upper_green = np.array(upper)
        
        # Create mask for green objects
        green_mask = cv2.inRange(hsv, lower_green, upper_green)
        
        # For ultra-tolerant pass, skip morphological operations to preserve small objects
        if min_area <= 25:  # Ultra-tolerant pass (Pass 3 or 4)
            print(f"    [DEBUG] Ultra-tolerant: Skipping morphology, min_area={min_area}")
            print(f"    [DEBUG] HSV range: {lower} to {upper}")
        else:
            # Apply morphological operations
            kernel = np.ones((3,3), np.uint8)
            green_mask = cv2.morphologyEx(green_mask, cv2.MORPH_OPEN, kernel)
            green_mask = cv2.morphologyEx(green_mask, cv2.MORPH_CLOSE, kernel)
        
        # Find contours
        contours, _ = cv2.findContours(green_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        if min_area <= 25:  # Debug for ultra-tolerant
            print(f"    [DEBUG] Found {len(contours)} total contours")
        
        # Filter contours in arena area and collect ALL for debugging
        arena_contours = []
        all_arena_contours_debug = []  # For debug - all contours in arena
        
        for idx, contour in enumerate(contours):
            x, y, w, h = cv2.boundingRect(contour)
            center_x, center_y = x + w//2, y + h//2
            
            # Check if center is within arena bounds
            if (self.arena_bounds['x_min'] <= center_x <= self.arena_bounds['x_max'] and
                self.arena_bounds['y_min'] <= center_y <= self.arena_bounds['y_max']):
                
                # Calculate properties
                aspect_ratio = w / h if h > 0 else 0
                area = cv2.contourArea(contour)
                
                # Store for debug
                if min_area <= 25:
                    all_arena_contours_debug.append({
                        'idx': idx,
                        'center': (center_x, center_y),
                        'area': area,
                        'aspect': aspect_ratio,
                        'bbox': (w, h)
                    })
                
                # Apply filters
                if aspect_range[0] <= aspect_ratio <= aspect_range[1] and min_area <= area <= 5000:
                    arena_contours.append((contour, area, center_x, center_y, x, y, w, h))
        
        # Enhanced debug: show top 10 largest contours in arena
        if min_area <= 25 and all_arena_contours_debug:
            sorted_debug = sorted(all_arena_contours_debug, key=lambda x: x['area'], reverse=True)[:10]
            print(f"    [DEBUG] Top 10 largest contours in arena:")
            for item in sorted_debug:
                passed = (aspect_range[0] <= item['aspect'] <= aspect_range[1] and 
                         min_area <= item['area'] <= 5000)
                status = "✓ PASS" if passed else "✗ REJECT"
                reason = ""
                if not passed:
                    if item['area'] < min_area:
                        reason = f"area {item['area']:.1f} < {min_area}"
                    elif item['area'] > 5000:
                        reason = f"area {item['area']:.1f} > 5000"
                    else:
                        reason = f"aspect {item['aspect']:.2f} not in {aspect_range}"
                
                print(f"    [DEBUG]   Contour {item['idx']}: center={item['center']}, "
                      f"area={item['area']:.1f}, aspect={item['aspect']:.2f}, "
                      f"bbox={item['bbox'][0]}x{item['bbox'][1]} - {status} {reason}")
        
        if not arena_contours:
            if min_area <= 25:
                print(f"    [DEBUG] No contours passed filters!")
            return None
        
        # Select largest valid contour
        best_contour = max(arena_contours, key=lambda x: x[1])
        contour, area, center_x, center_y, x, y, w, h = best_contour
        
        if min_area <= 25:
            print(f"    [DEBUG] Selected best: center=({center_x},{center_y}), area={area:.1f}")
        
        # Convert to Python types
        return {
            'type': 'green_square',
            'center': (int(center_x), int(center_y)),
            'contour': contour,
            'bbox': (int(x), int(y), int(w), int(h)),
            'area': float(area)
        }
    
    def _detect_orange_circle(self, img, hsv, gray):
        """Detect orange circular object - three-pass approach"""
        
        # PASS 1: Try conservative thresholds first (for normal cases)
        result = self._detect_orange_circle_pass(img, hsv, gray,
                                                 hsv_range=([10, 100, 100], [25, 255, 255]),
                                                 min_radius=8,
                                                 min_area=100,
                                                 orange_ratio_threshold=0.3,
                                                 circularity_threshold=0.6)
        
        if result is not None:
            return result
        
        # PASS 2: Fallback to tolerant thresholds (for small/distant objects)
        print("  ⚠️  Orange circle not found with conservative thresholds, trying tolerant...")
        result = self._detect_orange_circle_pass(img, hsv, gray,
                                                 hsv_range=([8, 80, 80], [28, 255, 255]),
                                                 min_radius=5,
                                                 min_area=50,
                                                 orange_ratio_threshold=0.25,
                                                 circularity_threshold=0.5)
        
        if result is not None:
            print("  ✓ Orange circle found with tolerant thresholds")
            return result
        
        # PASS 3: Ultra-tolerant for extreme cases (very small, very distant)
        print("  ⚠️  Orange circle still not found, trying ULTRA-tolerant...")
        result = self._detect_orange_circle_pass(img, hsv, gray,
                                                 hsv_range=([3, 50, 50], [32, 255, 255]),  # EXTREMELY wide (was [5,60,60]-[30,255,255])
                                                 min_radius=2,  # TINY (was 3)
                                                 min_area=15,  # VERY small (was 25)
                                                 orange_ratio_threshold=0.15,  # VERY tolerant (was 0.2)
                                                 circularity_threshold=0.3)  # VERY flexible (was 0.4)
        
        if result is not None:
            print("  ✓ Orange circle found with ULTRA-tolerant thresholds")
        
        return result
    
    def _detect_orange_circle_pass(self, img, hsv, gray, hsv_range, min_radius, 
                                   min_area, orange_ratio_threshold, circularity_threshold):
        """Single pass of orange circle detection with specified thresholds"""
        lower_orange = np.array(hsv_range[0])
        upper_orange = np.array(hsv_range[1])
        
        # Create mask for orange objects
        orange_mask = cv2.inRange(hsv, lower_orange, upper_orange)
        
        # Apply morphological operations to clean up mask
        kernel = np.ones((3, 3), np.uint8)
        orange_mask = cv2.morphologyEx(orange_mask, cv2.MORPH_OPEN, kernel)
        orange_mask = cv2.morphologyEx(orange_mask, cv2.MORPH_CLOSE, kernel)
        
        # Find contours
        contours, _ = cv2.findContours(orange_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        # Also try Hough Circle detection on orange masked area
        edges = cv2.Canny(orange_mask, 30, 80, apertureSize=3)
        circles = cv2.HoughCircles(edges, cv2.HOUGH_GRADIENT, dp=1, minDist=40,
                                  param1=20, param2=15, minRadius=min_radius, maxRadius=50)
        
        candidates = []
        
        # Method 1: Circles from Hough
        if circles is not None:
            circles = np.round(circles[0, :]).astype("int")
            for (x, y, r) in circles:
                # Check if within arena
                if (self.arena_bounds['x_min'] <= x <= self.arena_bounds['x_max'] and
                    self.arena_bounds['y_min'] <= y <= self.arena_bounds['y_max']):
                    
                    # Create circular mask and check orange pixel percentage
                    mask = np.zeros(gray.shape, dtype=np.uint8)
                    cv2.circle(mask, (x, y), r, 255, -1)
                    orange_pixels = cv2.countNonZero(cv2.bitwise_and(orange_mask, mask))
                    total_pixels = cv2.countNonZero(mask)
                    orange_ratio = orange_pixels / total_pixels if total_pixels > 0 else 0
                    
                    if orange_ratio > orange_ratio_threshold:
                        candidates.append({
                            'center': (x, y),
                            'radius': r,
                            'score': orange_ratio * (r ** 2),  # Size-weighted scoring
                            'method': 'hough'
                        })
        
        # Method 2: Contour-based detection
        for contour in contours:
            area = cv2.contourArea(contour)
            if area < min_area or area > 5000:
                continue
            
            # Get bounding circle
            (x, y), radius = cv2.minEnclosingCircle(contour)
            center = (int(x), int(y))
            radius = int(radius)
            
            # Filter by radius
            if radius < min_radius:
                continue
            
            # Check if within arena
            if not (self.arena_bounds['x_min'] <= center[0] <= self.arena_bounds['x_max'] and
                    self.arena_bounds['y_min'] <= center[1] <= self.arena_bounds['y_max']):
                continue
            
            # Check circularity
            perimeter = cv2.arcLength(contour, True)
            if perimeter == 0:
                continue
            circularity = 4 * np.pi * area / (perimeter * perimeter)
            
            if circularity > circularity_threshold:
                candidates.append({
                    'center': center,
                    'radius': radius,
                    'score': circularity * area,
                    'method': 'contour'
                })
        
        if not candidates:
            return None
        
        # Select best candidate (highest score)
        best = max(candidates, key=lambda x: x['score'])
        
        return {
            'type': 'orange_circle',
            'center': best['center'],
            'radius': best['radius'],
            'score': float(best['score']),
            'method': best['method']
        }
    
    def _detect_white_circle(self, img, hsv, gray):
        """Detect white circular object with blue pattern - three-pass approach"""
        
        # PASS 1: Try conservative thresholds first (for normal cases)
        result = self._detect_white_circle_pass(img, hsv, gray,
                                                blue_range=([100, 50, 50], [130, 255, 255]),
                                                white_threshold=180,
                                                min_radius=8,
                                                pixel_threshold=20,
                                                ratio_thresholds=(0.1, 0.3),
                                                fallback_start_radius=12)
        
        if result is not None:
            return result
        
        # PASS 2: Fallback to tolerant thresholds (for small/distant objects)
        print("  ⚠️  White circle not found with conservative thresholds, trying tolerant...")
        result = self._detect_white_circle_pass(img, hsv, gray,
                                                blue_range=([95, 40, 40], [135, 255, 255]),
                                                white_threshold=160,
                                                min_radius=5,
                                                pixel_threshold=10,
                                                ratio_thresholds=(0.08, 0.25),
                                                fallback_start_radius=8)
        
        if result is not None:
            print("  ✓ White circle found with tolerant thresholds")
            return result
        
        # PASS 3: Ultra-tolerant for extreme cases (very small, very distant)
        print("  ⚠️  White circle still not found, trying ULTRA-tolerant...")
        result = self._detect_white_circle_pass(img, hsv, gray,
                                                blue_range=([85, 25, 25], [145, 255, 255]),  # EXTREMELY wide (was [90,30,30])
                                                white_threshold=130,  # VERY low (was 140)
                                                min_radius=2,  # TINY (was 3)
                                                pixel_threshold=3,  # VERY low (was 5)
                                                ratio_thresholds=(0.03, 0.1),  # VERY tolerant (was 0.05, 0.15)
                                                fallback_start_radius=3)  # Start smaller (was 5)
        
        if result is not None:
            print("  ✓ White circle found with ULTRA-tolerant thresholds")
        
        return result
    
    def _detect_white_circle_pass(self, img, hsv, gray, blue_range, white_threshold, 
                                  min_radius, pixel_threshold, ratio_thresholds, 
                                  fallback_start_radius):
        """Single pass of white circle detection with specified thresholds"""
        # Method 1: Edge-based circle detection
        edges = cv2.Canny(gray, 30, 80, apertureSize=3)
        circles = cv2.HoughCircles(edges, cv2.HOUGH_GRADIENT, dp=1, minDist=40,
                                  param1=20, param2=15, minRadius=min_radius, maxRadius=40)
        
        arena_circles = []
        if circles is not None:
            circles = np.round(circles[0, :]).astype("int")
            for (x, y, r) in circles:
                # Filter by min radius
                if r < min_radius:
                    continue
                    
                # Check if center is within arena bounds
                if (self.arena_bounds['x_min'] <= x <= self.arena_bounds['x_max'] and
                    self.arena_bounds['y_min'] <= y <= self.arena_bounds['y_max']):
                    
                    # Validate color content
                    roi_hsv = hsv[y-r:y+r, x-r:x+r] if (y-r >= 0 and x-r >= 0 and 
                                                       y+r < hsv.shape[0] and x+r < hsv.shape[1]) else None
                    if roi_hsv is not None:
                        # Check for blue color presence
                        blue_mask = cv2.inRange(roi_hsv, np.array(blue_range[0]), np.array(blue_range[1]))
                        blue_pixels = cv2.countNonZero(blue_mask)
                        
                        # Check for white/light areas
                        roi_gray = gray[y-r:y+r, x-r:x+r]
                        white_pixels = cv2.countNonZero(cv2.threshold(roi_gray, white_threshold, 255, cv2.THRESH_BINARY)[1])
                        
                        if blue_pixels > pixel_threshold and white_pixels > pixel_threshold:
                            arena_circles.append((x, y, r, blue_pixels + white_pixels))
        
        # Method 2: Fallback search if needed
        if not arena_circles:
            # Search entire arena for circular patterns
            for test_r in range(fallback_start_radius, 35, 5):
                for test_x in range(self.arena_bounds['x_min'], self.arena_bounds['x_max'], 20):
                    for test_y in range(self.arena_bounds['y_min'], self.arena_bounds['y_max'], 20):
                        if (test_x - test_r >= 0 and test_y - test_r >= 0 and 
                            test_x + test_r < img.shape[1] and test_y + test_r < img.shape[0]):
                            
                            roi = img[test_y-test_r:test_y+test_r, test_x-test_r:test_x+test_r]
                            if roi.size == 0:
                                continue
                                
                            roi_hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)
                            
                            # Check for blue content
                            blue_mask = cv2.inRange(roi_hsv, np.array(blue_range[0]), np.array(blue_range[1]))
                            blue_ratio = cv2.countNonZero(blue_mask) / (roi.shape[0] * roi.shape[1])
                            
                            # Check for white content
                            roi_gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
                            white_mask = cv2.threshold(roi_gray, white_threshold - 10, 255, cv2.THRESH_BINARY)[1]
                            white_ratio = cv2.countNonZero(white_mask) / (roi.shape[0] * roi.shape[1])
                            
                            # Check ratio thresholds
                            if (blue_ratio > ratio_thresholds[0] and 
                                white_ratio > ratio_thresholds[0] and 
                                (blue_ratio + white_ratio) > ratio_thresholds[1]):
                                arena_circles.append((test_x, test_y, test_r, int((blue_ratio + white_ratio) * 1000)))
        
        if not arena_circles:
            return None
        
        # Select best detection
        best_circle = max(arena_circles, key=lambda c: c[3])
        center_x, center_y, radius, score = best_circle
        
        # REFINEMENT: Find the actual white blob center (more accurate than blue pattern center)
        # Extract region around detected center
        search_radius = int(radius * 1.5)  # Look slightly beyond initial radius
        x1 = max(0, center_x - search_radius)
        x2 = min(img.shape[1], center_x + search_radius)
        y1 = max(0, center_y - search_radius)
        y2 = min(img.shape[0], center_y + search_radius)
        
        roi_gray = gray[y1:y2, x1:x2]
        
        if roi_gray.size > 0:
            # Detect white blob (lower threshold to capture entire object)
            white_mask = cv2.threshold(roi_gray, white_threshold - 20, 255, cv2.THRESH_BINARY)[1]
            
            # Find contours in white mask
            contours, _ = cv2.findContours(white_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            
            if contours:
                # Find largest white contour (should be the white circle)
                largest_contour = max(contours, key=cv2.contourArea)
                
                # Calculate moments to get centroid
                M = cv2.moments(largest_contour)
                if M["m00"] > 0:
                    # Refined center based on white blob centroid
                    refined_cx = int(M["m10"] / M["m00"]) + x1
                    refined_cy = int(M["m01"] / M["m00"]) + y1
                    
                    # Use refined center if it's reasonable (within search radius of original)
                    distance = np.sqrt((refined_cx - center_x)**2 + (refined_cy - center_y)**2)
                    if distance < search_radius:
                        center_x, center_y = refined_cx, refined_cy
        
        # Convert numpy types to Python types
        return {
            'type': 'white_circle',
            'center': (int(center_x), int(center_y)),
            'radius': int(radius),
            'score': int(score)
        }
    
    def _assign_objects_by_position(self, fo_object, no_object, fo_position, no_position, arena_center_x):
        """
        Assign detected objects as FO/NO based on expected positions.
        Works with any object types now (not just green+white).
        """
        
        # Determine which side each object is on
        fo_obj_side = 'L' if fo_object['center'][0] < arena_center_x else 'R'
        no_obj_side = 'L' if no_object['center'][0] < arena_center_x else 'R'
        
        fo_obj_type = fo_object.get('type', 'unknown')
        no_obj_type = no_object.get('type', 'unknown')
        
        print(f"Object positions: {fo_obj_type} on {fo_obj_side}, {no_obj_type} on {no_obj_side}")
        print(f"Expected positions: FO on {fo_position}, NO on {no_position}")
        
        # Assign FO based on expected position
        if fo_position == fo_obj_side:
            # First object is FO
            self.fo_center = fo_object['center']
            self._create_boundary_from_object(fo_object, is_fo=True)
            print(f"{fo_obj_type} object assigned as FO")
        elif fo_position == no_obj_side:
            # Second object is FO
            self.fo_center = no_object['center']
            self._create_boundary_from_object(no_object, is_fo=True)
            print(f"{no_obj_type} object assigned as FO")
        
        # Assign NO based on expected position
        if no_position == no_obj_side:
            # Second object is NO
            self.no_center = no_object['center']
            self._create_boundary_from_object(no_object, is_fo=False)
            print(f"{no_obj_type} object assigned as NO")
        elif no_position == fo_obj_side:
            # First object is NO
            self.no_center = fo_object['center']
            self._create_boundary_from_object(fo_object, is_fo=False)
            print(f"{fo_obj_type} object assigned as NO")
    
    def _create_boundary_from_object(self, obj, is_fo):
        """
        Create boundary region from OUTER EDGE of object + 2.5cm padding.
        
        For square objects: Uses bbox outer edges + 2.5cm padding
        For circular objects: Uses radius outer edge + 2.5cm padding
        
        This creates a square interaction zone around the actual object boundary.
        """
        obj_type = obj.get('type', 'unknown')
        boundary_padding_pixels = int(2.5 * self.pixels_per_cm)  # 2.5cm padding
        
        if 'square' in obj_type:
            # Square object - use bbox outer edges + padding
            x, y, w, h = obj['bbox']
            
            boundary = {
                'x_min': x - boundary_padding_pixels,
                'x_max': x + w + boundary_padding_pixels,
                'y_min': y - boundary_padding_pixels,
                'y_max': y + h + boundary_padding_pixels
            }
            
        elif 'circle' in obj_type:
            # Circular object - use radius outer edge + padding
            center_x, center_y = obj['center']
            radius = obj.get('radius', 20)
            
            boundary = {
                'x_min': center_x - radius - boundary_padding_pixels,
                'x_max': center_x + radius + boundary_padding_pixels,
                'y_min': center_y - radius - boundary_padding_pixels,
                'y_max': center_y + radius + boundary_padding_pixels
            }
        else:
            # Fallback: use center + fixed size
            center_x, center_y = obj['center']
            boundary = {
                'x_min': center_x - boundary_padding_pixels,
                'x_max': center_x + boundary_padding_pixels,
                'y_min': center_y - boundary_padding_pixels,
                'y_max': center_y + boundary_padding_pixels
            }
        
        # Calculate boundary dimensions
        boundary_width = boundary['x_max'] - boundary['x_min']
        boundary_height = boundary['y_max'] - boundary['y_min']
        
        if is_fo:
            self.fo_boundary = boundary
            self.fo_boundary_width = boundary_width
            self.fo_boundary_height = boundary_height
            print(f"  FO boundary: {boundary_width/self.pixels_per_cm:.1f}cm x {boundary_height/self.pixels_per_cm:.1f}cm (object + 2.5cm padding)")
        else:
            self.no_boundary = boundary
            print(f"  NO boundary: {boundary_width/self.pixels_per_cm:.1f}cm x {boundary_height/self.pixels_per_cm:.1f}cm (object + 2.5cm padding)")
    
    # OLD boundary functions kept for backward compatibility but not used
    def _create_fo_boundary_from_green(self, green_object):
        """DEPRECATED: Old method that created boundaries based on object size"""
        boundary_padding_pixels = int(2.5 * self.pixels_per_cm)  # 1cm padding
        x, y, w, h = green_object['bbox']
        
        self.fo_boundary = {
            'x_min': x - boundary_padding_pixels,
            'x_max': x + w + boundary_padding_pixels,
            'y_min': y - boundary_padding_pixels,
            'y_max': y + h + boundary_padding_pixels
        }
        
        self.fo_boundary_width = self.fo_boundary['x_max'] - self.fo_boundary['x_min']
        self.fo_boundary_height = self.fo_boundary['y_max'] - self.fo_boundary['y_min']
    
    def _create_no_boundary_from_green(self, green_object):
        """DEPRECATED: Old method that created boundaries based on object size"""
        boundary_padding_pixels = int(2.5 * self.pixels_per_cm)  # 1cm padding
        x, y, w, h = green_object['bbox']
        
        self.no_boundary = {
            'x_min': x - boundary_padding_pixels,
            'x_max': x + w + boundary_padding_pixels,
            'y_min': y - boundary_padding_pixels,
            'y_max': y + h + boundary_padding_pixels
        }
    
    def _create_fo_boundary_from_circle(self, circle_object):
        """DEPRECATED: Old method that created boundaries based on object size"""
        boundary_padding_pixels = int(2.5 * self.pixels_per_cm)  # 1cm padding
        center_x, center_y = circle_object['center']
        radius = circle_object.get('radius', 20)
        
        # Create square boundary around circle
        self.fo_boundary = {
            'x_min': center_x - radius - boundary_padding_pixels,
            'x_max': center_x + radius + boundary_padding_pixels,
            'y_min': center_y - radius - boundary_padding_pixels,
            'y_max': center_y + radius + boundary_padding_pixels
        }
        
        self.fo_boundary_width = self.fo_boundary['x_max'] - self.fo_boundary['x_min']
        self.fo_boundary_height = self.fo_boundary['y_max'] - self.fo_boundary['y_min']
    
    def _create_no_boundary_from_circle(self, circle_object):
        """DEPRECATED: Old method that created boundaries based on object size"""
        boundary_padding_pixels = int(2.5 * self.pixels_per_cm)  # 1cm padding
        center_x, center_y = circle_object['center']
        radius = circle_object.get('radius', 20)
        
        # Create square boundary around circle
        self.no_boundary = {
            'x_min': center_x - radius - boundary_padding_pixels,
            'x_max': center_x + radius + boundary_padding_pixels,
            'y_min': center_y - radius - boundary_padding_pixels,
            'y_max': center_y + radius + boundary_padding_pixels
        }
    
    def _create_fo_boundary_from_white(self, white_object):
        """DEPRECATED: Old method that created boundaries based on object size"""
        boundary_padding_pixels = int(2.5 * self.pixels_per_cm)  # 1cm padding
        center_x, center_y = white_object['center']
        radius = white_object['radius']
        
        # Create square boundary around circle
        self.fo_boundary = {
            'x_min': center_x - radius - boundary_padding_pixels,
            'x_max': center_x + radius + boundary_padding_pixels,
            'y_min': center_y - radius - boundary_padding_pixels,
            'y_max': center_y + radius + boundary_padding_pixels
        }
        
        self.fo_boundary_width = self.fo_boundary['x_max'] - self.fo_boundary['x_min']
        self.fo_boundary_height = self.fo_boundary['y_max'] - self.fo_boundary['y_min']
    
    def _create_no_boundary(self):
        """DEPRECATED: Old method that matched FO boundary size"""
        if not hasattr(self, 'fo_boundary_width') or not hasattr(self, 'fo_boundary_height'):
            raise ValueError("Must create FO boundary first")
        
        half_width = self.fo_boundary_width // 2
        half_height = self.fo_boundary_height // 2
        
        no_center_x, no_center_y = self.no_center
        
        self.no_boundary = {
            'x_min': no_center_x - half_width,
            'x_max': no_center_x + half_width,
            'y_min': no_center_y - half_height,
            'y_max': no_center_y + half_height
        }
    
    def _visualize_object_detection(self, img, fo_object, no_object, fo_color='green', no_color='white', save_path=None):
        """
        Visualize object detection results
        
        Parameters:
        -----------
        img : numpy array
            Input image
        fo_object : dict
            FO object detection result
        no_object : dict
            NO object detection result
        fo_color : str
            Color name of FO object
        no_color : str
            Color name of NO object
        save_path : str, optional
            Path to save visualization PNG. If None, just displays.
        """
        fig, ax = plt.subplots(1, 1, figsize=(14, 10))
        
        result_img = img.copy()
        
        # Color mapping for drawing
        color_bgr_map = {
            'green': (0, 255, 0),
            'orange': (0, 165, 255),  # BGR format
            'white': (255, 255, 255),
            'blue': (255, 0, 0)
        }
        
        # Shape type mapping
        shape_map = {
            'green': 'Square',
            'orange': 'Circle',
            'white': 'Circle',
            'blue': 'Circle'
        }
        
        # Draw arena boundary
        cv2.rectangle(result_img, 
                     (self.arena_bounds['x_min'], self.arena_bounds['y_min']),
                     (self.arena_bounds['x_max'], self.arena_bounds['y_max']),
                     (255, 0, 0), 2)  # Blue for arena
        
        # Draw FO object
        if fo_object:
            fo_bgr = color_bgr_map.get(fo_color, (0, 255, 0))
            if 'contour' in fo_object:  # Square
                cv2.drawContours(result_img, [fo_object['contour']], -1, fo_bgr, 3)
            elif 'radius' in fo_object:  # Circle
                cv2.circle(result_img, fo_object['center'], fo_object['radius'], fo_bgr, 3)
            
            cv2.circle(result_img, fo_object['center'], 5, fo_bgr, -1)
            # Add label
            cv2.putText(result_img, fo_color.upper(), 
                       (fo_object['center'][0] - 30, fo_object['center'][1] - 20),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.7, fo_bgr, 2)
        
        # Draw NO object
        if no_object:
            no_bgr = color_bgr_map.get(no_color, (255, 255, 255))
            if 'contour' in no_object:  # Square
                cv2.drawContours(result_img, [no_object['contour']], -1, no_bgr, 3)
            elif 'radius' in no_object:  # Circle
                cv2.circle(result_img, no_object['center'], no_object['radius'], no_bgr, 3)
            
            cv2.circle(result_img, no_object['center'], 3, no_bgr, -1)
            # Add label
            cv2.putText(result_img, no_color.upper(), 
                       (no_object['center'][0] - 30, no_object['center'][1] - 30),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.7, no_bgr, 2)
        
        # Draw FO boundary (cyan)
        if self.fo_boundary:
            cv2.rectangle(result_img, 
                         (self.fo_boundary['x_min'], self.fo_boundary['y_min']),
                         (self.fo_boundary['x_max'], self.fo_boundary['y_max']),
                         (0, 255, 255), 2)
            cv2.putText(result_img, 'FO', 
                       (self.fo_boundary['x_min'] + 5, self.fo_boundary['y_min'] - 5),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)
        
        # Draw NO boundary (magenta)
        if self.no_boundary:
            cv2.rectangle(result_img, 
                         (self.no_boundary['x_min'], self.no_boundary['y_min']),
                         (self.no_boundary['x_max'], self.no_boundary['y_max']),
                         (255, 0, 255), 2)
            cv2.putText(result_img, 'NO', 
                       (self.no_boundary['x_min'] + 5, self.no_boundary['y_min'] - 5),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 0, 255), 2)
        
        ax.imshow(cv2.cvtColor(result_img, cv2.COLOR_BGR2RGB))
        
        # Dynamic title based on actual colors
        fo_shape = shape_map.get(fo_color, 'Object')
        no_shape = shape_map.get(no_color, 'Object')
        title = f'Object Detection: {fo_color.capitalize()} {fo_shape} & {no_color.capitalize()} {no_shape}'
        ax.set_title(title, fontsize=16, fontweight='bold')
        
        ax.set_xlabel('X Position (pixels)', fontsize=12)
        ax.set_ylabel('Y Position (pixels)', fontsize=12)
        
        # Add legend with dynamic colors
        from matplotlib.patches import Patch
        legend_elements = [
            Patch(facecolor=fo_color, label=f'{fo_color.capitalize()} Object'),
            Patch(facecolor=no_color if no_color != 'white' else 'lightgray', edgecolor='black', label=f'{no_color.capitalize()} Object'),
            Patch(facecolor='cyan', label='FO Boundary'),
            Patch(facecolor='magenta', label='NO Boundary'),
            Patch(facecolor='blue', label='Arena')
        ]
        ax.legend(handles=legend_elements, loc='upper right', fontsize=10)
        
        plt.tight_layout()
        
        if save_path:
            plt.savefig(save_path, dpi=150, bbox_inches='tight')
            print(f"   ✅ Object detection visualization saved: {save_path}")
            plt.close()
        else:
            plt.show()
        
        return fig
        
    def load_tracking_data(self, csv_path):
        """Load DeepLabCut tracking data"""
        df = pd.read_csv(csv_path, header=[0, 1, 2])
        
        # Find nose coordinates columns
        nose_cols = []
        for col in df.columns:
            if 'nose' in str(col[1]).lower() or 'nosepoint' in str(col[1]).lower():
                nose_cols.append(col)
        
        # Find middle_part coordinates columns
        middle_part_cols = []
        for col in df.columns:
            if 'middle_part' in str(col[1]).lower():
                middle_part_cols.append(col)
        
        if len(nose_cols) < 2:
            print("Could not auto-detect nose columns. Using first 3 columns as x, y, likelihood")
            df_clean = df.iloc[:, 1:4].copy()
            df_clean.columns = ['nose_x', 'nose_y', 'nose_likelihood']
        else:
            df_clean = pd.DataFrame({
                'nose_x': df[nose_cols[0]].values,
                'nose_y': df[nose_cols[1]].values, 
                'nose_likelihood': df[nose_cols[2]].values if len(nose_cols) > 2 else 1.0
            })
        
        # Add middle_part coordinates if available
        if len(middle_part_cols) >= 2:
            df_clean['middle_part_x'] = df[middle_part_cols[0]].values
            df_clean['middle_part_y'] = df[middle_part_cols[1]].values
            df_clean['middle_part_likelihood'] = df[middle_part_cols[2]].values if len(middle_part_cols) > 2 else 1.0
        else:
            df_clean['middle_part_x'] = df_clean['nose_x']
            df_clean['middle_part_y'] = df_clean['nose_y']
            df_clean['middle_part_likelihood'] = df_clean['nose_likelihood']
        
        print(f"Loaded tracking data: {len(df_clean)} frames")
        
        return df_clean
    
    def calculate_total_distance(self, df):
        """Calculate total distance traveled by mouse in cm"""
        x_diff = np.diff(df['middle_part_x'].values)
        y_diff = np.diff(df['middle_part_y'].values)
        frame_distances_pixels = np.sqrt(x_diff**2 + y_diff**2)
        frame_distances_cm = frame_distances_pixels / self.pixels_per_cm
        total_distance_cm = np.sum(frame_distances_cm)
        
        print(f"Distance calculation: {total_distance_cm:.2f} cm")
        
        return total_distance_cm
    
    def analyze_interactions(self, df):
        """Analyze mouse nose interactions with object boundaries"""
        if self.fo_boundary is None or self.no_boundary is None:
            raise ValueError("Must detect objects first")
        
        # Clamp coordinates to arena boundaries
        df_clamped = self.clamp_coordinates_to_arena(df)
        
        # Calculate total distance traveled
        total_distance_cm = self.calculate_total_distance(df_clamped)
        
        print(f"Analyzing ALL {len(df_clamped)} frames (NO likelihood filtering)")
        
        # Check boundary interactions for BOTH FO and NO
        fo_interactions = (
            (df_clamped['nose_x'] >= self.fo_boundary['x_min']) &
            (df_clamped['nose_x'] <= self.fo_boundary['x_max']) &
            (df_clamped['nose_y'] >= self.fo_boundary['y_min']) &
            (df_clamped['nose_y'] <= self.fo_boundary['y_max'])
        )
        
        no_interactions = (
            (df_clamped['nose_x'] >= self.no_boundary['x_min']) &
            (df_clamped['nose_x'] <= self.no_boundary['x_max']) &
            (df_clamped['nose_y'] >= self.no_boundary['y_min']) &
            (df_clamped['nose_y'] <= self.no_boundary['y_max'])
        )
        
        # Calculate latency (time to first entry)
        fo_latency_sec = None
        no_latency_sec = None
        
        fo_first_entry = np.where(fo_interactions)[0]
        if len(fo_first_entry) > 0:
            fo_latency_sec = fo_first_entry[0] / self.video_fps
        
        no_first_entry = np.where(no_interactions)[0]
        if len(no_first_entry) > 0:
            no_latency_sec = no_first_entry[0] / self.video_fps
        
        # Count entry events and get bout details
        fo_entries, fo_bouts = self._count_entry_events_with_bouts(fo_interactions)
        no_entries, no_bouts = self._count_entry_events_with_bouts(no_interactions)
        
        # Calculate statistics
        fo_frames_in_boundary = fo_interactions.sum()
        no_frames_in_boundary = no_interactions.sum()
        
        fo_time_in_boundary = fo_frames_in_boundary / self.video_fps
        no_time_in_boundary = no_frames_in_boundary / self.video_fps
        
        results = {
            'total_frames': len(df_clamped),
            'fo_entries': fo_entries,
            'no_entries': no_entries,
            'fo_frames_in_boundary': fo_frames_in_boundary,
            'no_frames_in_boundary': no_frames_in_boundary,
            'fo_time_in_boundary_sec': fo_time_in_boundary,
            'no_time_in_boundary_sec': no_time_in_boundary,
            'fo_frequency': fo_frames_in_boundary / len(df_clamped),
            'no_frequency': no_frames_in_boundary / len(df_clamped),
            'total_distance_cm': total_distance_cm,
            'fo_latency_sec': fo_latency_sec,
            'no_latency_sec': no_latency_sec,
            'fo_bouts': fo_bouts,
            'no_bouts': no_bouts
        }
        
        # Add interaction data to dataframe
        df_clamped['fo_interaction'] = fo_interactions
        df_clamped['no_interaction'] = no_interactions
        
        return results, df_clamped
    
    def _count_entry_events(self, interactions):
        """Count number of actual entry events"""
        binary = interactions.values
        transitions = np.diff(binary.astype(int))
        entries = (transitions == 1).sum()
        return entries
    
    def _count_entry_events_with_bouts(self, interactions):
        """Count number of entry events and return bout details (entry, exit, duration)"""
        binary = interactions.values
        transitions = np.diff(np.concatenate(([0], binary.astype(int), [0])))
        
        entry_indices = np.where(transitions == 1)[0]
        exit_indices = np.where(transitions == -1)[0]
        
        entries = len(entry_indices)
        
        # Create bout list with timestamps and durations
        bouts = []
        for entry_idx, exit_idx in zip(entry_indices, exit_indices):
            entry_time = entry_idx / self.video_fps
            exit_time = (exit_idx - 1) / self.video_fps  # -1 because exit is first frame outside
            duration = exit_time - entry_time
            
            bouts.append({
                'entry_timestamp': entry_time,
                'exit_timestamp': exit_time,
                'duration': duration
            })
        
        return entries, bouts
    
    def create_publication_plots(self, df, results, image_path, trial_name, output_folder):
        """Create two separate high-quality plots for publication"""
        
        # Plot 1: Clean Publication Trajectory
        # Calculate arena dimensions for proper aspect ratio
        arena_width = self.arena_bounds['x_max'] - self.arena_bounds['x_min']
        arena_height = self.arena_bounds['y_max'] - self.arena_bounds['y_min']
        aspect_ratio = arena_width / arena_height
        
        fig_height = 7
        fig_width = fig_height * aspect_ratio
        
        fig1, ax1 = plt.subplots(figsize=(fig_width, fig_height), facecolor='white')
        ax1.set_facecolor('white')
        
        # Get trajectory coordinates and normalize to arena-relative
        x_coords = df['nose_x'].values
        y_coords = df['nose_y'].values
        x_normalized = x_coords - self.arena_bounds['x_min']
        y_normalized = y_coords - self.arena_bounds['y_min']
        
        # Plot trajectory in blue
        ax1.plot(x_normalized, y_normalized, 
                color='#2563EB', alpha=0.8, linewidth=1.2,
                solid_capstyle='round', solid_joinstyle='round')
        
        # Mark start point (green circle)
        ax1.scatter(x_normalized[0], y_normalized[0], 
                   c='#22C55E', s=100, marker='o',
                   zorder=5, edgecolors='white', linewidths=2)
        
        # Mark end point (red square)
        ax1.scatter(x_normalized[-1], y_normalized[-1], 
                   c='#EF4444', s=100, marker='s',
                   zorder=5, edgecolors='white', linewidths=2)
        
        # Calculate normalized object centers and boundaries
        fo_center_normalized = (self.fo_center[0] - self.arena_bounds['x_min'], 
                                self.fo_center[1] - self.arena_bounds['y_min'])
        no_center_normalized = (self.no_center[0] - self.arena_bounds['x_min'], 
                                self.no_center[1] - self.arena_bounds['y_min'])
        
        # Calculate normalized boundary rectangles for FO and NO
        fo_boundary_normalized = {
            'x_min': self.fo_boundary['x_min'] - self.arena_bounds['x_min'],
            'x_max': self.fo_boundary['x_max'] - self.arena_bounds['x_min'],
            'y_min': self.fo_boundary['y_min'] - self.arena_bounds['y_min'],
            'y_max': self.fo_boundary['y_max'] - self.arena_bounds['y_min']
        }
        
        no_boundary_normalized = {
            'x_min': self.no_boundary['x_min'] - self.arena_bounds['x_min'],
            'x_max': self.no_boundary['x_max'] - self.arena_bounds['x_min'],
            'y_min': self.no_boundary['y_min'] - self.arena_bounds['y_min'],
            'y_max': self.no_boundary['y_max'] - self.arena_bounds['y_min']
        }
        
        # Draw dashed black boundaries around FO and NO zones
        fo_boundary_rect = Rectangle(
            (fo_boundary_normalized['x_min'], fo_boundary_normalized['y_min']),
            fo_boundary_normalized['x_max'] - fo_boundary_normalized['x_min'],
            fo_boundary_normalized['y_max'] - fo_boundary_normalized['y_min'],
            linewidth=2, edgecolor='black', facecolor='none',
            linestyle='--', alpha=0.8
        )
        ax1.add_patch(fo_boundary_rect)
        
        no_boundary_rect = Rectangle(
            (no_boundary_normalized['x_min'], no_boundary_normalized['y_min']),
            no_boundary_normalized['x_max'] - no_boundary_normalized['x_min'],
            no_boundary_normalized['y_max'] - no_boundary_normalized['y_min'],
            linewidth=2, edgecolor='black', facecolor='none',
            linestyle='--', alpha=0.8
        )
        ax1.add_patch(no_boundary_rect)
        
        # Add FO and NO text labels in BLACK (no colored borders)
        ax1.text(fo_center_normalized[0], fo_center_normalized[1], 'FO',
                fontsize=20, fontweight='bold', ha='center', va='center',
                color='black',
                bbox=dict(boxstyle='round,pad=0.5', facecolor='white', 
                         edgecolor='none', alpha=0.9))
        
        ax1.text(no_center_normalized[0], no_center_normalized[1], 'NO',
                fontsize=20, fontweight='bold', ha='center', va='center',
                color='black',
                bbox=dict(boxstyle='round,pad=0.5', facecolor='white', 
                         edgecolor='none', alpha=0.9))
        
        # Set axis limits with small padding
        padding = 10
        ax1.set_xlim(-padding, arena_width + padding)
        ax1.set_ylim(arena_height + padding, -padding)
        
        # Remove all axis elements (no ticks, labels, title)
        ax1.set_xticks([])
        ax1.set_yticks([])
        ax1.set_xlabel('')
        ax1.set_ylabel('')
        
        # Add clean black border around arena
        arena_rect = Rectangle((0, 0), arena_width, arena_height,
                               linewidth=2.7, edgecolor='black', facecolor='none')
        ax1.add_patch(arena_rect)
        
        # Remove spines
        for spine in ax1.spines.values():
            spine.set_visible(False)
        
        ax1.set_aspect('equal')
        plt.tight_layout(pad=0.5)
        
        # Save as high-quality PNG
        trajectory_png = os.path.join(output_folder, f"{trial_name}_trajectory.png")
        plt.savefig(trajectory_png, dpi=300, bbox_inches='tight', 
                    facecolor='white', edgecolor='none')
        plt.close()
        
        # Plot 2: Interaction Timeline
        fig2, (ax_fo, ax_no) = plt.subplots(2, 1, figsize=(14, 8), sharex=True)
        plt.rcParams.update({'font.size': 12})
        
        time_points = np.arange(len(df)) / self.video_fps
        
        # FO interactions timeline
        ax_fo.fill_between(time_points, 0, df['fo_interaction'].astype(int), 
                        color='green', alpha=0.7, label='FO interactions')
        ax_fo.set_ylabel('FO Interaction', fontsize=12, fontweight='bold')
        ax_fo.set_ylim(-0.05, 1.05)
        ax_fo.grid(True, alpha=0.3)
        ax_fo.legend(loc='upper right')
        ax_fo.set_title(f'{trial_name} - Object Interaction Timeline', fontsize=16, fontweight='bold')
        
        # Add stats text to FO plot
        fo_stats = f"Entries: {results['fo_entries']}, Time: {results['fo_time_in_boundary_sec']:.1f}s, Latency: {results['fo_latency_sec']:.1f}s" if results['fo_latency_sec'] else f"Entries: {results['fo_entries']}, Time: {results['fo_time_in_boundary_sec']:.1f}s, No entry"
        ax_fo.text(0.02, 0.8, fo_stats, transform=ax_fo.transAxes, 
                bbox=dict(boxstyle="round,pad=0.3", facecolor="lightgreen", alpha=0.8),
                fontsize=10)
        
        # NO interactions timeline  
        ax_no.fill_between(time_points, 0, df['no_interaction'].astype(int), 
                        color='red', alpha=0.7, label='NO interactions')
        ax_no.set_ylabel('NO Interaction', fontsize=12, fontweight='bold')
        ax_no.set_xlabel('Time (seconds)', fontsize=12, fontweight='bold')
        ax_no.set_ylim(-0.05, 1.05)
        ax_no.grid(True, alpha=0.3)
        ax_no.legend(loc='upper right')
        
        # Add stats text to NO plot
        no_stats = f"Entries: {results['no_entries']}, Time: {results['no_time_in_boundary_sec']:.1f}s, Latency: {results['no_latency_sec']:.1f}s" if results['no_latency_sec'] else f"Entries: {results['no_entries']}, Time: {results['no_time_in_boundary_sec']:.1f}s, No entry"
        ax_no.text(0.02, 0.8, no_stats, transform=ax_no.transAxes,
                bbox=dict(boxstyle="round,pad=0.3", facecolor="lightcoral", alpha=0.8),
                fontsize=10)
        
        plt.tight_layout()
        
        # Save as high-quality PNG
        timeline_png = os.path.join(output_folder, f"{trial_name}_timeline.png")
        plt.savefig(timeline_png, dpi=300, bbox_inches='tight', facecolor='white')
        plt.close()
        
        # Convert PNGs to PDFs
        trajectory_pdf = os.path.join(output_folder, f"{trial_name}_trajectory.pdf")
        timeline_pdf = os.path.join(output_folder, f"{trial_name}_timeline.pdf")
        
        # Convert trajectory PNG to PDF
        fig_traj = plt.figure(figsize=(12, 9))
        img_traj = plt.imread(trajectory_png)
        plt.imshow(img_traj)
        plt.axis('off')
        plt.tight_layout()
        with PdfPages(trajectory_pdf) as pdf:
            pdf.savefig(fig_traj, bbox_inches='tight', pad_inches=0)
        plt.close()
        
        # Convert timeline PNG to PDF  
        fig_time = plt.figure(figsize=(14, 8))
        img_time = plt.imread(timeline_png)
        plt.imshow(img_time)
        plt.axis('off')
        plt.tight_layout()
        with PdfPages(timeline_pdf) as pdf:
            pdf.savefig(fig_time, bbox_inches='tight', pad_inches=0)
        plt.close()
        
        print(f"Publication plots created: {trajectory_png}, {timeline_png}")
        print(f"PDFs created: {trajectory_pdf}, {timeline_pdf}")
        
        return trajectory_png, timeline_png, trajectory_pdf, timeline_pdf


def read_trial_info(excel_path):
    """Read trial information from Excel file"""
    df = pd.read_excel(excel_path)
    trial_info = {}
    
    for _, row in df.iterrows():
        trial_name = row.iloc[0]  # First column is trial name
        trial_info[trial_name] = {
            'fps': row.iloc[1],
            'duration': row.iloc[2], 
            'total_frames': row.iloc[3],
            'fo_position': row.iloc[4],  # L or R
            'no_position': row.iloc[5]   # L or R
        }
    
    return trial_info


def read_cohort_info(cohort_excel_path, cohort_number=15):
    """
    Read cohort information from Excel file
    
    Parameters:
    cohort_excel_path: path to cohort Excel file
    cohort_number: cohort number to extract (e.g., 15 for CT15)
    
    Returns:
    cohort_data: dict with cohort name and trial information
    """
    df = pd.read_excel(cohort_excel_path)
    
    # Find the cohort row (looking for CT{cohort_number} pattern)
    cohort_pattern = f"CT{cohort_number}"
    cohort_row = None
    cohort_name = None
    
    for idx, row in df.iterrows():
        # Check first column for cohort identifier
        if cohort_pattern in str(row.iloc[0]):
            cohort_row = idx
            cohort_name = str(row.iloc[0]).strip()
            break
    
    if cohort_row is None:
        raise ValueError(f"Cohort {cohort_pattern} not found in {cohort_excel_path}")
    
    print(f"Found cohort: {cohort_name}")
    
    # Extract all trials for this cohort
    cohort_trials = {}
    current_row = cohort_row + 1  # Start from next row after cohort header
    
    # Skip the column header row (SN, Animal, Sex, Subject ID, Group, etc.)
    current_row += 1  # THIS IS THE FIX - skip the header row
    
    while current_row < len(df):
        row = df.iloc[current_row]
        
        # Check if we've reached another cohort or end of data
        first_col = str(row.iloc[0]).strip()
        if pd.isna(row.iloc[0]) or "CT" in first_col or first_col == '':
            break
        
        # Skip if this looks like a header row
        if first_col.upper() in ['SN', 'TRIAL', 'NUMBER']:
            current_row += 1
            continue
        
        # Extract trial information
        sn = str(row.iloc[0]).strip() if not pd.isna(row.iloc[0]) else None
        animal = str(row.iloc[1]).strip() if not pd.isna(row.iloc[1]) else None
        sex = str(row.iloc[2]).strip() if not pd.isna(row.iloc[2]) else None
        subject_id = str(row.iloc[3]).strip() if not pd.isna(row.iloc[3]) else None
        group = str(row.iloc[4]).strip() if not pd.isna(row.iloc[4]) else None
        
        if sn and sn.isdigit():  # Only add if SN is a number
            cohort_trials[sn] = {
                'animal': animal,
                'sex': sex,
                'subject_id': subject_id,
                'group': group
            }
        
        current_row += 1
    
    print(f"Found {len(cohort_trials)} trials for {cohort_name}")
    
    return {
        'cohort_name': cohort_name,
        'trials': cohort_trials
    }




def create_two_sheet_excel(all_results, output_path):
    """
    Create Excel file with two sheets: Summary and Bout Details
    
    Parameters:
    all_results: list of result dictionaries
    output_path: path to save Excel file
    """
    # Create workbook
    wb = Workbook()
    
    # Remove default sheet
    if 'Sheet' in wb.sheetnames:
        wb.remove(wb['Sheet'])
    
    # ===== SHEET 1: SUMMARY =====
    ws_summary = wb.create_sheet('Summary')
    
    # Define headers for Sheet 1
    summary_headers = [
        'SN', 'Animal', 'Sex', 'Subject ID', 'Group', 'Total Distance (cm)',
        'FO Latency (s)', 'FO Duration (s)', 'FO Frequency',
        'NO Latency (s)', 'NO Duration (s)', 'NO Frequency'
    ]
    
    ws_summary.append(summary_headers)
    
    # Add data to Sheet 1
    for result in all_results:
        row = [
            result['SN'],
            result['Animal'],
            result['Sex'],
            result['Subject_ID'],
            result['Group'],
            round(result['Total_Distance_cm'], 2),
            round(result['FO_Latency_sec'], 2) if isinstance(result['FO_Latency_sec'], (int, float)) else 'No entry',
            round(result['FO_Duration_sec'], 2),
            round(result['FO_Frequency'], 4),
            round(result['NO_Latency_sec'], 2) if isinstance(result['NO_Latency_sec'], (int, float)) else 'No entry',
            round(result['NO_Duration_sec'], 2),
            round(result['NO_Frequency'], 4)
        ]
        ws_summary.append(row)
    
    # ===== SHEET 2: BOUT DETAILS =====
    ws_bouts = wb.create_sheet('Bout Details')
    
    # Find maximum number of bouts across all trials
    max_fo_bouts = max([len(result['FO_Bouts']) for result in all_results], default=0)
    max_no_bouts = max([len(result['NO_Bouts']) for result in all_results], default=0)
    
    # Build headers for Sheet 2
    bout_headers = ['SN', 'Animal', 'Sex', 'Subject ID', 'Group']
    
    # Add FO bout columns
    for i in range(1, max_fo_bouts + 1):
        bout_headers.extend([
            f'FO Entry {i} (s)',
            f'FO Exit {i} (s)',
            f'FO Bout {i} (s)'
        ])
    
    # Add NO bout columns
    for i in range(1, max_no_bouts + 1):
        bout_headers.extend([
            f'NO Entry {i} (s)',
            f'NO Exit {i} (s)',
            f'NO Bout {i} (s)'
        ])
    
    ws_bouts.append(bout_headers)
    
    # Add data to Sheet 2
    for result in all_results:
        row = [
            result['SN'],
            result['Animal'],
            result['Sex'],
            result['Subject_ID'],
            result['Group']
        ]
        
        # Add FO bout data
        for i in range(max_fo_bouts):
            if i < len(result['FO_Bouts']):
                bout = result['FO_Bouts'][i]
                row.extend([
                    round(bout['entry_timestamp'], 2),
                    round(bout['exit_timestamp'], 2),
                    round(bout['duration'], 2)
                ])
            else:
                row.extend(['', '', ''])
        
        # Add NO bout data
        for i in range(max_no_bouts):
            if i < len(result['NO_Bouts']):
                bout = result['NO_Bouts'][i]
                row.extend([
                    round(bout['entry_timestamp'], 2),
                    round(bout['exit_timestamp'], 2),
                    round(bout['duration'], 2)
                ])
            else:
                row.extend(['', '', ''])
        
        ws_bouts.append(row)
    
    # Save workbook
    wb.save(output_path)
    print(f"Two-sheet Excel file created: {output_path}")