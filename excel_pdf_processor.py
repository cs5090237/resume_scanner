import os
import re
import pandas as pd
import requests
from pathlib import Path
from typing import Optional
import logging

# Configure logging - only show errors
logging.basicConfig(
    level=logging.ERROR,
    format='%(message)s'
)
logger = logging.getLogger(__name__)


class ExcelPDFProcessor:
    """Process Excel files and download PDFs from Google Drive links."""
    
    def __init__(self, excel_folder: str = "data", save_directory: str = "downloaded_pdfs"):
        """
        Initialize the processor.
        
        Args:
            excel_folder: Folder containing Excel files
            save_directory: Directory where PDFs will be saved
        """
        self.excel_folder = Path(excel_folder)
        self.save_directory = Path(save_directory)
        self.save_directory.mkdir(parents=True, exist_ok=True)
    
    def extract_file_id(self, drive_link: str) -> Optional[str]:
        """
        Extract file ID from various Google Drive URL formats.
        
        Args:
            drive_link: Google Drive URL or file ID
            
        Returns:
            Extracted file ID or None if not found
        """
        if pd.isna(drive_link) or not isinstance(drive_link, str):
            return None
        
        # Skip folder links specifically
        if '/folders/' in drive_link:
            return None
        
        # Skip non-Google Drive links (SharePoint, etc.)
        if 'sharepoint.com' in drive_link or 'onedrive' in drive_link:
            return None
            
        # Pattern 1: /file/d/FILE_ID/ (Google Drive)
        pattern1 = r'/file/d/([a-zA-Z0-9_-]+)'
        match = re.search(pattern1, drive_link)
        if match:
            return match.group(1)
        
        # Pattern 2: /document/d/FILE_ID/ (Google Docs)
        pattern2 = r'/document/d/([a-zA-Z0-9_-]+)'
        match = re.search(pattern2, drive_link)
        if match:
            return match.group(1)
        
        # Pattern 3: /spreadsheets/d/FILE_ID/ (Google Sheets)
        pattern3 = r'/spreadsheets/d/([a-zA-Z0-9_-]+)'
        match = re.search(pattern3, drive_link)
        if match:
            return match.group(1)
        
        # Pattern 4: /presentation/d/FILE_ID/ (Google Slides)
        pattern4 = r'/presentation/d/([a-zA-Z0-9_-]+)'
        match = re.search(pattern4, drive_link)
        if match:
            return match.group(1)
        
        # Pattern 5: ?id=FILE_ID or &id=FILE_ID
        pattern5 = r'[?&]id=([a-zA-Z0-9_-]+)'
        match = re.search(pattern5, drive_link)
        if match:
            return match.group(1)
        
        # Pattern 6: Assume it's already a file ID
        if re.match(r'^[a-zA-Z0-9_-]+$', drive_link):
            return drive_link
        
        # Fallback: Extract everything after the last / and before any ? or #
        if '/' in drive_link:
            clean_link = drive_link.split('?')[0].split('#')[0]
            parts = clean_link.rstrip('/').split('/')
            if parts:
                potential_id = parts[-1]
                if re.match(r'^[a-zA-Z0-9_-]+$', potential_id) and len(potential_id) > 10:
                    return potential_id
        
        return None
    
    def is_google_doc(self, drive_link: str) -> bool:
        """
        Check if the link is a Google Docs/Sheets/Slides document.
        
        Args:
            drive_link: Google Drive URL
            
        Returns:
            True if it's a Google Docs/Sheets/Slides link
        """
        if pd.isna(drive_link) or not isinstance(drive_link, str):
            return False
        
        return any(pattern in drive_link for pattern in ['/document/', '/spreadsheets/', '/presentation/'])
    
    def download_pdf(self, file_id: str, filename: str, sheet_folder: Path, is_doc: bool = False, drive_link: str = "") -> Optional[str]:
        """
        Download a PDF file from Google Drive.
        
        Args:
            file_id: Google Drive file ID
            filename: Filename to save (without extension)
            sheet_folder: Folder path for the current sheet
            is_doc: Whether this is a Google Doc/Sheet/Slide (needs export)
            drive_link: Original drive link for error reporting
            
        Returns:
            Path to the downloaded file or None if download failed
        """
        save_filename = f"{filename}.pdf"
        save_path = sheet_folder / save_filename
        
        # Check if file already exists
        if save_path.exists():
            return str(save_path.absolute())
        
        # Use export endpoint for Google Docs/Sheets/Slides
        if is_doc:
            download_url = f"https://docs.google.com/document/d/{file_id}/export?format=pdf"
        else:
            download_url = f"https://drive.google.com/uc?export=download&id={file_id}"
        
        try:
            session = requests.Session()
            response = session.get(download_url, stream=True, allow_redirects=True)
            
            # Handle confirmation token for large files
            if not is_doc and ('download_warning' in response.cookies or 'confirm' in response.text):
                for key, value in response.cookies.items():
                    if key.startswith('download_warning'):
                        download_url = f"{download_url}&confirm={value}"
                        response = session.get(download_url, stream=True)
                        break
            
            response.raise_for_status()
            
            # Check if we got HTML error page instead of PDF
            content_type = response.headers.get('Content-Type', '')
            if 'text/html' in content_type and not is_doc:
                print(f"✗ FAILED [{filename}]: {drive_link} - Received HTML instead of PDF (file may not be publicly accessible)")
                return None
            
            # Download and save file
            with open(save_path, 'wb') as f:
                for chunk in response.iter_content(chunk_size=8192):
                    if chunk:
                        f.write(chunk)
            
            file_size = os.path.getsize(save_path)
            
            # Verify it's actually a PDF
            with open(save_path, 'rb') as f:
                header = f.read(4)
                if header != b'%PDF':
                    os.remove(save_path)
                    print(f"✗ FAILED [{filename}]: {drive_link} - Downloaded file is not a valid PDF")
                    return None
            
            return str(save_path.absolute())
            
        except requests.exceptions.RequestException as e:
            print(f"✗ FAILED [{filename}]: {drive_link} - {e}")
            return None
        except Exception as e:
            print(f"✗ FAILED [{filename}]: {drive_link} - Unexpected error: {e}")
            return None
    
    def find_identifier_column(self, df: pd.DataFrame) -> Optional[str]:
        """Find the identifier column (Roll Number, Phone Number, or Contact Number)."""
        identifier_patterns = [
            'roll number', 'rollnumber', 'roll_number', 'roll no', 'rollno',
            'phone number', 'phonenumber', 'phone_number', 'phone no', 'phoneno',
            'contact number', 'contactnumber', 'contact_number', 'contact no', 'contactno',
            'mobile', 'mobile number', 'mobilenumber', 'mobile_number'
        ]
        
        for col in df.columns:
            col_lower = str(col).lower().strip()
            if col_lower in identifier_patterns:
                return col
        
        return None
    
    def find_drive_link_column(self, df: pd.DataFrame) -> Optional[str]:
        """Find the column containing Google Drive links."""
        link_patterns = [
            'drive link', 'drivelink', 'drive_link', 'google drive', 'googledrive',
            'link', 'url', 'resume link', 'resumelink', 'resume_link',
            'cv link', 'cvlink', 'cv_link', 'pdf link', 'pdflink', 'pdf_link'
        ]
        
        for col in df.columns:
            col_lower = str(col).lower().strip()
            if col_lower in link_patterns:
                return col
        
        for col in df.columns:
            sample_values = df[col].dropna().head(10).astype(str)
            if any('drive.google.com' in str(val) for val in sample_values):
                return col
        
        return None
    
    def sanitize_folder_name(self, name: str) -> str:
        """Sanitize folder name by removing invalid characters."""
        sanitized = re.sub(r'[<>:"/\\|?*]', '_', name)
        sanitized = sanitized.strip('. ')
        return sanitized
    
    def process_excel_file(self, excel_path: Path) -> dict:
        """Process an Excel file and download all PDFs."""
        stats = {
            'total_sheets': 0,
            'total_rows': 0,
            'successful_downloads': 0,
            'failed_downloads': 0,
            'skipped_rows': 0,
            'already_exists': 0
        }
        
        try:
            excel_file = pd.ExcelFile(excel_path)
            stats['total_sheets'] = len(excel_file.sheet_names)
            
            updated_sheets = {}
            
            for sheet_name in excel_file.sheet_names:
                sanitized_sheet_name = self.sanitize_folder_name(sheet_name)
                sheet_folder = self.save_directory / sanitized_sheet_name
                sheet_folder.mkdir(parents=True, exist_ok=True)
                
                df = pd.read_excel(excel_path, sheet_name=sheet_name)
                
                if 'PDF Path' not in df.columns:
                    df['PDF Path'] = ''
                
                if 'Download Status' not in df.columns:
                    df['Download Status'] = ''
                
                identifier_col = self.find_identifier_column(df)
                drive_link_col = self.find_drive_link_column(df)
                
                if not drive_link_col:
                    updated_sheets[sheet_name] = df
                    continue
                
                for idx, row in df.iterrows():
                    stats['total_rows'] += 1
                    
                    drive_link = row.get(drive_link_col)
                    
                    if pd.isna(drive_link) or not drive_link:
                        df.at[idx, 'Download Status'] = 'No Link'
                        stats['skipped_rows'] += 1
                        continue
                    
                    file_id = self.extract_file_id(str(drive_link))
                    if not file_id:
                        print(f"✗ FAILED [{sheet_name}]: {drive_link} - Could not extract file ID")
                        df.at[idx, 'Download Status'] = 'Invalid Link'
                        stats['failed_downloads'] += 1
                        continue
                    
                    if identifier_col:
                        identifier = row.get(identifier_col)
                        if pd.notna(identifier):
                            filename = str(identifier).strip()
                        else:
                            filename = f"row_{idx + 2}"
                    else:
                        filename = f"row_{idx + 2}"
                    
                    filename = re.sub(r'[<>:"/\\|?*]', '_', filename)
                    
                    save_path = sheet_folder / f"{filename}.pdf"
                    if save_path.exists():
                        df.at[idx, 'PDF Path'] = str(save_path.absolute())
                        df.at[idx, 'Download Status'] = 'Already Exists'
                        stats['already_exists'] += 1
                        stats['successful_downloads'] += 1
                        continue
                    
                    is_doc = self.is_google_doc(str(drive_link))
                    result = self.download_pdf(file_id, filename, sheet_folder, is_doc, str(drive_link))
                    
                    if result:
                        df.at[idx, 'PDF Path'] = result
                        df.at[idx, 'Download Status'] = 'Downloaded'
                        stats['successful_downloads'] += 1
                    else:
                        df.at[idx, 'Download Status'] = 'Download Failed'
                        stats['failed_downloads'] += 1
                
                updated_sheets[sheet_name] = df
            
            output_path = excel_path.parent / f"{excel_path.stem}_with_paths{excel_path.suffix}"
            with pd.ExcelWriter(output_path, engine='openpyxl') as writer:
                for sheet_name, df in updated_sheets.items():
                    df.to_excel(writer, sheet_name=sheet_name, index=False)
            
            return stats
            
        except Exception as e:
            logger.error(f"Error processing Excel file: {e}")
            return stats
    
    def process_all_excel_files(self) -> dict:
        """Process all Excel files in the excel folder."""
        excel_files = list(self.excel_folder.glob("*.xlsx")) + list(self.excel_folder.glob("*.xls"))
        excel_files = [f for f in excel_files if '_with_paths' not in f.stem]
        
        if not excel_files:
            return {}
        
        overall_stats = {
            'total_files': len(excel_files),
            'total_sheets': 0,
            'total_rows': 0,
            'successful_downloads': 0,
            'failed_downloads': 0,
            'skipped_rows': 0,
            'already_exists': 0
        }
        
        for excel_file in excel_files:
            stats = self.process_excel_file(excel_file)
            
            overall_stats['total_sheets'] += stats.get('total_sheets', 0)
            overall_stats['total_rows'] += stats.get('total_rows', 0)
            overall_stats['successful_downloads'] += stats.get('successful_downloads', 0)
            overall_stats['failed_downloads'] += stats.get('failed_downloads', 0)
            overall_stats['skipped_rows'] += stats.get('skipped_rows', 0)
            overall_stats['already_exists'] += stats.get('already_exists', 0)
        
        return overall_stats


def main():
    """Main function to process Excel files and download PDFs."""
    processor = ExcelPDFProcessor(excel_folder="data", save_directory="downloaded_pdfs")
    stats = processor.process_all_excel_files()
    
    print("\n" + "="*60)
    print("SUMMARY")
    print("="*60)
    print(f"Total Excel files processed: {stats.get('total_files', 0)}")
    print(f"Total sheets processed: {stats.get('total_sheets', 0)}")
    print(f"Total rows processed: {stats.get('total_rows', 0)}")
    print(f"✓ Successful downloads: {stats.get('successful_downloads', 0)}")
    print(f"  ⊙ Already existed: {stats.get('already_exists', 0)}")
    print(f"✗ Failed downloads: {stats.get('failed_downloads', 0)}")
    print(f"⊘ Skipped rows (no link): {stats.get('skipped_rows', 0)}")
    print("="*60)


if __name__ == "__main__":
    main()
