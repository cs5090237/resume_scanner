"""
Combine multiple evaluation runs into a single consolidated Excel file.

This script reads evaluation results from 3 runs and adds their key evaluation fields
with _v1, _v2, _v3 suffixes to show all evaluations side by side.
"""

import pandas as pd
from pathlib import Path
import logging

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def combine_evaluations(file_paths, output_file):
    """
    Combine evaluation results from multiple Excel files.
    
    Args:
        file_paths: List of paths to evaluation Excel files (v1, v2, v3)
        output_file: Path to save combined results
    """
    logger.info(f"Combining {len(file_paths)} evaluation files...")
    
    # Fields to extract from each run
    eval_fields = [
        'evaluation_score',
        'evaluation_recommendation',
        'evaluation_overall_assessment'
    ]
    
    all_sheets_data = {}
    
    # Read all files and organize by sheet
    for i, file_path in enumerate(file_paths, 1):
        logger.info(f"Reading file {i}/{len(file_paths)}: {file_path}")
        excel_file = pd.ExcelFile(file_path)
        
        for sheet_name in excel_file.sheet_names:
            # Skip summary sheets
            if sheet_name.startswith('_'):
                continue
            
            df = pd.read_excel(excel_file, sheet_name=sheet_name)
            
            if sheet_name not in all_sheets_data:
                all_sheets_data[sheet_name] = []
            
            all_sheets_data[sheet_name].append(df)
            logger.info(f"  Sheet '{sheet_name}': {len(df)} candidates")
    
    # Combine each sheet
    combined_sheets = {}
    
    for sheet_name, dfs in all_sheets_data.items():
        logger.info(f"\nCombining sheet: {sheet_name}")
        combined_df = combine_sheet_data(dfs, sheet_name, eval_fields)
        combined_sheets[sheet_name] = combined_df
    
    # Save combined results
    logger.info(f"\nSaving combined results to: {output_file}")
    with pd.ExcelWriter(output_file, engine='openpyxl') as writer:
        for sheet_name, df in combined_sheets.items():
            df.to_excel(writer, sheet_name=sheet_name, index=False)
            logger.info(f"  ✓ Saved sheet: {sheet_name} ({len(df)} candidates)")
    
    logger.info(f"\n✓ Combined results saved to: {output_file}")


def combine_sheet_data(dfs, sheet_name, eval_fields):
    """
    Combine data from multiple DataFrames for the same sheet.
    
    Args:
        dfs: List of DataFrames from different runs
        sheet_name: Name of the sheet
        eval_fields: List of evaluation field names to extract
    
    Returns:
        Combined DataFrame with fields from all runs
    """
    if len(dfs) == 0:
        return pd.DataFrame()
    
    # Define key column for each sheet type
    sheet_key_mapping = {
        'BITS ME Profiles': 'Student ID',
        'BITS PHD Profiles': 'Email Address',
        'IIIT HYD - MTech Profiles': 'Roll Number',
        'IIIT HYD PHD': 'Roll Number',
        'IIT- Madras ME Profiles': 'Roll Number',
        'IIT- Madras PHD Profiles': 'Roll Number'
    }
    
    # Get the key column for this sheet
    candidate_key = sheet_key_mapping.get(sheet_name)
    
    if not candidate_key:
        logger.warning(f"No key mapping found for sheet '{sheet_name}', trying first column")
        # Fallback to first non-evaluation column
        original_cols = [col for col in dfs[0].columns if not col.startswith('evaluation_')]
        candidate_key = original_cols[0] if original_cols else None
    
    if not candidate_key or candidate_key not in dfs[0].columns:
        logger.error(f"Key column '{candidate_key}' not found in sheet '{sheet_name}'")
        return pd.DataFrame()
    
    logger.info(f"  Using '{candidate_key}' as candidate identifier")
    
    # Identify original columns (non-evaluation columns)
    eval_prefix = 'evaluation_'
    original_cols = [col for col in dfs[0].columns if not col.startswith(eval_prefix)]
    
    # Use first DataFrame as base (original columns should be identical)
    base_df = dfs[0][original_cols].copy()
    base_df = base_df.set_index(candidate_key)
    
    logger.info(f"  Base DataFrame has {len(base_df)} rows")
    
    # Add evaluation fields from each run by merging on candidate_key
    for i, df in enumerate(dfs, 1):
        version_suffix = f'_v{i}'
        
        if candidate_key not in df.columns:
            logger.warning(f"  Key '{candidate_key}' not found in run {i}, skipping")
            continue
        
        df_indexed = df.set_index(candidate_key)
        
        for field in eval_fields:
            if field in df.columns:
                new_col_name = f'{field}{version_suffix}'
                # Merge by candidate key
                base_df[new_col_name] = df_indexed[field]
                logger.info(f"    Added: {new_col_name}")
    
    base_df = base_df.reset_index()
    
    logger.info(f"  Combined {len(base_df)} candidates with {len(dfs)} runs")
    
    return base_df


if __name__ == "__main__":
    # File paths
    base_dir = Path("/Users/arpit.katiyar/Documents/work/resume_scanner")
    
    file_paths = [
        base_dir / "resume_evaluations_v1.xlsx",
        base_dir / "resume_evaluations_v2.xlsx",
        base_dir / "resume_evaluations_v3.xlsx"
    ]
    
    output_file = base_dir / "resume_evaluations_combined.xlsx"
    
    # Verify files exist
    for file_path in file_paths:
        if not file_path.exists():
            logger.error(f"File not found: {file_path}")
            exit(1)
    
    # Combine evaluations
    combine_evaluations(file_paths, output_file)
    
    print("\n" + "="*70)
    print("COMBINATION COMPLETE")
    print("="*70)
    print(f"Combined file: {output_file}")
    print("\nAdded columns from each run:")
    print("  • evaluation_score_v1, _v2, _v3")
    print("  • evaluation_recommendation_v1, _v2, _v3")
    print("  • evaluation_overall_assessment_v1, _v2, _v3")
    print("="*70)
