"""
Resume Judge - Evaluates resumes for ServiceNow Academy Applied Lab
"""

import os
import sys
import json
import pandas as pd
from pathlib import Path
from typing import Dict, Optional, List
import logging
from datetime import datetime

# Add the current directory to path to import models
sys.path.insert(0, str(Path(__file__).parent))

# Import the models (assuming models.py is in extracted_texts folder)
extracted_texts_path = Path(__file__).parent / "extracted_texts"
if extracted_texts_path.exists():
    sys.path.insert(0, str(extracted_texts_path))

from models import JudgeModels

print("models file path: ", str(extracted_texts_path))

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class ResumeJudge:
    """Evaluate resumes using LLM for ServiceNow Academy Applied Lab."""
    
    def __init__(self, 
                 excel_path: str,
                 resume_texts_directory: str = "extracted_texts",
                 prompt_file: str = "evaluation_prompt.txt",
                 model_name: str = "claude",
                 output_file: str = "resume_evaluations.xlsx",
                 json_output_dir: str = "evaluation_results",
                 max_retries: int = 10):
        """
        Initialize the Resume Judge.
        
        Args:
            excel_path: Path to Excel file with candidate information
            resume_texts_directory: Directory containing extracted resume texts
            prompt_file: Path to the evaluation prompt file
            model_name: LLM model to use ("claude", "gpt-4o", "gpt-o3-mini")
            output_file: Output file for evaluation results
            json_output_dir: Directory to save individual JSON evaluation results
            max_retries: Maximum number of retry attempts for LLM calls
        """
        self.excel_path = Path(excel_path)
        self.resume_texts_dir = Path(resume_texts_directory)
        self.prompt_file = Path(prompt_file)
        self.output_file = Path(output_file)
        self.json_output_dir = Path(json_output_dir)
        self.model_name = model_name
        self.max_retries = max_retries
        
        # Create JSON output directory
        self.json_output_dir.mkdir(parents=True, exist_ok=True)
        
        # Load the evaluation prompt
        self.system_prompt = self._load_prompt()
        
        # Initialize the LLM model
        logger.info(f"Initializing {model_name} model...")
        self.llm = JudgeModels(model_name=model_name, temperature=0.0)
        
        logger.info("Resume Judge initialized successfully")
        logger.info(f"JSON outputs will be saved to: {self.json_output_dir.absolute()}")
        logger.info(f"Max retries for LLM calls: {max_retries}")

    def _load_prompt(self) -> str:
        """Load the evaluation prompt from file."""
        try:
            with open(self.prompt_file, 'r', encoding='utf-8') as f:
                prompt = f.read()
            logger.info(f"Loaded evaluation prompt from {self.prompt_file}")
            return prompt
        except Exception as e:
            logger.error(f"Error loading prompt file: {e}")
            raise
    
    def _find_resume_text(self, pdf_path: str, sheet_name: str) -> Optional[str]:
        """
        Find and load the resume text file corresponding to a PDF.
        
        Args:
            pdf_path: Original PDF path from Excel
            sheet_name: Sheet name to look in
            
        Returns:
            Resume text content or None if not found
        """
        if pd.isna(pdf_path) or not pdf_path:
            return None
        
        pdf_file = Path(pdf_path)
        
        # Sanitize sheet name
        sanitized_sheet = self._sanitize_folder_name(sheet_name)
        
        # Look for text file in the sheet folder
        sheet_folder = self.resume_texts_dir / sanitized_sheet
        
        # Try different extensions
        for ext in ['.txt', '.md', '.html']:
            text_file = sheet_folder / f"{pdf_file.stem}{ext}"
            if text_file.exists():
                try:
                    with open(text_file, 'r', encoding='utf-8') as f:
                        content = f.read()
                    logger.debug(f"Loaded resume text from {text_file}")
                    return content
                except Exception as e:
                    logger.warning(f"Error reading {text_file}: {e}")
        
        logger.warning(f"Resume text not found for {pdf_file.name}")
        return None
    
    def _sanitize_folder_name(self, name: str) -> str:
        """Sanitize folder name by removing invalid characters."""
        import re
        sanitized = re.sub(r'[<>:"/\\|?*]', '_', name)
        sanitized = sanitized.strip('. ')
        return sanitized
    
    def _construct_candidate_info(self, row: pd.Series, resume_text: Optional[str]) -> Dict:
        """
        Construct candidate information from Excel row and resume text.
        
        Args:
            row: DataFrame row with candidate information
            resume_text: Extracted resume text
            
        Returns:
            Dictionary with candidate information
        """
        candidate_info = {
            "candidate_data": {},
            "resume_text": resume_text or "Resume text not available"
        }
        
        # Add all non-null fields from the Excel row
        for col in row.index:
            value = row[col]
            if pd.notna(value) and col.lower() not in ['pdf path', 'pdfpath', 'pdf_path']:
                candidate_info["candidate_data"][col] = str(value)
        
        return candidate_info
    
    def _save_individual_json(self, candidate_name: str, evaluation_data: Dict, sheet_name: str):
        """
        Save individual candidate evaluation to JSON file.
        
        Args:
            candidate_name: Name or identifier for the candidate
            evaluation_data: Complete evaluation data including input and output
            sheet_name: Sheet name for organization
        """
        try:
            # Create subfolder for sheet
            sheet_folder = self.json_output_dir / self._sanitize_folder_name(sheet_name)
            sheet_folder.mkdir(parents=True, exist_ok=True)
            
            # Sanitize filename
            safe_name = self._sanitize_folder_name(candidate_name)
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            json_file = sheet_folder / f"{safe_name}_{timestamp}.json"
            
            # Save JSON
            with open(json_file, 'w', encoding='utf-8') as f:
                json.dump(evaluation_data, f, indent=2, ensure_ascii=False)
            
            logger.debug(f"Saved JSON to: {json_file}")
            
        except Exception as e:
            logger.error(f"Error saving individual JSON for {candidate_name}: {e}")
    
    def _call_llm(self, candidate_info: Dict) -> tuple[Dict, str]:
        """
        Call LLM to evaluate the candidate using built-in retry logic.
        
        Args:
            candidate_info: Dictionary with candidate information and resume
            
        Returns:
            Tuple of (evaluation results as dictionary, raw response text)
        """
        # Construct the user message
        user_message = f"""
Please evaluate the following candidate for the ServiceNow Academy Applied Lab program.

CANDIDATE INFORMATION:
{json.dumps(candidate_info['candidate_data'], indent=2)}

RESUME TEXT:
{candidate_info['resume_text']}

Provide your evaluation in the specified JSON format.
"""
        
        try:
            # Call the LLM using the built-in call_with_backoff method
            messages = [
                {"role": "system", "content": self.system_prompt},
                {"role": "user", "content": user_message}
            ]
            
            response = self.llm.call_with_backoff(messages, max_retries=self.max_retries)
            
            # Extract the response content
            response_text = response.content if hasattr(response, 'content') else str(response)
            
            # Try to parse JSON from response
            # Look for JSON block in the response
            import re
            json_match = re.search(r'\{[\s\S]*\}', response_text)
            if json_match:
                evaluation = json.loads(json_match.group())
                
                # Validate format
                if not self._validate_evaluation_format(evaluation):
                    logger.warning("Evaluation format incomplete, using defaults for missing fields")
                
                # ALWAYS normalize to flatten the nested structure
                evaluation = self._normalize_evaluation(evaluation)
            else:
                # If no JSON found, create a default response
                logger.warning("Could not parse JSON from LLM response")
                evaluation = self._get_default_evaluation()
            
            return evaluation, response_text
            
        except Exception as e:
            logger.error(f"✗ LLM call failed after retries: {e}")
            error_response = f"Error during evaluation: {str(e)}"
            return self._get_default_evaluation(error_msg=str(e)), error_response
    
    def _validate_evaluation_format(self, evaluation: Dict) -> bool:
        """
        Validate that the evaluation has the expected format.
        
        Args:
            evaluation: Parsed evaluation dictionary
            
        Returns:
            True if format is valid, False otherwise
        """
        required_fields = ['evaluation_summary', 'final_score']
        return all(field in evaluation for field in required_fields)
    
    def _normalize_evaluation(self, evaluation: Dict) -> Dict:
        """
        Normalize evaluation to ensure all expected fields exist.
        
        Args:
            evaluation: Parsed evaluation dictionary
            
        Returns:
            Normalized evaluation dictionary
        """
        # Extract nested fields with defaults
        eval_summary = evaluation.get('evaluation_summary', {})
        research_potential = evaluation.get('research_potential', {})
        dimension_ratings = evaluation.get('dimension_ratings', {})
        scoring_breakdown = evaluation.get('detailed_scoring_breakdown', {})
        
        # Convert final_score to float to avoid comparison errors
        final_score = evaluation.get('final_score', 0)
        try:
            final_score = float(final_score)
        except (ValueError, TypeError):
            final_score = 0.0
        
        normalized = {
            'final_score': final_score,
            'overall_assessment': eval_summary.get('overall_assessment', ''),
            'recommendation': eval_summary.get('recommendation', 'NOT_FIT'),
            'can_deliver_in_6_months': eval_summary.get('can_deliver_in_6_months', 'NO'),
            'confidence_level': eval_summary.get('confidence_level', 'LOW'),
            'selection_keywords': evaluation.get('selection_keywords', []),
            'quantifiable_highlights': evaluation.get('quantifiable_highlights', []),
            'strengths': evaluation.get('strengths', []),
            'gaps': evaluation.get('gaps', []),
            'technical_skills_verified': evaluation.get('technical_skills_verified', []),
            'research_potential_rating': research_potential.get('rating', 'LOW'),
            'research_potential_justification': research_potential.get('justification', ''),
            'academic_foundation': dimension_ratings.get('academic_foundation', 'Weak'),
            'research_publications': dimension_ratings.get('research_publications', 'Weak'),
            'technical_skills': dimension_ratings.get('technical_skills', 'Weak'),
            'projects_experience': dimension_ratings.get('projects_experience', 'Weak'),
            'soft_skills_potential': dimension_ratings.get('soft_skills_potential', 'Weak'),
            'academic_score': scoring_breakdown.get('academic_score', 0),
            'research_score': scoring_breakdown.get('research_score', 0),
            'technical_score': scoring_breakdown.get('technical_score', 0),
            'projects_score': scoring_breakdown.get('projects_score', 0),
            # Keep original nested structure as well
            'evaluation_summary': eval_summary,
            'research_potential': research_potential,
            'dimension_ratings': dimension_ratings,
            'detailed_scoring_breakdown': scoring_breakdown
        }
        
        return normalized
    
    def _get_default_evaluation(self, error_msg: str = "Could not evaluate") -> Dict:
        """
        Get default evaluation structure for error cases.
        
        Args:
            error_msg: Error message to include
            
        Returns:
            Default evaluation dictionary
        """
        return {
            'final_score': 0.0,
            'overall_assessment': error_msg,
            'recommendation': 'NOT_FIT',
            'can_deliver_in_6_months': 'NO',
            'confidence_level': 'LOW',
            'selection_keywords': [],
            'quantifiable_highlights': [],
            'strengths': [],
            'gaps': [error_msg],
            'technical_skills_verified': [],
            'research_potential_rating': 'LOW',
            'research_potential_justification': error_msg,
            'academic_foundation': 'Weak',
            'research_publications': 'Weak',
            'technical_skills': 'Weak',
            'projects_experience': 'Weak',
            'soft_skills_potential': 'Weak',
            'academic_score': 0.0,
            'research_score': 0.0,
            'technical_score': 0.0,
            'projects_score': 0.0,
            'evaluation_summary': {
                'overall_assessment': error_msg,
                'recommendation': 'NOT_FIT',
                'can_deliver_in_6_months': 'NO',
                'confidence_level': 'LOW'
            },
            'research_potential': {
                'rating': 'LOW',
                'justification': error_msg
            },
            'dimension_ratings': {
                'academic_foundation': 'Weak',
                'research_publications': 'Weak',
                'technical_skills': 'Weak',
                'projects_experience': 'Weak',
                'soft_skills_potential': 'Weak'
            },
            'detailed_scoring_breakdown': {
                'academic_score': 0.0,
                'research_score': 0.0,
                'technical_score': 0.0,
                'projects_score': 0.0
            }
        }

    def _save_progress(self, results: List[Dict]):
        """
        Save current progress to Excel file.
        
        Args:
            results: List of result dictionaries
        """
        if not results:
            return
        
        try:
            results_df = pd.DataFrame(results)
            results_df = results_df.sort_values('evaluation_score', ascending=False)
            
            # Save to temporary file first, then rename
            temp_file = self.output_file.with_suffix('.tmp.xlsx')
            
            with pd.ExcelWriter(temp_file, engine='openpyxl') as writer:
                results_df.to_excel(writer, sheet_name='All_Evaluations', index=False)
            
            # Rename temp file to actual file
            if self.output_file.exists():
                self.output_file.unlink()
            temp_file.rename(self.output_file)
            
            logger.debug(f"Progress saved: {len(results)} evaluations")
            
        except Exception as e:
            logger.error(f"Error saving progress: {e}")
    
    def evaluate_candidates(self) -> pd.DataFrame:
        """
        Evaluate all candidates from the Excel file.
        
        Returns:
            DataFrame with evaluation results
        """
        if not self.excel_path.exists():
            logger.error(f"Excel file not found: {self.excel_path}")
            return pd.DataFrame()
        
        logger.info(f"Reading Excel file: {self.excel_path}")
        excel_file = pd.ExcelFile(self.excel_path)
        
        all_results = []
        total_candidates = 0
        evaluated_candidates = 0
        
        # Track original column order for each sheet
        self.sheet_columns = {}
        
        for sheet_name in excel_file.sheet_names:
            logger.info(f"\nProcessing sheet: {sheet_name}")
            df = pd.read_excel(excel_file, sheet_name=sheet_name, keep_default_na=False)
            
            logger.info(f"Read {len(df)} rows with {len(df.columns)} columns: {list(df.columns[:10])}")
            
            # Find PDF path column
            pdf_path_col = self._find_pdf_path_column(df)
            
            if not pdf_path_col:
                logger.warning(f"No PDF path column found in sheet '{sheet_name}'. Skipping...")
                continue
            
            # Store original column order for this sheet (excluding PDF path column)
            self.sheet_columns[sheet_name] = [col for col in df.columns if col != pdf_path_col]

            logger.info(f"Found PDF path column: '{pdf_path_col}'")

            # Process each candidate
            processed_in_sheet = 0
            for idx, row in df.iterrows():
                total_candidates += 1
                pdf_path = row.get(pdf_path_col)
                
                # Debug: Print first row to see what data we have
                if processed_in_sheet == 0:
                    logger.info(f"DEBUG - First row data sample from sheet '{sheet_name}':")
                    for col in list(df.columns[:5]):
                        val = row.get(col)
                        logger.info(f"  {col}: '{val}' (type: {type(val).__name__})")
                
                # Skip if no path
                if pd.isna(pdf_path) or not pdf_path:
                    logger.debug(f"Skipping row {idx}: No PDF path")
                    continue
                
                candidate_identifier = Path(pdf_path).stem
                
                # Check if evaluation already exists
                sheet_folder = self.json_output_dir / self._sanitize_folder_name(sheet_name)
                safe_name = self._sanitize_folder_name(candidate_identifier)
                
                # Look for existing JSON file (any timestamp)
                existing_json = None
                if sheet_folder.exists():
                    existing_files = list(sheet_folder.glob(f"{safe_name}_*.json"))
                    if existing_files:
                        # Use the most recent one
                        existing_json = max(existing_files, key=lambda p: p.stat().st_mtime)
                
                if existing_json:
                    logger.info(f"⏭ Skipping candidate {processed_in_sheet + 1}/{len(df)}: {candidate_identifier} (already evaluated)")
                    
                    # Load existing evaluation from JSON
                    try:
                        with open(existing_json, 'r', encoding='utf-8') as f:
                            complete_evaluation = json.load(f)
                        
                        evaluation = complete_evaluation.get('evaluation', {})
                        raw_response = complete_evaluation.get('raw_llm_response', '')
                        
                        # Ensure evaluation is normalized
                        if not isinstance(evaluation.get('final_score'), (int, float)):
                            evaluation = self._normalize_evaluation(evaluation)
                        
                    except Exception as e:
                        logger.warning(f"Error loading existing evaluation for {candidate_identifier}: {e}")
                        logger.info(f"Re-evaluating candidate {processed_in_sheet + 1}/{len(df)}: {candidate_identifier}")
                        
                        # If loading fails, re-evaluate
                        resume_text = self._find_resume_text(pdf_path, sheet_name)
                        candidate_info = self._construct_candidate_info(row, resume_text)
                        evaluation, raw_response = self._call_llm(candidate_info)
                        
                        # Save the new evaluation
                        complete_evaluation = {
                            "candidate_identifier": candidate_identifier,
                            "sheet_name": sheet_name,
                            "pdf_path": pdf_path,
                            "timestamp": datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                            "model_used": self.model_name,
                            "candidate_data": candidate_info["candidate_data"],
                            "evaluation": evaluation,
                            "raw_llm_response": raw_response
                        }
                        self._save_individual_json(candidate_identifier, complete_evaluation, sheet_name)
                else:
                    # No existing evaluation - evaluate the candidate
                    logger.info(f"Evaluating candidate {processed_in_sheet + 1}/{len(df)}: {candidate_identifier}")
                    
                    # Load resume text
                    resume_text = self._find_resume_text(pdf_path, sheet_name)
                    
                    # Construct candidate info
                    candidate_info = self._construct_candidate_info(row, resume_text)
                    
                    # Call LLM for evaluation
                    evaluation, raw_response = self._call_llm(candidate_info)
                    
                    # Prepare complete evaluation data for JSON
                    complete_evaluation = {
                        "candidate_identifier": candidate_identifier,
                        "sheet_name": sheet_name,
                        "pdf_path": pdf_path,
                        "timestamp": datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                        "model_used": self.model_name,
                        "candidate_data": candidate_info["candidate_data"],
                        "evaluation": evaluation,
                        "raw_llm_response": raw_response
                    }
                    
                    # Save individual JSON file
                    self._save_individual_json(candidate_identifier, complete_evaluation, sheet_name)
                
                # Combine row data with evaluation (flattened for Excel)
                result = row.to_dict()
                
                # Debug: Check if original data is present
                if processed_in_sheet == 0:
                    logger.info(f"DEBUG - First result dictionary sample (original columns):")
                    for col in list(df.columns[:5]):
                        val = result.get(col)
                        logger.info(f"  {col}: '{val}' (type: {type(val).__name__})")
                
                if not result or len(result) < 5:  # Assuming at least 5 columns in original data
                    logger.warning(f"⚠ Row data seems empty for {candidate_identifier}. Columns: {list(result.keys())}")

                result['evaluation_score'] = evaluation.get('final_score', 0)
                result['evaluation_recommendation'] = evaluation.get('recommendation', 'NOT_FIT')
                result['evaluation_overall_assessment'] = evaluation.get('overall_assessment', '')
                result['evaluation_can_deliver_6m'] = evaluation.get('can_deliver_in_6_months', 'NO')
                result['evaluation_confidence'] = evaluation.get('confidence_level', 'LOW')
                result['evaluation_selection_keywords'] = '; '.join(evaluation.get('selection_keywords', []))
                result['evaluation_quantifiable_highlights'] = '; '.join(evaluation.get('quantifiable_highlights', []))
                result['evaluation_strengths'] = '; '.join(evaluation.get('strengths', []))
                result['evaluation_gaps'] = '; '.join(evaluation.get('gaps', []))
                result['evaluation_technical_skills'] = '; '.join(evaluation.get('technical_skills_verified', []))
                result['evaluation_research_potential'] = evaluation.get('research_potential_rating', 'LOW')
                result['evaluation_academic_rating'] = evaluation.get('academic_foundation', 'Weak')
                result['evaluation_research_rating'] = evaluation.get('research_publications', 'Weak')
                result['evaluation_technical_rating'] = evaluation.get('technical_skills', 'Weak')
                result['evaluation_projects_rating'] = evaluation.get('projects_experience', 'Weak')
                
                # Add detailed scoring breakdown as separate columns
                scoring_breakdown = evaluation.get('detailed_scoring_breakdown', {})
                result['evaluation_academic_score'] = scoring_breakdown.get('academic_score', 0)
                result['evaluation_academic_justification'] = scoring_breakdown.get('academic_justification', '')
                result['evaluation_research_score'] = scoring_breakdown.get('research_score', 0)
                result['evaluation_research_justification'] = scoring_breakdown.get('research_justification', '')
                result['evaluation_technical_score'] = scoring_breakdown.get('technical_score', 0)
                result['evaluation_technical_justification'] = scoring_breakdown.get('technical_justification', '')
                result['evaluation_projects_score'] = scoring_breakdown.get('projects_score', 0)
                result['evaluation_projects_justification'] = scoring_breakdown.get('projects_justification', '')
                
                result['evaluation_raw_json'] = raw_response
                result['evaluation_timestamp'] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                result['sheet_name'] = sheet_name

                all_results.append(result)
                evaluated_candidates += 1
                processed_in_sheet += 1
                
                # Debug: Print first complete result
                if processed_in_sheet == 1:
                    logger.info(f"DEBUG - First complete result has {len(result)} total fields")
                    orig_cols = [k for k in result.keys() if not k.startswith('evaluation_') and k != 'sheet_name']
                    logger.info(f"DEBUG - Original columns preserved: {len(orig_cols)} columns")
                    logger.info(f"DEBUG - First 5 original columns: {orig_cols[:5]}")
                
                logger.info(f"✓ Score: {evaluation.get('final_score', 0)}/10 - {evaluation.get('recommendation', 'NOT_FIT')}")

                # Save progress after each evaluation
                self._save_progress(all_results)
        
        # Create results DataFrame
        if all_results:
            results_df = pd.DataFrame(all_results)
            
            # Sort by score descending
            results_df = results_df.sort_values('evaluation_score', ascending=False)
            
            logger.info(f"\n{'='*70}")
            logger.info(f"EVALUATION COMPLETE")
            logger.info(f"{'='*70}")
            logger.info(f"Total candidates in Excel: {total_candidates}")
            logger.info(f"Successfully evaluated: {evaluated_candidates}")
            logger.info(f"{'='*70}")
            
            return results_df
        else:
            logger.warning("No candidates were evaluated")
            return pd.DataFrame()
    
    def _find_pdf_path_column(self, df: pd.DataFrame) -> Optional[str]:
        """Find the column containing PDF file paths."""
        path_patterns = [
            'pdf path', 'pdfpath', 'pdf_path',
            'file path', 'filepath', 'file_path',
            'path', 'resume path', 'resumepath', 'resume_path'
        ]
        
        # Check for exact matches (case-insensitive)
        for col in df.columns:
            col_lower = str(col).lower().strip()
            if col_lower in path_patterns:
                return col
        
        # Check for partial matches
        for col in df.columns:
            col_lower = str(col).lower().strip()
            if 'path' in col_lower and 'pdf' in col_lower:
                return col
        
        # Check if any column contains file paths
        for col in df.columns:
            sample_values = df[col].dropna().head(10).astype(str)
            if any('.pdf' in str(val).lower() for val in sample_values):
                return col
        
        return None
    
    def save_results(self, results_df: pd.DataFrame):
        """
        Save final evaluation results to Excel file preserving original sheet structure.
        
        Args:
            results_df: DataFrame with evaluation results
        """
        if results_df.empty:
            logger.warning("No results to save")
            return
        
        try:
            # Ensure evaluation_score is numeric (convert if needed)
            if 'evaluation_score' in results_df.columns:
                results_df['evaluation_score'] = pd.to_numeric(results_df['evaluation_score'], errors='coerce').fillna(0.0)
            
            # Save to Excel preserving original sheet structure
            with pd.ExcelWriter(self.output_file, engine='openpyxl') as writer:
                if hasattr(self, 'sheet_columns') and self.sheet_columns:
                    for sheet_name, original_cols in self.sheet_columns.items():
                        sheet_df = results_df[results_df['sheet_name'] == sheet_name].copy()
                        original_cols = [col for col in original_cols if col in sheet_df.columns]
                        eval_cols = [col for col in sheet_df.columns if col.startswith('evaluation_') or col == 'sheet_name']
                        sheet_df = sheet_df[original_cols + eval_cols]
                        if 'evaluation_score' in sheet_df.columns:
                            sheet_df = sheet_df.sort_values('evaluation_score', ascending=False)
                        
                        sheet_df.to_excel(writer, sheet_name=sheet_name, index=False)
                summary_data = {
                    'Metric': [
                        'Total Candidates',
                        'Average Score',
                        'Median Score',
                        'Max Score',
                        'Min Score',
                        'Exceptional Fit (9-10)',
                        'Strong Fit (7-8)',
                        'Moderate Fit (5-6)',
                        'Weak Fit (3-4)',
                        'Not Fit (0-2)'
                    ],
                    'Value': [
                        len(results_df),
                        round(results_df['evaluation_score'].mean(), 2),
                        results_df['evaluation_score'].median(),
                        results_df['evaluation_score'].max(),
                        results_df['evaluation_score'].min(),
                        len(results_df[results_df['evaluation_score'] >= 9.0]),
                        len(results_df[(results_df['evaluation_score'] >= 7.0) & (results_df['evaluation_score'] < 9.0)]),
                        len(results_df[(results_df['evaluation_score'] >= 5.0) & (results_df['evaluation_score'] < 7.0)]),
                        len(results_df[(results_df['evaluation_score'] >= 3.0) & (results_df['evaluation_score'] < 5.0)]),
                        len(results_df[results_df['evaluation_score'] < 3.0])
                    ]
                }
                summary_df = pd.DataFrame(summary_data)
                summary_df.to_excel(writer, sheet_name='_Summary', index=False)
            
            logger.info(f"\n✓ Final results saved to: {self.output_file}")
            logger.info(f"  • Original sheets preserved with evaluation columns added")
            logger.info(f"  • Summary statistics: '_Summary' sheet")
            logger.info(f"\n✓ Individual JSON files saved to: {self.json_output_dir}/")
            logger.info(f"\nEvaluation columns added:")
            logger.info(f"  • evaluation_score: Numerical score (0-10)")
            logger.info(f"  • evaluation_recommendation: Fit level")
            logger.info(f"  • evaluation_overall_assessment: Overall assessment")
            logger.info(f"  • evaluation_can_deliver_6m: Can deliver in 6 months")
            logger.info(f"  • evaluation_confidence: Confidence level")
            logger.info(f"  • evaluation_selection_keywords: Selection keywords")
            logger.info(f"  • evaluation_quantifiable_highlights: Quantifiable highlights")
            logger.info(f"  • evaluation_strengths: Strengths")
            logger.info(f"  • evaluation_gaps: Gaps")
            logger.info(f"  • evaluation_technical_skills: Technical skills")
            logger.info(f"  • evaluation_research_potential: Research potential")
            logger.info(f"  • evaluation_academic_rating: Academic rating")
            logger.info(f"  • evaluation_research_rating: Research rating")
            logger.info(f"  • evaluation_technical_rating: Technical rating")
            logger.info(f"  • evaluation_projects_rating: Projects rating")
            logger.info(f"  • evaluation_academic_score: Academic score (0-2.0)")
            logger.info(f"  • evaluation_academic_justification: Academic justification")
            logger.info(f"  • evaluation_research_score: Research score (0-2.5)")
            logger.info(f"  • evaluation_research_justification: Research justification")
            logger.info(f"  • evaluation_technical_score: Technical score (0-3.0)")
            logger.info(f"  • evaluation_technical_justification: Technical justification")
            logger.info(f"  • evaluation_projects_score: Projects score (0-2.0)")
            logger.info(f"  • evaluation_projects_justification: Projects justification")
            logger.info(f"  • evaluation_raw_json: Raw JSON response")
            logger.info(f"  • evaluation_timestamp: Timestamp")
            
        except Exception as e:
            logger.error(f"Error saving final results: {e}")
            import traceback
            logger.error(traceback.format_exc())

def main():
    """Main function to run resume evaluation."""
    # Configuration
    excel_path = "/Users/arpit.katiyar/Documents/work/resume_scanner/data/AI Labs Screening Database_with_paths.xlsx"
    resume_texts_dir = "extracted_texts_5_jan"
    prompt_file = "evaluation_prompt.txt"
    model_name = "gpt-4o"  # Options: "claude", "gpt-4o", "gpt-o3-mini"
    output_file = "resume_evaluations_5_jan.xlsx"
    json_output_dir = "evaluation_results_5_jan"
    max_retries = 10  # Maximum retry attempts for LLM calls
    
    print("="*70)
    print("SERVICENOW ACADEMY APPLIED LAB - RESUME EVALUATOR")
    print("="*70)
    print(f"Excel file: {excel_path}")
    print(f"Resume texts: {resume_texts_dir}/")
    print(f"Prompt file: {prompt_file}")
    print(f"LLM Model: {model_name}")
    print(f"Output file: {output_file}")
    print(f"JSON output: {json_output_dir}/")
    print(f"Max retries: {max_retries}")
    print(f"\n💾 Progress will be saved after each evaluation")
    print("="*70)
    
    # Initialize judge
    judge = ResumeJudge(
        excel_path=excel_path,
        resume_texts_directory=resume_texts_dir,
        prompt_file=prompt_file,
        model_name=model_name,
        output_file=output_file,
        json_output_dir=json_output_dir,
        max_retries=max_retries
    )
    
    # Evaluate candidates
    print("\nStarting evaluation process...\n")
    results_df = judge.evaluate_candidates()
    
    # Save final results with all sheets
    if not results_df.empty:
        judge.save_results(results_df)
        
        # Print top candidates
        print("\n" + "="*70)
        print("TOP 10 CANDIDATES")
        print("="*70)
        top_10 = results_df.head(10)
        for idx, row in top_10.iterrows():
            name = row.get('Name', row.get('name', 'Unknown'))
            score = row.get('evaluation_score', 0)
            recommendation = row.get('evaluation_recommendation', 'N/A')
            print(f"{idx+1}. {name}: {score}/10 - {recommendation}")
        print("="*70)
    else:
        print("\n✗ No candidates were evaluated. Please check your data.")


if __name__ == "__main__":
    main()
