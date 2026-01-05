import os
import re
import requests
from pathlib import Path
from typing import Optional
import logging

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class DriveDownloader:
    """Download PDF files from Google Drive links."""
    
    def __init__(self, save_directory: str = "downloaded_pdfs"):
        """
        Initialize the DriveDownloader.
        
        Args:
            save_directory: Directory where PDFs will be saved
        """
        self.save_directory = Path(save_directory)
        self.save_directory.mkdir(parents=True, exist_ok=True)
        logger.info(f"Save directory set to: {self.save_directory.absolute()}")
    
    def extract_file_id(self, drive_link: str) -> Optional[str]:
        """
        Extract file ID from various Google Drive URL formats.
        
        Supports formats:
        - https://drive.google.com/file/d/FILE_ID/view
        - https://drive.google.com/open?id=FILE_ID
        - https://drive.google.com/uc?id=FILE_ID
        - Direct FILE_ID
        
        Args:
            drive_link: Google Drive URL or file ID
            
        Returns:
            Extracted file ID or None if not found
        """
        # Pattern 1: /file/d/FILE_ID/
        pattern1 = r'/file/d/([a-zA-Z0-9_-]+)'
        match = re.search(pattern1, drive_link)
        if match:
            return match.group(1)
        
        # Pattern 2: ?id=FILE_ID or &id=FILE_ID
        pattern2 = r'[?&]id=([a-zA-Z0-9_-]+)'
        match = re.search(pattern2, drive_link)
        if match:
            return match.group(1)
        
        # Pattern 3: Assume it's already a file ID
        if re.match(r'^[a-zA-Z0-9_-]+$', drive_link):
            return drive_link
        
        logger.error(f"Could not extract file ID from: {drive_link}")
        return None
    
    def download_pdf(self, drive_link: str, filename: Optional[str] = None) -> Optional[str]:
        """
        Download a PDF file from Google Drive.
        
        Args:
            drive_link: Google Drive URL or file ID
            filename: Optional custom filename (without extension)
            
        Returns:
            Path to the downloaded file or None if download failed
        """
        file_id = self.extract_file_id(drive_link)
        if not file_id:
            logger.error("Failed to extract file ID from the provided link")
            return None
        
        # Construct download URL
        download_url = f"https://drive.google.com/uc?export=download&id={file_id}"
        
        try:
            logger.info(f"Downloading file with ID: {file_id}")
            
            # Start session to handle large files
            session = requests.Session()
            response = session.get(download_url, stream=True)
            
            # Handle confirmation token for large files
            if 'download_warning' in response.cookies or 'confirm' in response.text:
                # Get confirmation token
                for key, value in response.cookies.items():
                    if key.startswith('download_warning'):
                        download_url = f"{download_url}&confirm={value}"
                        response = session.get(download_url, stream=True)
                        break
            
            response.raise_for_status()
            
            # Determine filename
            if filename:
                save_filename = f"{filename}.pdf"
            else:
                # Try to get filename from Content-Disposition header
                content_disposition = response.headers.get('Content-Disposition', '')
                if 'filename=' in content_disposition:
                    save_filename = content_disposition.split('filename=')[1].strip('"\'')
                else:
                    save_filename = f"{file_id}.pdf"
            
            # Ensure .pdf extension
            if not save_filename.lower().endswith('.pdf'):
                save_filename += '.pdf'
            
            save_path = self.save_directory / save_filename
            
            # Download and save file
            with open(save_path, 'wb') as f:
                for chunk in response.iter_content(chunk_size=8192):
                    if chunk:
                        f.write(chunk)
            
            file_size = os.path.getsize(save_path)
            logger.info(f"Successfully downloaded: {save_filename} ({file_size} bytes)")
            logger.info(f"Saved to: {save_path.absolute()}")
            
            return str(save_path.absolute())
            
        except requests.exceptions.RequestException as e:
            logger.error(f"Error downloading file: {e}")
            return None
        except Exception as e:
            logger.error(f"Unexpected error: {e}")
            return None
    
    def download_multiple_pdfs(self, drive_links: list, filenames: Optional[list] = None) -> list:
        """
        Download multiple PDF files from Google Drive.
        
        Args:
            drive_links: List of Google Drive URLs or file IDs
            filenames: Optional list of custom filenames (without extensions)
            
        Returns:
            List of paths to successfully downloaded files
        """
        downloaded_files = []
        
        if filenames and len(filenames) != len(drive_links):
            logger.warning("Number of filenames doesn't match number of links. Using auto-generated names.")
            filenames = None
        
        for i, link in enumerate(drive_links):
            filename = filenames[i] if filenames else None
            result = self.download_pdf(link, filename)
            if result:
                downloaded_files.append(result)
        
        logger.info(f"Downloaded {len(downloaded_files)} out of {len(drive_links)} files")
        return downloaded_files


def main():
    """Example usage of the DriveDownloader."""
    # Initialize downloader
    downloader = DriveDownloader(save_directory="downloaded_pdfs")
    
    # Example 1: Download a single PDF
    drive_link = "https://drive.google.com/file/d/YOUR_FILE_ID/view"
    downloaded_path = downloader.download_pdf(drive_link, filename="resume_1")
    
    if downloaded_path:
        print(f"✓ File downloaded successfully: {downloaded_path}")
    else:
        print("✗ Download failed")
    
    # Example 2: Download multiple PDFs
    drive_links = [
        "https://drive.google.com/file/d/FILE_ID_1/view",
        "https://drive.google.com/file/d/FILE_ID_2/view",
        "FILE_ID_3"  # Direct file ID also works
    ]
    
    filenames = ["resume_1", "resume_2", "resume_3"]
    downloaded_files = downloader.download_multiple_pdfs(drive_links, filenames)
    
    print(f"\nDownloaded {len(downloaded_files)} files:")
    for file_path in downloaded_files:
        print(f"  - {file_path}")


if __name__ == "__main__":
    main()
    from drive_pdf_downloader import DriveDownloader

    # Initialize the downloader
    downloader = DriveDownloader(save_directory="downloaded_pdfs")

    # Download the PDF
    drive_link = "https://drive.google.com/file/d/1Iv8S-9Futvhm7NJ5QeN4R1OwN9pK0M75/view?usp=drivesdk" 
    downloaded_path = downloader.download_pdf(drive_link, filename="resume")

    if downloaded_path:
        print(f"✓ File downloaded successfully: {downloaded_path}")
    else:
        print("✗ Download failed")