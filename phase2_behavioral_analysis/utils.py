"""
Utility Functions
Helper functions for reading cohort and trial information from Excel files
UPDATED to properly parse object colors and handle dynamic trial counts
"""

import pandas as pd
import openpyxl
from pathlib import Path
import re


def parse_object_info_from_nor_ltm_line(nor_ltm_line):
    """
    Parse object color and shape information from NOR LTM line.
    
    Examples:
    "NOR LTM: FO = green, NO = orange" -> {'FO': 'green', 'NO': 'orange'}
    "NOR LTM: FO = green, NO = white" -> {'FO': 'green', 'NO': 'white'}
    "NOR LTM: FO = green, NO = blue" -> {'FO': 'green', 'NO': 'blue'}
    
    Returns:
    --------
    dict : {'FO': color, 'NO': color}
    """
    try:
        # Remove "NOR LTM:" prefix and split by comma
        info_part = nor_ltm_line.replace('NOR LTM:', '').strip()
        
        result = {}
        
        # Split by comma and process each part
        parts = [p.strip() for p in info_part.split(',')]
        
        for part in parts:
            if '=' in part:
                key, value = part.split('=')
                key = key.strip().upper()  # FO or NO
                value = value.strip().lower()  # color name
                
                if key in ['FO', 'NO']:
                    result[key] = value
        
        if 'FO' in result and 'NO' in result:
            return result
        else:
            raise ValueError(f"Could not find both FO and NO in: {nor_ltm_line}")
            
    except Exception as e:
        print(f"❌ Error parsing NOR LTM line: {nor_ltm_line}")
        print(f"   Error: {e}")
        return None


def find_cohort_excel(experiment_folder):
    """
    Find cohort info Excel file in experiment folder.
    
    Parameters:
    -----------
    experiment_folder : str
        Path to experiment folder
        
    Returns:
    --------
    str or None : Path to cohort Excel file
    """
    folder = Path(experiment_folder)
    
    # Look for common patterns
    patterns = [
        '*cohort*.xlsx',
        '*Cohort*.xlsx',
        '*COHORT*.xlsx',
        'PL*.xlsx',
        '*NOR*.xlsx'
    ]
    
    for pattern in patterns:
        files = list(folder.glob(pattern))
        if files:
            return str(files[0])
    
    return None


def read_cohort_info(excel_path, cohort_number):
    """
    Read cohort information from Excel file for both NOR and OF experiments.
    
    Structure expected (NOR):
    - Row N: "YYYYMMDD experiment_name CTXX NOR"
    - Row N+1: "Habituation_d1: ..."
    - Row N+2: "NOR LTM: FO = green, NO = orange"  <-- WE EXTRACT THIS
    - Row N+3: Column headers (SN, Animal, Sex, Subject ID, Group, ...)
    - Row N+4+: Trial data
    
    Structure expected (OF):
    - Row N: "YYYYMMDD experiment_name CTXX OF"
    - Row N+1: Column headers (SN, Animal, Sex, Subject ID, Group, Trial)
    - Row N+2+: Trial data
    
    Parameters:
    -----------
    excel_path : str
        Path to cohort info Excel file
    cohort_number : int
        Cohort number to extract (e.g., 1, 2, 11, 12, 13)
        
    Returns:
    --------
    dict : {
        'cohort_name': str,
        'object_info': {'FO': color, 'NO': color} or None,  # Only for NOR
        'trials': {
            sn: {
                'animal': str,
                'sex': str,
                'subject_id': str,
                'group': str,
                'nor_trial': int or None
            }
        }
    }
    """
    # Load workbook
    wb = openpyxl.load_workbook(excel_path)
    sheet_names = wb.sheetnames
    
    # Read first sheet
    df = pd.read_excel(excel_path, sheet_name=sheet_names[0], header=None)
    
    # Find cohort header row
    cohort_pattern = f"CT{cohort_number}"
    cohort_header_row = None
    cohort_name = None
    is_nor = False
    is_of = False
    
    for i in range(len(df)):
        cell_value = str(df.iloc[i, 0])
        # Check for both NOR and OF experiments
        if cohort_pattern in cell_value:
            if 'NOR' in cell_value.upper():
                cohort_header_row = i
                cohort_name = cell_value.strip()
                is_nor = True
                break
            elif 'OF' in cell_value.upper() or 'OPEN' in cell_value.upper():
                cohort_header_row = i
                cohort_name = cell_value.strip()
                is_of = True
                break
    
    if cohort_header_row is None:
        raise ValueError(f"Could not find cohort CT{cohort_number} in {excel_path}")
    
    print(f"✓ Found cohort: {cohort_name} at row {cohort_header_row}")
    
    # Extract object info from NOR LTM line (ONLY for NOR experiments)
    object_info = None
    
    if is_nor:
        # For NOR: object info is 2 rows after cohort header
        nor_ltm_row = cohort_header_row + 2
        nor_ltm_line = str(df.iloc[nor_ltm_row, 0])
        
        print(f"  NOR LTM line: {nor_ltm_line}")
        
        object_info = parse_object_info_from_nor_ltm_line(nor_ltm_line)
        
        if object_info is None:
            print(f"  ⚠️  Could not parse object info, using defaults: FO=green, NO=white")
            object_info = {'FO': 'green', 'NO': 'white'}
        else:
            print(f"  ✓ Parsed objects: FO = {object_info['FO']}, NO = {object_info['NO']}")
        
        # For NOR: data header is 3 rows after cohort header
        data_header_row = cohort_header_row + 3
    else:
        # For OF: no object info, data header is 1 row after cohort header
        print(f"  Open Field experiment - no object detection needed")
        object_info = None
        data_header_row = cohort_header_row + 1
    
    # Verify it's a header row
    row_str = ' '.join([str(x).lower() for x in df.iloc[data_header_row] if pd.notna(x)])
    if 'sn' not in row_str or 'animal' not in row_str:
        # Search for it
        for i in range(cohort_header_row + 1, min(cohort_header_row + 6, len(df))):
            row_str = ' '.join([str(x).lower() for x in df.iloc[i] if pd.notna(x)])
            if 'sn' in row_str and 'animal' in row_str:
                data_header_row = i
                break
    
    print(f"  ✓ Data header at row {data_header_row}")
    
    # Read data with proper header
    df_data = pd.read_excel(excel_path, sheet_name=sheet_names[0], header=data_header_row)
    
    # Find end of this cohort's data (next cohort or empty rows)
    end_row = None
    for i in range(1, len(df_data)):
        row = df_data.iloc[i]
        
        # Check if SN is empty/NaN
        if pd.isna(row.get('SN', None)) or str(row.get('SN', '')).strip() == '':
            # Check if this is a new cohort header
            row_str = ' '.join([str(x) for x in row if pd.notna(x)])
            if 'CT' in row_str or row_str.strip() == '':
                end_row = i
                break
    
    if end_row:
        df_data = df_data.iloc[:end_row]
    
    # Remove rows with no SN
    df_data = df_data[pd.notna(df_data['SN'])]
    df_data = df_data[df_data['SN'].astype(str).str.strip() != '']
    
    # Find the Trial column (different for NOR vs OF)
    trial_column = None
    trial_numbers = []
    
    if is_nor:
        # For NOR: Look for the NOR LTM Trial column (usually the last/second Trial column)
        trial_columns = [col for col in df_data.columns if 'trial' in str(col).lower()]
        
        if len(trial_columns) >= 2:
            trial_column = trial_columns[-1]  # Last Trial column is NOR
            print(f"  ✓ Found NOR Trial column: {trial_column}")
        elif len(trial_columns) == 1:
            trial_column = trial_columns[0]
            print(f"  ⚠️  Only one Trial column found, using: {trial_column}")
    else:
        # For OF: Look for 'Trial' column directly
        if 'Trial' in df_data.columns:
            trial_column = 'Trial'
            print(f"  ✓ Found Trial column")
        else:
            # Try case-insensitive match
            for col in df_data.columns:
                if 'trial' in str(col).lower():
                    trial_column = col
                    print(f"  ✓ Found Trial column: {trial_column}")
                    break
    
    # Extract trial numbers if trial column exists
    if trial_column:
        for _, row in df_data.iterrows():
            trial_val = row.get(trial_column, None)
            if pd.notna(trial_val):
                try:
                    trial_num = int(float(trial_val))
                    trial_numbers.append(trial_num)
                except (ValueError, TypeError):
                    continue
    
    # Build trials dictionary
    trials = {}
    
    for _, row in df_data.iterrows():
        try:
            sn = str(int(row['SN']))  # Convert to int first to remove decimals, then to string
            
            # Extract data with various possible column names
            animal = row.get('Animal', row.get('animal', ''))
            sex = row.get('Sex', row.get('sex', ''))
            subject_id = row.get('Subject ID', row.get('Subject_ID', row.get('subject_id', '')))
            group = row.get('Group', row.get('group', ''))
            
            # Get trial number for this animal
            trial_num = None
            if trial_column:
                trial_val = row.get(trial_column, None)
                if pd.notna(trial_val):
                    try:
                        trial_num = int(float(trial_val))
                    except (ValueError, TypeError):
                        pass
            
            trials[sn] = {
                'animal': str(animal) if pd.notna(animal) else '',
                'sex': str(sex) if pd.notna(sex) else '',
                'subject_id': str(subject_id) if pd.notna(subject_id) else '',
                'group': str(group) if pd.notna(group) else '',
                'nor_trial': trial_num  # Use same key for both NOR and OF for consistency
            }
        except (ValueError, KeyError) as e:
            continue
    
    print(f"  ✓ Found {len(trials)} animals")
    if trial_numbers:
        print(f"  ✓ Trials to process: {sorted(set(trial_numbers))}")
    
    return {
        'cohort_name': cohort_name,
        'object_info': object_info,  # None for OF, dict for NOR
        'trials': trials,
        'nor_trial_numbers': sorted(set(trial_numbers))  # Works for both NOR and OF
    }


def read_trial_info(excel_path, cohort_name=None):
    """
    Read trial frame information from Trials_Frame.xlsx.
    
    Structure:
    - Row N: Cohort name (e.g., "20240626 mPFC_SIStag.TSC CT11 NOR")
    - Row N+1: Headers (Video_fps, Video_Duration_Sec, Total_Frames, Width, Height, FO, NO)
    - Row N+2+: Trial data (Trial1, Trial2, ...)
    - Empty row marks end of cohort
    
    Parameters:
    -----------
    excel_path : str
        Path to Trials_Frame.xlsx
    cohort_name : str, optional
        Cohort name to filter for (e.g., "20240626 mPFC_SIStag.TSC CT11 NOR")
        If None, returns all trials from all cohorts
        
    Returns:
    --------
    dict : {
        'Trial1': {
            'fps': float,
            'duration': float,
            'total_frames': int,
            'width': int,           # NEW: DLC video width
            'height': int,          # NEW: DLC video height
            'fo_position': str ('L' or 'R'),
            'no_position': str ('L' or 'R')
        },
        ...
    }
    """
    # Read entire Excel file
    df = pd.read_excel(excel_path, header=None)
    
    # Find all cohort sections
    cohort_sections = []
    
    for i in range(len(df)):
        cell_value = str(df.iloc[i, 0])
        # Check for both NOR and OF experiments
        if 'CT' in cell_value and ('NOR' in cell_value.upper() or 'OF' in cell_value.upper() or 'OPEN' in cell_value.upper()):
            cohort_sections.append((i, cell_value.strip()))
    
    print(f"  📋 Found {len(cohort_sections)} cohort sections in Trials_Frame.xlsx")
    
    # If cohort_name provided, filter to that section
    target_section = None
    if cohort_name:
        for row_idx, section_name in cohort_sections:
            # Match by cohort number (e.g., CT11)
            cohort_match = re.search(r'CT(\d+)', cohort_name)
            section_match = re.search(r'CT(\d+)', section_name)
            
            if cohort_match and section_match:
                if cohort_match.group(1) == section_match.group(1):
                    target_section = (row_idx, section_name)
                    print(f"  ✓ Matched cohort section: {section_name}")
                    break
    
    if cohort_name and target_section is None:
        print(f"  ⚠️  Could not find matching section for {cohort_name}, using defaults")
        return {}
    
    # Parse the target section (or all if no cohort specified)
    trials = {}
    
    if target_section:
        sections_to_parse = [target_section]
    else:
        sections_to_parse = cohort_sections
    
    for start_row, section_name in sections_to_parse:
        # Header should be next row
        header_row = start_row + 1
        
        # Read from header row
        df_section = pd.read_excel(excel_path, header=header_row)
        
        # Find end of section (empty row or next cohort)
        end_idx = None
        for i in range(len(df_section)):
            if pd.isna(df_section.iloc[i, 0]) or str(df_section.iloc[i, 0]).strip() == '':
                end_idx = i
                break
            # Check if it's a new cohort header (NOR or OF)
            row_str = str(df_section.iloc[i, 0])
            if 'CT' in row_str and ('NOR' in row_str.upper() or 'OF' in row_str.upper()):
                end_idx = i
                break
        
        if end_idx:
            df_section = df_section.iloc[:end_idx]
        
        # Parse each trial
        for idx, row in df_section.iterrows():
            trial_name = str(row.iloc[0]).strip()
            
            if trial_name == 'nan' or not trial_name or trial_name.startswith('202'):
                continue
            
            try:
                # Column structure: 
                # Trial, Video_fps, Video_Duration_Sec, Total_Frames, Width, Height, [FO], [NO]
                # Note: FO and NO columns only exist for NOR experiments!
                
                fps = float(row.iloc[1]) if pd.notna(row.iloc[1]) else 30.0
                duration = float(row.iloc[2]) if pd.notna(row.iloc[2]) else 300.0
                total_frames = int(row.iloc[3]) if pd.notna(row.iloc[3]) else int(fps * duration)
                width = int(row.iloc[4]) if pd.notna(row.iloc[4]) else 1920
                height = int(row.iloc[5]) if pd.notna(row.iloc[5]) else 1080
                
                # Try to read FO/NO positions (only exist in NOR files)
                fo_pos = 'L'  # Default
                no_pos = 'R'  # Default
                
                # Check if columns 6 and 7 exist and have data (NOR only)
                if len(row) > 6 and pd.notna(row.iloc[6]):
                    try:
                        fo_pos = str(row.iloc[6]).strip().upper()[0]
                    except:
                        fo_pos = 'L'
                
                if len(row) > 7 and pd.notna(row.iloc[7]):
                    try:
                        no_pos = str(row.iloc[7]).strip().upper()[0]
                    except:
                        no_pos = 'R'
                
                trials[trial_name] = {
                    'fps': fps,
                    'duration': duration,
                    'total_frames': total_frames,
                    'width': width,
                    'height': height,
                    'fo_position': fo_pos,
                    'no_position': no_pos
                }
            except (ValueError, IndexError) as e:
                print(f"  ⚠️  Skipping trial {trial_name}: {e}")
                continue
    
    print(f"  ✓ Loaded {len(trials)} trial configurations")
    
    return trials