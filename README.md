# Resume Scanner - PDF Downloader

This module provides functionality to download PDF files from Google Drive links.

## Installation

Install the required dependencies:

```bash
pip install -r requirements.txt
```

## Usage

### Basic Usage

```python
from drive_pdf_downloader import DriveDownloader

# Initialize the downloader
downloader = DriveDownloader(save_directory="downloaded_pdfs")

# Download a single PDF
drive_link = "https://drive.google.com/file/d/YOUR_FILE_ID/view"
downloaded_path = downloader.download_pdf(drive_link, filename="my_resume")

if downloaded_path:
    print(f"File downloaded to: {downloaded_path}")
```

### Download Multiple PDFs

```python
from drive_pdf_downloader import DriveDownloader

downloader = DriveDownloader(save_directory="downloaded_pdfs")

# List of Google Drive links
drive_links = [
    "https://drive.google.com/file/d/FILE_ID_1/view",
    "https://drive.google.com/file/d/FILE_ID_2/view",
    "FILE_ID_3"  # Direct file ID also works
]

# Optional: Provide custom filenames
filenames = ["resume_1", "resume_2", "resume_3"]

# Download all files
downloaded_files = downloader.download_multiple_pdfs(drive_links, filenames)

print(f"Downloaded {len(downloaded_files)} files")
```

### Supported URL Formats

The downloader supports various Google Drive URL formats:

- `https://drive.google.com/file/d/FILE_ID/view`
- `https://drive.google.com/open?id=FILE_ID`
- `https://drive.google.com/uc?id=FILE_ID`
- Direct `FILE_ID`

## Features

- ✅ Download PDF files from Google Drive links
- ✅ Support for multiple URL formats
- ✅ Handle large files with confirmation tokens
- ✅ Custom filename support
- ✅ Batch download multiple files
- ✅ Comprehensive error handling and logging
- ✅ Automatic directory creation

## Running the Example

To run the example in the script:

```bash
python drive_pdf_downloader.py
```

**Note:** Replace `YOUR_FILE_ID` with actual Google Drive file IDs in the `main()` function.

## File Permissions

Make sure the Google Drive files are set to "Anyone with the link can view" for the download to work properly.

## Output

Downloaded PDFs will be saved in the specified directory (default: `downloaded_pdfs/`) with detailed logging of the download process.
