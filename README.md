# Customizable Video Contact Sheets

A high-performance contact sheet generator with flexible configuration.

![Example contact sheet](example_contact_sheet.jpg)

## Requirements

- Python 3.8+
- FFmpeg (must be in PATH)
- Pillow
- tqdm

## Installation

1. Install FFmpeg:
   - Windows: Download from https://ffmpeg.org/download.html and add to PATH
   - macOS: `brew install ffmpeg`
   - Linux: `sudo apt install ffmpeg`

2. Install Python dependencies:
   ```bash
   pip install -r requirements.txt
   ```

## Quick Start

```bash
# Process a single video file
python contact_sheet.py /path/to/video.mp4

# Process all videos in a folder with default settings (30 frames per video)
python contact_sheet.py /path/to/videos

# Process recursively through all subdirectories
python contact_sheet.py /path/to/videos --recursive

# Extract 20 frames per video
python contact_sheet.py /path/to/videos --count 20

# Extract a frame every 5 seconds
python contact_sheet.py /path/to/videos --interval 5
```

## CLI Reference

```
usage: contact_sheet [-h] [--count COUNT] [--interval INTERVAL] [--recursive]
                     [--height HEIGHT] [--columns COLUMNS] [--quality QUALITY]
                     [--workers WORKERS] [--start-offset START_OFFSET]
                     [--output-folder OUTPUT_FOLDER] [--log]
                     paths [paths ...]
```

### Positional Arguments

| Argument | Description |
|----------|-------------|
| `paths` | One or more paths to video files or directories |

### Options

| Option | Default | Description |
|--------|---------|-------------|
| `--count` | 30 | Number of frames to extract |
| `--interval` | None | Seconds between frames (overrides count mode) |
| `--recursive`, `-r` | False | Recursively scan directories for videos |
| `--height` | 360 | Thumbnail height in pixels |
| `--columns` | 5 | Number of columns in the grid |
| `--quality` | 75 | JPEG quality 1-100 |
| `--workers` | 4 | Number of parallel workers |
| `--start-offset` | 0 | Skip first N seconds of video |
| `--output-folder` | output | Output folder name |
| `--log` | False | Write a log file of processed videos |

### Extraction Modes

**Count Mode** (default): Extracts a fixed number of frames evenly distributed across the video. Uses fast seeking for optimal performance.

```bash
python contact_sheet.py /videos --count 30
```

**Interval Mode**: Extracts frames at a fixed time interval.

```bash
python contact_sheet.py /videos --interval 5
```

**Combined Mode**: Extracts frames at a fixed interval, but requires a minimum frame count. If the video is too short to produce the requested count at the given interval, it will be skipped with a warning.

```bash
python contact_sheet.py /videos --count 30 --interval 10
```

## Default Configuration

These values can be edited at the top of `contact_sheet.py`:

| Setting | Default | Description |
|---------|---------|-------------|
| `DEFAULT_COUNT` | 30 | Default number of screenshots |
| `DEFAULT_HEIGHT` | 360 | Thumbnail height in pixels |
| `DEFAULT_COLUMNS` | 5 | Grid columns |
| `DEFAULT_QUALITY` | 75 | JPEG quality (1-100) |
| `DEFAULT_WORKERS` | 4 | Parallel workers |
| `DEFAULT_START_OFFSET` | 0 | Skip first N seconds |
| `OUTPUT_FOLDER_NAME` | output | Output folder name |
| `SUPPORTED_EXTS` | .mp4, .mkv, .avi, .mov | Supported video formats |

## Output

Contact sheets are saved in an `output` folder (configurable) within the same directory as the source videos.

| Video | Output |
|-------|--------|
| `/videos/movie.mp4` | `/videos/output/movie_contact.jpg` |
| `/videos/long_video.mp4` | `/videos/output/long_video_contact.jpg`, `long_video_contact_part2.jpg`, ... |

For very long videos that would exceed image dimension limits, the contact sheet is automatically split into multiple parts.

## Performance

- **BMP format**: Frames are extracted as uncompressed BMP files for speed, then deleted after processing.
- **Fast seeking**: Count mode uses input seeking (`-ss` before `-i`) for faster frame extraction.
- **Parallel processing**: Use `--workers` to process multiple videos simultaneously.
- **Skip existing**: Videos with existing contact sheets are automatically skipped.

## Troubleshooting

### FFmpeg not found

Ensure FFmpeg is installed and in your PATH:

```bash
ffmpeg -version
```

If this fails, FFmpeg is not properly installed or not in PATH.

### Permission denied

Ensure you have write permissions to the output folder. On Windows, try running as administrator. On Linux/macOS, check folder permissions.

### Out of memory

For large videos or high frame counts, try:
- Reducing `--height`
- Reducing `--workers`
- Reducing `--count`

## License

MIT License. See LICENSE file for details.
