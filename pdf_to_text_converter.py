import os
import pandas as pd
import pdfplumber
from pathlib import Path
from typing import Optional, Dict, List
import logging
import re

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class PDFToTextConverter:
    """Convert PDFs to text/markdown files with advanced formatting options."""
    
    def __init__(self, excel_path: str, output_directory: str = "extracted_texts", 
                 output_format: str = "markdown", extract_tables: bool = True,
                 preserve_layout: bool = True):
        """
        Initialize the PDF to text converter.
        
        Args:
            excel_path: Path to the Excel file containing PDF paths
            output_directory: Directory where text files will be saved
            output_format: Output format - 'markdown', 'txt', or 'html' (default: 'markdown')
            extract_tables: Whether to extract and format tables (default: True)
            preserve_layout: Whether to preserve text layout and spacing (default: True)
        """
        self.excel_path = Path(excel_path)
        self.output_directory = Path(output_directory)
        self.output_directory.mkdir(parents=True, exist_ok=True)
        self.output_format = output_format.lower()
        self.extract_tables = extract_tables
        self.preserve_layout = preserve_layout
        logger.info(f"Output directory set to: {self.output_directory.absolute()}")
        logger.info(f"Output format: {self.output_format}")
    
    def detect_headings(self, text: str) -> str:
        """
        Detect and format headings in markdown.
        
        Args:
            text: Input text
            
        Returns:
            Text with markdown headings
        """
        if self.output_format != "markdown":
            return text
        
        lines = text.split('\n')
        formatted_lines = []
        
        for line in lines:
            stripped = line.strip()
            
            # Common resume section headings
            heading_patterns = [
                r'^(EDUCATION|EXPERIENCE|SKILLS|PROJECTS|CERTIFICATIONS?|ACHIEVEMENTS?|'
                r'SUMMARY|OBJECTIVE|PROFILE|CONTACT|LANGUAGES?|INTERESTS?|PUBLICATIONS?|'
                r'AWARDS?|VOLUNTEER|REFERENCES?)$',
                r'^(Education|Experience|Skills|Projects|Certifications?|Achievements?|'
                r'Summary|Objective|Profile|Contact|Languages?|Interests?|Publications?|'
                r'Awards?|Volunteer|References)$'
            ]
            
            is_heading = False
            for pattern in heading_patterns:
                if re.match(pattern, stripped, re.IGNORECASE):
                    formatted_lines.append(f"\n### {stripped}\n")
                    is_heading = True
                    break
            
            if not is_heading:
                formatted_lines.append(line)
        
        return '\n'.join(formatted_lines)
    
    def format_table_as_markdown(self, table: List[List]) -> str:
        """
        Format a table as markdown with improved handling.
        
        Args:
            table: List of lists representing table rows
            
        Returns:
            Markdown formatted table string
        """
        if not table or len(table) < 1:
            return ""
        
        # Clean up None values and empty cells
        cleaned_table = []
        for row in table:
            cleaned_row = [str(cell).strip() if cell is not None and str(cell).strip() else "" for cell in row]
            # Skip completely empty rows
            if any(cleaned_row):
                cleaned_table.append(cleaned_row)
        
        if len(cleaned_table) < 2:
            # If only one row, treat it as a header with no data
            return ""
        
        # Ensure all rows have the same number of columns
        max_cols = max(len(row) for row in cleaned_table)
        for row in cleaned_table:
            while len(row) < max_cols:
                row.append("")
        
        # Create markdown table
        markdown = "\n"
        
        # Header row
        markdown += "| " + " | ".join(cleaned_table[0]) + " |\n"
        
        # Separator row
        markdown += "| " + " | ".join(["---"] * len(cleaned_table[0])) + " |\n"
        
        # Data rows
        for row in cleaned_table[1:]:
            markdown += "| " + " | ".join(row[:max_cols]) + " |\n"
        
        markdown += "\n"
        return markdown
    
    def format_table_as_text(self, table: List[List]) -> str:
        """
        Format a table as aligned text with better spacing.
        
        Args:
            table: List of lists representing table rows
            
        Returns:
            Text formatted table string
        """
        if not table:
            return ""
        
        # Clean up None values
        cleaned_table = []
        for row in table:
            cleaned_row = [str(cell).strip() if cell is not None and str(cell).strip() else "" for cell in row]
            if any(cleaned_row):
                cleaned_table.append(cleaned_row)
        
        if not cleaned_table:
            return ""
        
        # Calculate column widths
        max_cols = max(len(row) for row in cleaned_table)
        col_widths = []
        
        for col_idx in range(max_cols):
            max_width = 0
            for row in cleaned_table:
                if col_idx < len(row):
                    max_width = max(max_width, len(row[col_idx]))
            col_widths.append(min(max_width, 60))  # Cap at 60 chars
        
        # Format table
        text = "\n"
        for row_idx, row in enumerate(cleaned_table):
            # Pad row if needed
            while len(row) < max_cols:
                row.append("")
            
            # Format row
            formatted_row = " | ".join(
                cell[:col_widths[i]].ljust(col_widths[i]) 
                for i, cell in enumerate(row)
            )
            text += formatted_row + "\n"
            
            # Add separator after header
            if row_idx == 0:
                separator = "-+-".join("-" * width for width in col_widths)
                text += separator + "\n"
        
        text += "\n"
        return text
    
    def format_table_as_html(self, table: List[List]) -> str:
        """
        Format a table as HTML.
        
        Args:
            table: List of lists representing table rows
            
        Returns:
            HTML formatted table string
        """
        if not table or len(table) < 1:
            return ""
        
        # Clean up None values
        cleaned_table = []
        for row in table:
            cleaned_row = [str(cell).strip() if cell is not None else "" for cell in row]
            if any(cleaned_row):
                cleaned_table.append(cleaned_row)
        
        if not cleaned_table:
            return ""
        
        html = '\n<table border="1" style="border-collapse: collapse; width: 100%;">\n'
        
        # Header row
        html += "  <thead>\n    <tr>\n"
        for cell in cleaned_table[0]:
            html += f'      <th style="padding: 8px; text-align: left;">{cell}</th>\n'
        html += "    </tr>\n  </thead>\n"
        
        # Data rows
        if len(cleaned_table) > 1:
            html += "  <tbody>\n"
            for row in cleaned_table[1:]:
                html += "    <tr>\n"
                for cell in row:
                    html += f'      <td style="padding: 8px;">{cell}</td>\n'
                html += "    </tr>\n"
            html += "  </tbody>\n"
        
        html += "</table>\n"
        return html
    
    def extract_text_with_layout(self, page) -> str:
        """
        Extract text while preserving layout using character positions.
        
        Args:
            page: pdfplumber page object
            
        Returns:
            Text with preserved layout
        """
        if not self.preserve_layout:
            return page.extract_text()
        
        # Use layout mode for better formatting
        text = page.extract_text(layout=True)
        return text if text else page.extract_text()
    
    def pdf_to_text(self, pdf_path: str) -> Optional[str]:
        """
        Extract text content from a PDF file with advanced formatting.
        
        Args:
            pdf_path: Path to the PDF file
            
        Returns:
            Extracted text or None if extraction failed
        """
        try:
            content = ""
            
            with pdfplumber.open(pdf_path) as pdf:
                # Add document header for HTML
                if self.output_format == "html":
                    content += '<!DOCTYPE html>\n<html>\n<head>\n'
                    content += '<meta charset="UTF-8">\n'
                    content += '<title>PDF Content</title>\n'
                    content += '<style>body { font-family: Arial, sans-serif; margin: 20px; line-height: 1.6; }</style>\n'
                    content += '</head>\n<body>\n'
                
                for page_num, page in enumerate(pdf.pages, 1):
                    # Add page header
                    if self.output_format == "markdown":
                        content += f"\n## Page {page_num}\n\n"
                    elif self.output_format == "html":
                        content += f'<h2>Page {page_num}</h2>\n'
                    else:
                        content += f"\n{'='*70}\n"
                        content += f"PAGE {page_num}\n"
                        content += f"{'='*70}\n\n"
                    
                    # Extract tables if enabled
                    if self.extract_tables:
                        tables = page.extract_tables()
                        
                        if tables:
                            # Add tables
                            for table_idx, table in enumerate(tables, 1):
                                if self.output_format == "markdown":
                                    content += f"#### Table {table_idx}\n"
                                    content += self.format_table_as_markdown(table)
                                elif self.output_format == "html":
                                    content += f'<h4>Table {table_idx}</h4>\n'
                                    content += self.format_table_as_html(table)
                                else:
                                    content += f"[Table {table_idx}]\n"
                                    content += self.format_table_as_text(table)
                            
                            # Extract text outside tables
                            page_text = self.extract_text_with_layout(page)
                            if page_text:
                                # Try to remove table content from text (approximate)
                                if self.output_format == "markdown":
                                    content += "\n#### Additional Content\n\n"
                                elif self.output_format == "html":
                                    content += '<div class="additional-content">\n<pre>\n'
                                else:
                                    content += "\n[Additional Text]\n\n"
                                
                                # Apply heading detection for markdown
                                if self.output_format == "markdown":
                                    page_text = self.detect_headings(page_text)
                                
                                content += page_text + "\n"
                                
                                if self.output_format == "html":
                                    content += '</pre>\n</div>\n'
                        else:
                            # No tables, just extract text
                            page_text = self.extract_text_with_layout(page)
                            if page_text:
                                if self.output_format == "html":
                                    content += '<pre>\n'
                                
                                # Apply heading detection for markdown
                                if self.output_format == "markdown":
                                    page_text = self.detect_headings(page_text)
                                
                                content += page_text + "\n"
                                
                                if self.output_format == "html":
                                    content += '</pre>\n'
                    else:
                        # Just extract text without table processing
                        page_text = self.extract_text_with_layout(page)
                        if page_text:
                            if self.output_format == "html":
                                content += '<pre>\n'
                            
                            # Apply heading detection for markdown
                            if self.output_format == "markdown":
                                page_text = self.detect_headings(page_text)
                            
                            content += page_text + "\n"
                            
                            if self.output_format == "html":
                                content += '</pre>\n'
                
                # Close HTML document
                if self.output_format == "html":
                    content += '</body>\n</html>\n'
            
            return content.strip()
            
        except Exception as e:
            logger.error(f"Error extracting text from {pdf_path}: {e}")
            return None
    
    def save_text_file(self, text: str, output_path: Path) -> bool:
        """
        Save extracted text to a file.
        
        Args:
            text: Text content to save
            output_path: Path where text file will be saved
            
        Returns:
            True if successful, False otherwise
        """
        try:
            with open(output_path, 'w', encoding='utf-8') as f:
                f.write(text)
            return True
        except Exception as e:
            logger.error(f"Error saving text file {output_path}: {e}")
            return False
    
    def find_pdf_path_column(self, df: pd.DataFrame) -> Optional[str]:
        """
        Find the column containing PDF file paths.
        
        Args:
            df: DataFrame to search
            
        Returns:
            Column name or None if not found
        """
        # Common patterns for PDF path columns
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
    
    def process_excel_file(self) -> Dict[str, int]:
        """
        Process the Excel file and convert all PDFs to text.
        
        Returns:
            Dictionary with processing statistics
        """
        stats = {
            'total_sheets': 0,
            'total_rows': 0,
            'successful_conversions': 0,
            'failed_conversions': 0,
            'skipped_rows': 0,
            'missing_files': 0
        }
        
        try:
            if not self.excel_path.exists():
                logger.error(f"Excel file not found: {self.excel_path}")
                return stats
            
            logger.info(f"Reading Excel file: {self.excel_path}")
            excel_file = pd.ExcelFile(self.excel_path)
            stats['total_sheets'] = len(excel_file.sheet_names)
            
            for sheet_name in excel_file.sheet_names:
                logger.info(f"\nProcessing sheet: {sheet_name}")
                df = pd.read_excel(excel_file, sheet_name=sheet_name)
                
                # Find the PDF path column
                pdf_path_col = self.find_pdf_path_column(df)
                
                if not pdf_path_col:
                    logger.warning(f"No PDF path column found in sheet '{sheet_name}'. Skipping...")
                    continue
                
                logger.info(f"Found PDF path column: '{pdf_path_col}'")
                
                # Create a subfolder for this sheet
                sheet_folder = self.output_directory / self.sanitize_folder_name(sheet_name)
                sheet_folder.mkdir(parents=True, exist_ok=True)
                
                # Process each row
                for idx, row in df.iterrows():
                    stats['total_rows'] += 1
                    pdf_path = row.get(pdf_path_col)
                    
                    # Skip if no path
                    if pd.isna(pdf_path) or not pdf_path:
                        stats['skipped_rows'] += 1
                        continue
                    
                    pdf_path = str(pdf_path).strip()
                    pdf_file = Path(pdf_path)
                    
                    # Check if file exists
                    if not pdf_file.exists():
                        logger.warning(f"✗ File not found: {pdf_path}")
                        stats['missing_files'] += 1
                        continue
                    
                    # Generate output filename
                    extension_map = {
                        "markdown": ".md",
                        "html": ".html",
                        "txt": ".txt"
                    }
                    extension = extension_map.get(self.output_format, ".txt")
                    output_filename = f"{pdf_file.stem}{extension}"
                    output_path = sheet_folder / output_filename
                    
                    # Skip if already converted
                    if output_path.exists():
                        logger.info(f"⊙ Already exists: {output_filename}")
                        continue
                    
                    # Extract text from PDF
                    logger.info(f"Converting: {pdf_file.name}")
                    text = self.pdf_to_text(pdf_path)
                    
                    if text:
                        # Save text file
                        if self.save_text_file(text, output_path):
                            logger.info(f"✓ Saved: {output_path.relative_to(self.output_directory)}")
                            stats['successful_conversions'] += 1
                        else:
                            stats['failed_conversions'] += 1
                    else:
                        logger.error(f"✗ Failed to extract text from: {pdf_file.name}")
                        stats['failed_conversions'] += 1
            
            return stats
            
        except Exception as e:
            logger.error(f"Error processing Excel file: {e}")
            return stats
    
    def sanitize_folder_name(self, name: str) -> str:
        """
        Sanitize folder name by removing invalid characters.
        
        Args:
            name: Original folder name
            
        Returns:
            Sanitized folder name
        """
        sanitized = re.sub(r'[<>:"/\\|?*]', '_', name)
        sanitized = sanitized.strip('. ')
        return sanitized


def main():
    """Main function to convert PDFs to text files."""
    # Path to the Excel file
    excel_path = "/Users/arpit.katiyar/Documents/work/resume_scanner/data/AI Labs Screening Database_with_paths.xlsx"
    
    # Initialize converter with enhanced options
    converter = PDFToTextConverter(
        excel_path=excel_path,
        output_directory="extracted_texts",
        output_format="txt",  # Options: "markdown", "txt", "html"
        extract_tables=True,  # Extract and format tables
        preserve_layout=True  # Preserve text layout and spacing
    )
    
    # Process the Excel file
    print("="*70)
    print("PDF TO TEXT CONVERTER - Enhanced Edition")
    print("="*70)
    print(f"Excel file: {excel_path}")
    print(f"Output directory: extracted_texts/")
    print(f"Output format: {converter.output_format.upper()}")
    print(f"Table extraction: {'✓ Enabled' if converter.extract_tables else '✗ Disabled'}")
    print(f"Layout preservation: {'✓ Enabled' if converter.preserve_layout else '✗ Disabled'}")
    print("="*70)
    
    stats = converter.process_excel_file()
    
    # Print summary
    print("\n" + "="*70)
    print("CONVERSION SUMMARY")
    print("="*70)
    print(f"Total sheets processed: {stats.get('total_sheets', 0)}")
    print(f"Total rows processed: {stats.get('total_rows', 0)}")
    print(f"✓ Successful conversions: {stats.get('successful_conversions', 0)}")
    print(f"✗ Failed conversions: {stats.get('failed_conversions', 0)}")
    print(f"⊘ Skipped rows (no path): {stats.get('skipped_rows', 0)}")
    print(f"⊗ Missing PDF files: {stats.get('missing_files', 0)}")
    print("="*70)
    
    if stats.get('successful_conversions', 0) > 0:
        extension_map = {
            "markdown": ".md",
            "html": ".html",
            "txt": ".txt"
        }
        ext = extension_map.get(converter.output_format, ".txt")
        print(f"\n✓ Files saved to: extracted_texts/ (format: {ext})")
        print(f"\nFeatures applied:")
        print(f"  • Table extraction and formatting")
        print(f"  • Layout preservation")
        if converter.output_format == "markdown":
            print(f"  • Automatic heading detection")
            print(f"  • Markdown table formatting")
        elif converter.output_format == "html":
            print(f"  • HTML table formatting")
            print(f"  • Styled output")


if __name__ == "__main__":
    main()
