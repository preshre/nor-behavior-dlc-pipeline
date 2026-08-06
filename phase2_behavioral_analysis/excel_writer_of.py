"""
Open Field Excel Writer
Creates Excel output matching the template format exactly with proper headers and formatting
"""

import pandas as pd
import openpyxl
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter


def create_openfield_excel(results_list, output_path):
    """
    Create Open Field Excel file matching the template format.
    
    Template structure:
    Row 1: All blank/white (no formatting)
    Row 2: Blank till E, then alternating Blue/White metrics with borders
    Row 3: A-E merged blue, then white zone headers with black text and borders
    Row 4: All light gray with black text (NOT bold) with borders
    Row 5+: Data rows with no borders
    
    Parameters:
    -----------
    results_list : list of dict
        List of result dictionaries from OpenFieldAnalyzer
    output_path : str
        Path to save Excel file
    """
    
    # Create workbook
    wb = Workbook()
    ws = wb.active
    ws.title = 'Open Field Results'
    
    # Define colors
    blue_fill = PatternFill(start_color="0B5394", end_color="0B5394", fill_type="solid")
    white_fill = PatternFill(start_color="FFFFFF", end_color="FFFFFF", fill_type="solid")
    gray_fill = PatternFill(start_color="D9D9D9", end_color="D9D9D9", fill_type="solid")
    
    # Define fonts
    white_text_bold = Font(name='Arial', size=11, bold=True, color="FFFFFF")
    black_text_bold = Font(name='Arial', size=11, bold=True, color="000000")
    black_text_normal = Font(name='Arial', size=11, bold=False, color="000000")
    
    # Define alignment
    center_alignment = Alignment(horizontal='center', vertical='center')
    left_alignment = Alignment(horizontal='left', vertical='center')
    
    # Define borders
    thin_border = Border(
        left=Side(style='thin'),
        right=Side(style='thin'),
        top=Side(style='thin'),
        bottom=Side(style='thin')
    )
    
    # ========== ROW 1: All Blank/White ==========
    for col in range(1, 48):
        ws.cell(row=1, column=col).value = None
    
    # ========== ROW 2: Main Category Headers (Alternating Blue/White) ==========
    # Columns A-E (1-5): Blank with borders
    for col in range(1, 6):
        cell = ws.cell(row=2, column=col)
        cell.value = None
        cell.border = thin_border
    
    # Ambulatory Distance - BLUE (F2:U2, cols 6-21)
    ws.merge_cells('F2:U2')
    ws['F2'] = 'Ambulatory Distance'
    ws['F2'].font = white_text_bold
    ws['F2'].fill = blue_fill
    ws['F2'].alignment = center_alignment
    ws['F2'].border = thin_border
    # Apply border to all cells in merged range
    for col in range(6, 22):
        ws.cell(row=2, column=col).border = thin_border
    
    # Speed - WHITE (V2:AA2, cols 22-27)
    ws.merge_cells('V2:AA2')
    ws['V2'] = 'Speed'
    ws['V2'].font = black_text_bold
    ws['V2'].fill = white_fill
    ws['V2'].alignment = center_alignment
    ws['V2'].border = thin_border
    for col in range(22, 28):
        ws.cell(row=2, column=col).border = thin_border
    
    # Frequency - BLUE (AB2:AI2, cols 28-35)
    ws.merge_cells('AB2:AI2')
    ws['AB2'] = 'Frequency'
    ws['AB2'].font = white_text_bold
    ws['AB2'].fill = blue_fill
    ws['AB2'].alignment = center_alignment
    ws['AB2'].border = thin_border
    for col in range(28, 36):
        ws.cell(row=2, column=col).border = thin_border
    
    # Duration - WHITE (AJ2:AU2, cols 36-47)
    ws.merge_cells('AJ2:AU2')
    ws['AJ2'] = 'Duration'
    ws['AJ2'].font = black_text_bold
    ws['AJ2'].fill = white_fill
    ws['AJ2'].alignment = center_alignment
    ws['AJ2'].border = thin_border
    for col in range(36, 48):
        ws.cell(row=2, column=col).border = thin_border
    
    # ========== ROW 3: Sub-Category Headers (Zone Headers) ==========
    # A3:E3 - Merged, Blue with white text
    ws.merge_cells('A3:E3')
    ws['A3'].fill = blue_fill
    ws['A3'].font = white_text_bold
    ws['A3'].border = thin_border
    # Apply border to merged cells
    for col in range(1, 6):
        ws.cell(row=3, column=col).border = thin_border
    
    # Ambulatory Distance sub-headers - WHITE with BLACK text
    ws.merge_cells('F3:I3')
    ws['F3'] = 'Zone 1 (Center)'
    ws['F3'].font = black_text_bold
    ws['F3'].fill = white_fill
    ws['F3'].alignment = left_alignment
    ws['F3'].border = thin_border
    for col in range(6, 10):
        ws.cell(row=3, column=col).border = thin_border
    
    ws.merge_cells('J3:M3')
    ws['J3'] = 'Zone 0 (Periphery)'
    ws['J3'].font = black_text_bold
    ws['J3'].fill = white_fill
    ws['J3'].alignment = left_alignment
    ws['J3'].border = thin_border
    for col in range(10, 14):
        ws.cell(row=3, column=col).border = thin_border
    
    ws.merge_cells('N3:Q3')
    ws['N3'] = 'Total Zone (0 + 1)'
    ws['N3'].font = black_text_bold
    ws['N3'].fill = white_fill
    ws['N3'].alignment = left_alignment
    ws['N3'].border = thin_border
    for col in range(14, 18):
        ws.cell(row=3, column=col).border = thin_border
    
    ws.merge_cells('R3:U3')
    ws['R3'] = 'Center/ Total Distance'
    ws['R3'].font = black_text_bold
    ws['R3'].fill = white_fill
    ws['R3'].alignment = left_alignment
    ws['R3'].border = thin_border
    for col in range(18, 22):
        ws.cell(row=3, column=col).border = thin_border
    
    # Speed sub-headers - WHITE with BLACK text
    ws.merge_cells('V3:X3')
    ws['V3'] = 'Zone1 (Center)'
    ws['V3'].font = black_text_bold
    ws['V3'].fill = white_fill
    ws['V3'].alignment = left_alignment
    ws['V3'].border = thin_border
    for col in range(22, 25):
        ws.cell(row=3, column=col).border = thin_border
    
    ws.merge_cells('Y3:AA3')
    ws['Y3'] = 'Zone 0 (Periphery)'
    ws['Y3'].font = black_text_bold
    ws['Y3'].fill = white_fill
    ws['Y3'].alignment = left_alignment
    ws['Y3'].border = thin_border
    for col in range(25, 28):
        ws.cell(row=3, column=col).border = thin_border
    
    # Frequency sub-headers - WHITE with BLACK text
    ws.merge_cells('AB3:AE3')
    ws['AB3'] = 'Zone 1 (Center)'
    ws['AB3'].font = black_text_bold
    ws['AB3'].fill = white_fill
    ws['AB3'].alignment = left_alignment
    ws['AB3'].border = thin_border
    for col in range(28, 32):
        ws.cell(row=3, column=col).border = thin_border
    
    ws.merge_cells('AF3:AI3')
    ws['AF3'] = 'Corners'
    ws['AF3'].font = black_text_bold
    ws['AF3'].fill = white_fill
    ws['AF3'].alignment = left_alignment
    ws['AF3'].border = thin_border
    for col in range(32, 36):
        ws.cell(row=3, column=col).border = thin_border
    
    # Duration sub-headers - WHITE with BLACK text
    ws.merge_cells('AJ3:AM3')
    ws['AJ3'] = 'Zone 1 (Center)'
    ws['AJ3'].font = black_text_bold
    ws['AJ3'].fill = white_fill
    ws['AJ3'].alignment = left_alignment
    ws['AJ3'].border = thin_border
    for col in range(36, 40):
        ws.cell(row=3, column=col).border = thin_border
    
    ws.merge_cells('AN3:AQ3')
    ws['AN3'] = 'Zone 0 (Periphery)'
    ws['AN3'].font = black_text_bold
    ws['AN3'].fill = white_fill
    ws['AN3'].alignment = left_alignment
    ws['AN3'].border = thin_border
    for col in range(40, 44):
        ws.cell(row=3, column=col).border = thin_border
    
    ws.merge_cells('AR3:AU3')
    ws['AR3'] = 'Corners'
    ws['AR3'].font = black_text_bold
    ws['AR3'].fill = white_fill
    ws['AR3'].alignment = left_alignment
    ws['AR3'].border = thin_border
    for col in range(44, 48):
        ws.cell(row=3, column=col).border = thin_border
    
    # ========== ROW 4: Column Headers (T1, T2, T3, etc.) ==========
    # All cells in Row 4: Gray fill, Black text, NOT bold, Left alignment, with borders
    headers_row4 = [
        'SN', 'Animal#', 'Sex', 'Group ID', 'Subject ID',
        # Ambulatory Distance - Zone 1
        'T1', 'T2', 'T3', 'Total',
        # Ambulatory Distance - Zone 0
        'T1', 'T2', 'T3', 'Total',
        # Ambulatory Distance - Total
        'T1', 'T2', 'T3', 'Total',
        # Center/Total Distance
        'T1', 'T2', 'T3', 'Mean',
        # Speed - Zone 1
        'T1', 'T2', 'T3',
        # Speed - Zone 0
        'T1', 'T2', 'T3',
        # Frequency - Zone 1
        'T1', 'T2', 'T3', 'Total',
        # Frequency - Corners
        'T1', 'T2', 'T3', 'Total',
        # Duration - Zone 1
        'T1', 'T2', 'T3', 'Total',
        # Duration - Zone 0
        'T1', 'T2', 'T3', 'Total',
        # Duration - Corners
        'T1', 'T2', 'T3', 'Total'
    ]
    
    for col_idx, header in enumerate(headers_row4, start=1):
        cell = ws.cell(row=4, column=col_idx, value=header)
        cell.font = black_text_normal
        cell.fill = gray_fill
        cell.alignment = left_alignment
        cell.border = thin_border
    
    # ========== DATA ROWS ==========
    for row_idx, result in enumerate(results_list, start=5):
        # Animal info (column names normalized by processor.py)
        ws.cell(row=row_idx, column=1, value=result.get('SN'))
        ws.cell(row=row_idx, column=2, value=result.get('Animal'))
        ws.cell(row=row_idx, column=3, value=result.get('Sex'))
        ws.cell(row=row_idx, column=4, value=result.get('Group_ID'))
        ws.cell(row=row_idx, column=5, value=result.get('Subject_ID'))
        
        # Ambulatory Distance - Zone 1
        ws.cell(row=row_idx, column=6, value=result['Distance_Zone1_T1'])
        ws.cell(row=row_idx, column=7, value=result['Distance_Zone1_T2'])
        ws.cell(row=row_idx, column=8, value=result['Distance_Zone1_T3'])
        ws.cell(row=row_idx, column=9, value=result['Distance_Zone1_Total'])
        
        # Ambulatory Distance - Zone 0
        ws.cell(row=row_idx, column=10, value=result['Distance_Zone0_T1'])
        ws.cell(row=row_idx, column=11, value=result['Distance_Zone0_T2'])
        ws.cell(row=row_idx, column=12, value=result['Distance_Zone0_T3'])
        ws.cell(row=row_idx, column=13, value=result['Distance_Zone0_Total'])
        
        # Ambulatory Distance - Total
        ws.cell(row=row_idx, column=14, value=result['Distance_Total_T1'])
        ws.cell(row=row_idx, column=15, value=result['Distance_Total_T2'])
        ws.cell(row=row_idx, column=16, value=result['Distance_Total_T3'])
        ws.cell(row=row_idx, column=17, value=result['Distance_Total_Total'])
        
        # Center/Total Distance
        ws.cell(row=row_idx, column=18, value=result['Center_Total_T1'])
        ws.cell(row=row_idx, column=19, value=result['Center_Total_T2'])
        ws.cell(row=row_idx, column=20, value=result['Center_Total_T3'])
        ws.cell(row=row_idx, column=21, value=result['Center_Total_Mean'])
        
        # Speed - Zone 1
        ws.cell(row=row_idx, column=22, value=result['Speed_Zone1_T1'])
        ws.cell(row=row_idx, column=23, value=result['Speed_Zone1_T2'])
        ws.cell(row=row_idx, column=24, value=result['Speed_Zone1_T3'])
        
        # Speed - Zone 0
        ws.cell(row=row_idx, column=25, value=result['Speed_Zone0_T1'])
        ws.cell(row=row_idx, column=26, value=result['Speed_Zone0_T2'])
        ws.cell(row=row_idx, column=27, value=result['Speed_Zone0_T3'])
        
        # Frequency - Zone 1
        ws.cell(row=row_idx, column=28, value=result['Frequency_Zone1_T1'])
        ws.cell(row=row_idx, column=29, value=result['Frequency_Zone1_T2'])
        ws.cell(row=row_idx, column=30, value=result['Frequency_Zone1_T3'])
        ws.cell(row=row_idx, column=31, value=result['Frequency_Zone1_Total'])
        
        # Frequency - Corners
        ws.cell(row=row_idx, column=32, value=result['Frequency_Corners_T1'])
        ws.cell(row=row_idx, column=33, value=result['Frequency_Corners_T2'])
        ws.cell(row=row_idx, column=34, value=result['Frequency_Corners_T3'])
        ws.cell(row=row_idx, column=35, value=result['Frequency_Corners_Total'])
        
        # Duration - Zone 1
        ws.cell(row=row_idx, column=36, value=result['Duration_Zone1_T1'])
        ws.cell(row=row_idx, column=37, value=result['Duration_Zone1_T2'])
        ws.cell(row=row_idx, column=38, value=result['Duration_Zone1_T3'])
        ws.cell(row=row_idx, column=39, value=result['Duration_Zone1_Total'])
        
        # Duration - Zone 0
        ws.cell(row=row_idx, column=40, value=result['Duration_Zone0_T1'])
        ws.cell(row=row_idx, column=41, value=result['Duration_Zone0_T2'])
        ws.cell(row=row_idx, column=42, value=result['Duration_Zone0_T3'])
        ws.cell(row=row_idx, column=43, value=result['Duration_Zone0_Total'])
        
        # Duration - Corners
        ws.cell(row=row_idx, column=44, value=result['Duration_Corners_T1'])
        ws.cell(row=row_idx, column=45, value=result['Duration_Corners_T2'])
        ws.cell(row=row_idx, column=46, value=result['Duration_Corners_T3'])
        ws.cell(row=row_idx, column=47, value=result['Duration_Corners_Total'])
        
        # Apply font and number format (NO BORDERS for data rows)
        for col in range(1, 48):
            cell = ws.cell(row=row_idx, column=col)
            cell.font = black_text_normal
            
            # Apply number format (2 decimal places) to numeric columns
            if col >= 6:  # All columns after animal info
                if cell.value is not None and isinstance(cell.value, (int, float)):
                    cell.number_format = '0.00'
    
    # ========== COLUMN WIDTHS ==========
    # Set appropriate column widths
    ws.column_dimensions['A'].width = 6   # SN
    ws.column_dimensions['B'].width = 12  # Animal#
    ws.column_dimensions['C'].width = 6   # Sex
    ws.column_dimensions['D'].width = 20  # Group ID
    ws.column_dimensions['E'].width = 12  # Subject ID
    
    # Set width for all metric columns
    for col in range(6, 48):
        ws.column_dimensions[get_column_letter(col)].width = 10
    
    # Save workbook
    wb.save(output_path)
    
    print(f"\n{'='*80}")
    print(f"✅ OPEN FIELD EXCEL CREATED")
    print(f"{'='*80}")
    print(f"   • File: {output_path}")
    print(f"   • Animals: {len(results_list)}")
    print(f"   • Format: Template-matched with 47 columns")
    print(f"{'='*80}")


def consolidate_openfield_results(excel_files, output_path):
    """
    Consolidate multiple Open Field Excel result files into one.
    
    Keeps rows 1-4 (headers) from first file with ALL formatting.
    Then appends ONLY data rows (row 5+) from all files.
    Renumbers SN column sequentially.
    Skips any duplicate header rows automatically.
    
    Parameters:
    -----------
    excel_files : list of str
        List of paths to individual Excel result files
    output_path : str
        Path to save consolidated Excel file
    """
    if not excel_files:
        print("❌ No Excel files provided for consolidation")
        return
    
    print(f"\n{'='*80}")
    print(f"CONSOLIDATING OPEN FIELD RESULTS")
    print(f"{'='*80}")
    
    # Create new workbook
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = 'Consolidated Results'
    
    # Load first file to get header format
    first_wb = openpyxl.load_workbook(excel_files[0])
    first_ws = first_wb.active
    
    # STEP 1: Copy rows 1-4 (headers) from first file with ALL formatting
    for row_idx in range(1, 5):  # Rows 1, 2, 3, 4
        for col_idx in range(1, 48):  # All columns A to AU
            source_cell = first_ws.cell(row=row_idx, column=col_idx)
            target_cell = ws.cell(row=row_idx, column=col_idx)
            
            # Copy value
            target_cell.value = source_cell.value
            
            # Copy ALL formatting
            if source_cell.has_style:
                target_cell.font = source_cell.font.copy()
                target_cell.border = source_cell.border.copy()
                target_cell.fill = source_cell.fill.copy()
                target_cell.number_format = source_cell.number_format
                target_cell.protection = source_cell.protection.copy()
                target_cell.alignment = source_cell.alignment.copy()
    
    # Copy merged cells from first file
    for merged_cell_range in first_ws.merged_cells.ranges:
        ws.merge_cells(str(merged_cell_range))
    
    # Copy column widths from first file
    for col_letter in first_ws.column_dimensions:
        ws.column_dimensions[col_letter].width = first_ws.column_dimensions[col_letter].width
    
    # STEP 2: Copy DATA rows from ALL files
    current_row = 5  # Data starts at row 5 in consolidated file
    current_sn = 0
    
    for file_idx, excel_file in enumerate(excel_files, start=1):
        wb_temp = openpyxl.load_workbook(excel_file)
        ws_temp = wb_temp.active
        
        rows_added = 0
        
        # Start from row 5 in source file (where data starts)
        for row_idx in range(5, ws_temp.max_row + 1):
            # Check if this is a header row (column B = "Animal#")
            animal_value = ws_temp.cell(row=row_idx, column=2).value
            if animal_value == "Animal#":
                # Skip duplicate header rows
                continue
            
            # This is a data row - copy it
            current_sn += 1
            
            for col_idx in range(1, 48):  # Columns A to AU
                source_cell = ws_temp.cell(row=row_idx, column=col_idx)
                target_cell = ws.cell(row=current_row, column=col_idx)
                
                # For SN column (column 1), use sequential number
                if col_idx == 1:
                    target_cell.value = current_sn
                else:
                    target_cell.value = source_cell.value
                
                # Copy formatting (but not borders for data rows)
                if source_cell.has_style:
                    target_cell.font = source_cell.font.copy()
                    target_cell.number_format = source_cell.number_format
                    target_cell.alignment = source_cell.alignment.copy()
            
            current_row += 1
            rows_added += 1
        
        print(f"   • File {file_idx}: {excel_file.split('/')[-1]} - {rows_added} animals")
    
    # Save consolidated workbook
    wb.save(output_path)
    
    print(f"{'='*80}")
    print(f"✅ CONSOLIDATED FILE CREATED")
    print(f"{'='*80}")
    print(f"   • Output: {output_path}")
    print(f"   • Total files: {len(excel_files)}")
    print(f"   • Total animals: {current_sn}")
    print(f"{'='*80}\n")