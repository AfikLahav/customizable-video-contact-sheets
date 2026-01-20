#!/usr/bin/env python3
"""
Customizable Video Contact Sheets
A high-performance contact sheet generator with flexible configuration.

Usage:
    python contact_sheet.py /path/to/videos
    python contact_sheet.py /path/to/videos --count 20
    python contact_sheet.py /path/to/videos --interval 5
    python contact_sheet.py /path/to/videos --recursive
"""

import os
import sys
import argparse
import subprocess
import tempfile
from pathlib import Path
from queue import Queue
from threading import RLock
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime

from PIL import Image, ImageDraw, ImageFont
from tqdm import tqdm


# CONFIGURATION ---------------------------------------------------------------
# Edit these values to change the default behavior of the script.

DEFAULT_COUNT = 30              # Default number of screenshots per video
DEFAULT_HEIGHT = 360            # Thumbnail height in pixels
DEFAULT_COLUMNS = 5             # Grid columns
DEFAULT_QUALITY = 75            # JPEG quality (1-100)
DEFAULT_WORKERS = 4             # Parallel processing workers
DEFAULT_START_OFFSET = 0        # Skip first N seconds of video
OUTPUT_FOLDER_NAME = "output"   # Name of output folder created in each directory
SUPPORTED_EXTS = ('.mp4', '.mkv', '.avi', '.mov')

# Font configuration (falls back to default if not found)
FONT_PATH = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONT_SIZE = 30


# GLOBAL SETUP ----------------------------------------------------------------
tqdm.set_lock(RLock())

try:
    font = ImageFont.truetype(FONT_PATH, FONT_SIZE)
except Exception:
    font = ImageFont.load_default()


# -----------------------------------------------------------------------------
def parse_args():
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        prog="contact_sheet",
        description="A high-performance contact sheet generator with flexible configuration.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s /path/to/videos                    Process videos with default settings
  %(prog)s /path/to/videos --count 20         Extract 20 frames per video
  %(prog)s /path/to/videos --interval 5       Extract a frame every 5 seconds
  %(prog)s /path/to/videos --recursive        Process all subdirectories
  %(prog)s /path/to/videos --count 30 --interval 10
                                              Extract 30 frames, minimum 10s apart
"""
    )
    
    parser.add_argument(
        "paths",
        nargs="+",
        help="One or more paths to video files or directories"
    )
    parser.add_argument(
        "--count",
        type=int,
        default=DEFAULT_COUNT,
        help=f"Number of frames to extract (default: {DEFAULT_COUNT})"
    )
    parser.add_argument(
        "--interval",
        type=float,
        default=None,
        help="Seconds between frames (default: auto-calculated from count)"
    )
    parser.add_argument(
        "--recursive", "-r",
        action="store_true",
        help="Recursively scan directories for videos"
    )
    parser.add_argument(
        "--height",
        type=int,
        default=DEFAULT_HEIGHT,
        help=f"Thumbnail height in pixels (default: {DEFAULT_HEIGHT})"
    )
    parser.add_argument(
        "--columns",
        type=int,
        default=DEFAULT_COLUMNS,
        help=f"Number of columns in the grid (default: {DEFAULT_COLUMNS})"
    )
    parser.add_argument(
        "--quality",
        type=int,
        default=DEFAULT_QUALITY,
        help=f"JPEG quality 1-100 (default: {DEFAULT_QUALITY})"
    )
    parser.add_argument(
        "--workers",
        type=int,
        default=DEFAULT_WORKERS,
        help=f"Number of parallel workers (default: {DEFAULT_WORKERS})"
    )
    parser.add_argument(
        "--start-offset",
        type=int,
        default=DEFAULT_START_OFFSET,
        help=f"Skip first N seconds of video (default: {DEFAULT_START_OFFSET})"
    )
    parser.add_argument(
        "--output-folder",
        type=str,
        default=OUTPUT_FOLDER_NAME,
        help=f"Output folder name (default: {OUTPUT_FOLDER_NAME})"
    )
    parser.add_argument(
        "--log",
        action="store_true",
        help="Write a log file of processed videos"
    )
    
    return parser.parse_args()


# -----------------------------------------------------------------------------
def contact_sheet_exists(output_folder, basename):
    """
    Check if a contact sheet exists for a video.
    Returns True if either single-part or multi-part contact sheet exists.
    """
    single_part = os.path.join(output_folder, f"{basename}_contact.jpg")
    if os.path.exists(single_part):
        return True

    multi_part = os.path.join(output_folder, f"{basename}_contact_part1.jpg")
    if os.path.exists(multi_part):
        return True

    return False


# -----------------------------------------------------------------------------
def find_videos(paths, recursive, output_folder_name):
    """
    Find all videos to process from the given paths.
    Returns a list of dicts with video information.
    """
    videos = []
    
    for path in paths:
        path = os.path.abspath(path)
        
        if not os.path.exists(path):
            print(f"Warning: Path does not exist: {path}")
            continue
            
        if os.path.isfile(path):
            # Single file
            if path.lower().endswith(SUPPORTED_EXTS):
                dirpath = os.path.dirname(path)
                filename = os.path.basename(path)
                basename = os.path.splitext(filename)[0]
                output_folder = os.path.join(dirpath, output_folder_name)
                
                if not contact_sheet_exists(output_folder, basename):
                    videos.append({
                        'video_path': path,
                        'output_folder': output_folder,
                        'contact_sheet_path': os.path.join(output_folder, f"{basename}_contact.jpg"),
                        'filename': filename,
                        'basename': basename,
                        'root_path': dirpath
                    })
        else:
            # Directory
            if recursive:
                for dirpath, _, filenames in os.walk(path):
                    for filename in filenames:
                        if filename.lower().endswith(SUPPORTED_EXTS):
                            video_path = os.path.join(dirpath, filename)
                            basename = os.path.splitext(filename)[0]
                            output_folder = os.path.join(dirpath, output_folder_name)
                            
                            if not contact_sheet_exists(output_folder, basename):
                                videos.append({
                                    'video_path': video_path,
                                    'output_folder': output_folder,
                                    'contact_sheet_path': os.path.join(output_folder, f"{basename}_contact.jpg"),
                                    'filename': filename,
                                    'basename': basename,
                                    'root_path': path
                                })
            else:
                for filename in os.listdir(path):
                    filepath = os.path.join(path, filename)
                    if os.path.isfile(filepath) and filename.lower().endswith(SUPPORTED_EXTS):
                        basename = os.path.splitext(filename)[0]
                        output_folder = os.path.join(path, output_folder_name)
                        
                        if not contact_sheet_exists(output_folder, basename):
                            videos.append({
                                'video_path': filepath,
                                'output_folder': output_folder,
                                'contact_sheet_path': os.path.join(output_folder, f"{basename}_contact.jpg"),
                                'filename': filename,
                                'basename': basename,
                                'root_path': path
                            })
    
    return videos


# -----------------------------------------------------------------------------
def get_video_duration(filepath):
    """Get video duration in seconds using ffprobe."""
    cmd = [
        "ffprobe", "-v", "error", "-select_streams", "v:0",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        filepath
    ]
    result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, 
                           text=True, check=False)
    try:
        return float(result.stdout.strip())
    except (ValueError, TypeError):
        return 0.0


# -----------------------------------------------------------------------------
def overlay_timestamp_on_image(img, timestamp_str):
    """Draw a timestamp with a background on an image."""
    draw = ImageDraw.Draw(img)
    try:
        bbox = font.getbbox(timestamp_str)
        text_width = bbox[2] - bbox[0]
        text_height = bbox[3] - bbox[1]
    except AttributeError:
        text_width, text_height = font.getsize(timestamp_str)

    padding = 6
    bg_x0, bg_y0 = 10 - padding, 10 - padding
    bg_x1, bg_y1 = 10 + text_width + padding, 10 + text_height + padding
    draw.rectangle([bg_x0, bg_y0, bg_x1, bg_y1], fill=(0, 0, 0, 128))
    draw.text((10, 10), timestamp_str, font=font, fill="white")


# -----------------------------------------------------------------------------
def generate_contact_sheet(images, output_image_path, columns, quality):
    """Assemble images into one or more contact sheets."""
    MAX_DIM = 65500
    if not images:
        return False

    w, h = images[0].size
    rows_per_sheet = MAX_DIM // h
    max_images_per_sheet = columns * rows_per_sheet
    num_sheets = (len(images) + max_images_per_sheet - 1) // max_images_per_sheet

    for sheet_idx in range(num_sheets):
        start_idx = sheet_idx * max_images_per_sheet
        end_idx = min(start_idx + max_images_per_sheet, len(images))
        subset = images[start_idx:end_idx]
        rows = (len(subset) + columns - 1) // columns
        sheet = Image.new('RGB', (columns * w, rows * h), (20, 20, 20))

        for idx, img in enumerate(subset):
            x, y = (idx % columns) * w, (idx // columns) * h
            sheet.paste(img, (x, y))

        suffix = f"_part{sheet_idx + 1}" if num_sheets > 1 else ""
        final_path = output_image_path.replace(".jpg", f"{suffix}.jpg")
        sheet.save(final_path, quality=quality)

    return True


# -----------------------------------------------------------------------------
def extract_frames_by_count(video_path, tmpdir, count, height, start_offset, duration, pbar):
    """
    Extract frames using fast seeking (one frame at a time).
    This method is faster for extracting a specific number of frames.
    """
    effective_duration = duration - start_offset
    interval = effective_duration / count
    timestamps = [start_offset + i * interval for i in range(count)]
    
    frames = []
    for idx, ts in enumerate(timestamps):
        frame_path = os.path.join(tmpdir, f"frame_{idx:05d}.bmp")
        
        cmd = [
            'ffmpeg', '-hide_banner', '-loglevel', 'error',
            '-ss', f"{ts:.3f}",
            '-i', video_path,
            '-vf', f'scale=-1:{height}',
            '-frames:v', '1',
            frame_path
        ]
        subprocess.run(cmd, check=False)
        
        if os.path.exists(frame_path):
            ts_str = f"{int(ts // 60):02d}:{int(ts % 60):02d}"
            try:
                with Image.open(frame_path) as img:
                    img.load()
                img_rgb = img.convert("RGB")
                overlay_timestamp_on_image(img_rgb, ts_str)
                frames.append(img_rgb)
            except Exception:
                pass
        
        pbar.update(1)
    
    return frames


# -----------------------------------------------------------------------------
def extract_frames_by_interval(video_path, tmpdir, interval, height, start_offset, duration, pbar):
    """
    Extract frames using fps filter (batch extraction).
    This method extracts frames at a fixed time interval.
    """
    frame_pattern = os.path.join(tmpdir, "frame_%05d.bmp")
    cmd = [
        'ffmpeg', '-hide_banner', '-loglevel', 'error',
        '-ss', str(start_offset), '-i', video_path,
        '-vf', f'fps=1/{interval},scale=-1:{height}',
        '-progress', '-', '-nostats',
        frame_pattern
    ]
    
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, 
                           text=True, encoding='utf-8')

    for line in proc.stdout:
        if line.startswith('frame='):
            try:
                current_frame = int(line.strip().split('=')[1])
                pbar.update(current_frame - pbar.n)
            except (ValueError, IndexError):
                continue
    
    proc.wait()
    if proc.returncode != 0:
        return []

    frame_paths = sorted(Path(tmpdir).glob("frame_*.bmp"))
    frames = []
    for idx, fp in enumerate(frame_paths):
        ts = start_offset + idx * interval
        ts_str = f"{int(ts // 60):02d}:{int(ts % 60):02d}"
        try:
            with Image.open(fp) as img:
                img.load()
            img_rgb = img.convert("RGB")
            overlay_timestamp_on_image(img_rgb, ts_str)
            frames.append(img_rgb)
        except Exception:
            continue

    return frames


# -----------------------------------------------------------------------------
def process_video(video_info, args, position):
    """
    Process one video: extract frames, overlay timestamps, build contact sheet.
    """
    video_path = video_info['video_path']
    output_folder = video_info['output_folder']
    contact_path = video_info['contact_sheet_path']
    basename = video_info['basename']

    os.makedirs(output_folder, exist_ok=True)

    duration = get_video_duration(video_path)
    if duration <= args.start_offset:
        return "skipped_short", basename

    effective_duration = duration - args.start_offset
    
    # Determine extraction mode
    if args.interval is not None:
        # Interval mode (or count+interval mode)
        interval = args.interval
        expected_frames = int(effective_duration / interval)
        
        # If count is also specified, validate we can get enough frames
        if expected_frames < args.count:
            return "skipped_insufficient", basename
        
        total_frames = expected_frames
        use_interval_mode = True
    else:
        # Count-only mode (fast seeking)
        total_frames = args.count
        use_interval_mode = False

    with tempfile.TemporaryDirectory() as tmpdir, \
         tqdm(total=total_frames, desc=basename[:40], position=position,
              leave=False, unit='frame') as pbar:

        if use_interval_mode:
            frames = extract_frames_by_interval(
                video_path, tmpdir, args.interval, args.height,
                args.start_offset, duration, pbar
            )
        else:
            frames = extract_frames_by_count(
                video_path, tmpdir, args.count, args.height,
                args.start_offset, duration, pbar
            )

        if frames and generate_contact_sheet(frames, contact_path, args.columns, args.quality):
            return "processed", basename

    return "failed", basename


# -----------------------------------------------------------------------------
def process_video_wrapper(video_info, args, pos_queue):
    """Wrapper to manage acquiring and releasing a progress bar position."""
    position = pos_queue.get()
    try:
        return process_video(video_info, args, position)
    finally:
        pos_queue.put(position)


# -----------------------------------------------------------------------------
def main():
    args = parse_args()
    
    print(f"Scanning {len(args.paths)} path(s)...")
    videos = find_videos(args.paths, args.recursive, args.output_folder)
    
    if not videos:
        print("No videos found that need processing.")
        print("All videos already have contact sheets, or no supported video files found.")
        return

    print(f"Found {len(videos)} video(s) to process.")
    print(f"Mode: {'interval' if args.interval else 'count'} | ", end="")
    print(f"Frames: {args.count} | ", end="") if not args.interval else None
    print(f"Interval: {args.interval}s | ", end="") if args.interval else None
    print(f"Workers: {args.workers}")
    print()

    pos_queue = Queue()
    for i in range(1, args.workers + 1):
        pos_queue.put(i)

    processed_list = []
    processed_count, skipped_count, failed_count = 0, 0, 0

    with ThreadPoolExecutor(max_workers=args.workers) as executor, \
         tqdm(total=len(videos), desc="Overall Progress", position=0, unit="video") as main_pbar:

        futures = {executor.submit(process_video_wrapper, v, args, pos_queue): v for v in videos}

        for future in as_completed(futures):
            status, basename = future.result()

            if status == "processed":
                processed_count += 1
                processed_list.append((basename, futures[future]))
            elif status in ("skipped_short", "skipped_insufficient"):
                skipped_count += 1
            else:
                failed_count += 1

            main_pbar.update(1)

    # Write log file if requested
    if args.log and processed_list:
        root_paths = set(v['root_path'] for v in videos)
        for root_path in root_paths:
            log_path = os.path.join(root_path, "processed_videos_log.txt")
            path_videos = [(b, v) for b, v in processed_list if v['root_path'] == root_path]
            if path_videos:
                with open(log_path, "a", encoding="utf-8") as f:
                    f.write(f"\n=== Run at {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} ===\n")
                    for basename, _ in sorted(path_videos, key=lambda x: x[0]):
                        f.write(basename + "\n")

    print("\n" * (args.workers + 1))
    print("Finished.")
    print(f"  {processed_count} video(s) processed.")
    print(f"  {skipped_count} video(s) skipped.")
    if failed_count > 0:
        print(f"  {failed_count} video(s) failed.")


if __name__ == "__main__":
    main()
