# Copy EXIF GUI

Simple Tkinter desktop app that copies GPS and date-related EXIF tags from a “metadata source” photo folder to a “metadata destination” (your film scans) one-by-one in filename order. Handy when you want a full roll of film to inherit the same metadata as the reference shots from an iPhone.

## Requirements
- Python 3.9+ with Tkinter support (`tk==8.6.15`, install via `pip install -r requirements.txt`)
- [ExifTool](https://exiftool.org/) command-line utility (`brew install exiftool`)

## Setup
```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Prepare Your Folders
1. Create a **metadata source** folder that holds the donor photos (e.g., iPhone shots). Make sure filenames are already in the desired order (1, 2, 3 …).
2. Create a **metadata destination** folder that holds the target photos (e.g., film scans). Filenames must match 1:1 by order with the source folder because the tool pairs them strictly by sorted filename.
3. Supported extensions include JPG/JPEG, TIFF, PNG, HEIC, DNG, and common RAW formats (NEF, ARW, CR2, etc.).

## Usage
1. Run the GUI:
   ```bash
   python copy_exif_gui.py
   ```
2. Choose the source and destination folders inside the app.
3. Optionally toggle:
   - **Dry run** to log commands without writing changes.
   - **Match file modification time** so the filesystem timestamp also mirrors `DateTimeOriginal`.
4. Click **Preview Pairs** to confirm the 1:1 matches.
5. Click **Start** to copy:
   - GPS coordinates (`GPS:*`)
   - EXIF timestamps (DateTimeOriginal, CreateDate, ModifyDate)
   - Optional filesystem modified time (if the checkbox is enabled)

The log panel reports successes, warnings, and errors; the progress bar shows how many pairs are done. If the source/destination counts differ, extra files are skipped.

## Before & After
Use these slots to showcase how the metadata changes after running the tool:

![Film metadata before](img/film.png)

![Film metadata after](img/iphone.png)

