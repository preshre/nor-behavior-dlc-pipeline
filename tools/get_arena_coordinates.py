"""
Helper Script: Click to Get Arena Coordinates
Run this to click the 4 corners of your arena and get coordinates automatically
"""
import cv2
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
import json

def get_arena_coordinates_interactive(frame_path):
    """
    Interactive tool: Click 4 corners of arena to get coordinates.
    
    Instructions:
    1. Click top-left corner
    2. Click top-right corner
    3. Click bottom-left corner  
    4. Click bottom-right corner
    
    Press Enter when done.
    """
    frame = cv2.imread(frame_path)
    if frame is None:
        print(f"❌ Could not load: {frame_path}")
        return None
    
    print(f"✓ Loaded frame: {frame.shape[1]}×{frame.shape[0]} pixels")
    print(f"\n{'='*60}")
    print(f"CLICK 4 CORNERS OF ARENA:")
    print(f"{'='*60}")
    print(f"1. Click TOP-LEFT corner")
    print(f"2. Click TOP-RIGHT corner")
    print(f"3. Click BOTTOM-LEFT corner")
    print(f"4. Click BOTTOM-RIGHT corner")
    print(f"\nThen close the window or press Q")
    print(f"{'='*60}\n")
    
    # Show image with matplotlib
    fig, ax = plt.subplots(1, 1, figsize=(14, 10))
    ax.imshow(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
    ax.set_title('Click 4 corners: 1.TL, 2.TR, 3.BL, 4.BR', fontsize=16)
    ax.set_xlabel('X Position (pixels)', fontsize=12)
    ax.set_ylabel('Y Position (pixels)', fontsize=12)
    
    # Get 4 points
    print("Waiting for clicks...")
    coords = plt.ginput(4, timeout=0)
    plt.close()
    
    if len(coords) != 4:
        print(f"❌ Need exactly 4 points, got {len(coords)}")
        return None
    
    print(f"\n✓ Got 4 points!")
    for i, (x, y) in enumerate(coords, 1):
        print(f"  Point {i}: ({int(x)}, {int(y)})")
    
    # Calculate bounds
    xs = [c[0] for c in coords]
    ys = [c[1] for c in coords]
    
    arena_bounds = {
        'x_min': int(min(xs)),
        'x_max': int(max(xs)),
        'y_min': int(min(ys)),
        'y_max': int(max(ys))
    }
    
    print(f"\n{'='*60}")
    print(f"ARENA BOUNDS CALCULATED:")
    print(f"{'='*60}")
    print(f"x_min: {arena_bounds['x_min']}")
    print(f"x_max: {arena_bounds['x_max']}")
    print(f"y_min: {arena_bounds['y_min']}")
    print(f"y_max: {arena_bounds['y_max']}")
    print(f"Width:  {arena_bounds['x_max'] - arena_bounds['x_min']} pixels")
    print(f"Height: {arena_bounds['y_max'] - arena_bounds['y_min']} pixels")
    print(f"{'='*60}\n")
    
    # Visualize result
    fig, ax = plt.subplots(1, 1, figsize=(14, 10))
    ax.imshow(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
    
    # Draw arena rectangle
    arena_rect = Rectangle(
        (arena_bounds['x_min'], arena_bounds['y_min']),
        arena_bounds['x_max'] - arena_bounds['x_min'],
        arena_bounds['y_max'] - arena_bounds['y_min'],
        linewidth=4, edgecolor='blue', facecolor='none',
        linestyle='--', label='Your Arena'
    )
    ax.add_patch(arena_rect)
    
    # Mark clicked points
    for i, (x, y) in enumerate(coords, 1):
        ax.plot(x, y, 'ro', markersize=10)
        ax.text(x+20, y-20, f'{i}', fontsize=14, color='red',
                bbox=dict(boxstyle='round', facecolor='white', alpha=0.8))
    
    ax.set_title('Arena Bounds Preview - Does this look correct?', fontsize=16)
    ax.legend(fontsize=12)
    ax.set_xlabel('X Position (pixels)', fontsize=12)
    ax.set_ylabel('Y Position (pixels)', fontsize=12)
    
    plt.tight_layout()
    preview_path = 'arena_preview.png'
    plt.savefig(preview_path, dpi=150, bbox_inches='tight')
    print(f"✓ Saved preview: {preview_path}")
    plt.show()
    
    return arena_bounds

def save_arena_config(arena_bounds, output_path='arena_config.json'):
    """Save arena coordinates to JSON config file."""
    config = {
        '_comment': 'Manual arena coordinates',
        '_instructions': 'Use these coordinates in your NOR pipeline',
        'arena_bounds': arena_bounds
    }
    
    with open(output_path, 'w') as f:
        json.dump(config, f, indent=2)
    
    print(f"\n{'='*60}")
    print(f"SAVED TO: {output_path}")
    print(f"{'='*60}")
    print(f"\nFile contents:")
    print(json.dumps(config, indent=2))
    print(f"\n{'='*60}")
    print(f"NEXT STEPS:")
    print(f"{'='*60}")
    print(f"1. Copy arena_config.json to your experiment folder")
    print(f"2. OR copy the coordinates into processor.py")
    print(f"3. Run your pipeline!")
    print(f"{'='*60}\n")
    
    return config

def main():
    """Main function"""
    import sys
    
    if len(sys.argv) < 2:
        frame_path = input("Enter path to frame.png or frame_resized.png: ")
    else:
        frame_path = sys.argv[1]
    
    print(f"\n{'='*60}")
    print(f"ARENA COORDINATE HELPER")
    print(f"{'='*60}\n")
    
    # Get coordinates interactively
    arena_bounds = get_arena_coordinates_interactive(frame_path)
    
    if arena_bounds is None:
        print(f"❌ Failed to get coordinates")
        return
    
    # Ask to save
    save = input("\nSave to arena_config.json? (y/n): ")
    if save.lower() == 'y':
        save_arena_config(arena_bounds)
        print(f"\n✅ ALL DONE!")
    else:
        print(f"\nCoordinates NOT saved.")
        print(f"You can copy them manually:")
        print(f"  x_min: {arena_bounds['x_min']}")
        print(f"  x_max: {arena_bounds['x_max']}")
        print(f"  y_min: {arena_bounds['y_min']}")
        print(f"  y_max: {arena_bounds['y_max']}")

if __name__ == "__main__":
    main()
