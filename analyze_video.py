#!/usr/bin/env python3
"""
analyze_video.py — Process video files frame by frame.

Detects bubbles in each frame using the two-stage Hough+Ellipse pipeline,
computes evaporation rates, and exports time-series data to CSV.

Usage:
    # Basic video analysis at 30 fps:
    python analyze_video.py --input video.mov --calibration 100.0

    # Process every 30th frame (1 per second at 30fps), with smoothing:
    python analyze_video.py --input video.mov --calibration 100.0 --skip 30 --smooth 5

    # Auto-calibrate from a reference image first:
    python analyze_video.py --input video.mov --calibrate-from ref.png --fps 30

    # Save annotated frames:
    python analyze_video.py --input video.mov --calibration 100.0 --visualize
"""

import argparse
import logging
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from bubble_cv.calibration import calibrate
from bubble_cv.detection import detect_bubble
from bubble_cv.io_utils import frame_iterator, load_image, save_csv
from bubble_cv.visualization import plot_timeseries, save_annotated_frame

logger = logging.getLogger("bubble_cv")


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description="BubbleCV — Analyze bubble evaporation from microscope videos.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )

    # Input/Output
    parser.add_argument(
        "--input", "-i", required=True,
        help="Path to the video file (.mov, .mp4, .avi).",
    )
    parser.add_argument(
        "--output", "-o", default="results_video.csv",
        help="Output CSV file path (default: results_video.csv).",
    )

    # Video parameters
    parser.add_argument(
        "--fps", type=float, default=30.0,
        help="Video frame rate in frames per second (default: 30.0).",
    )
    parser.add_argument(
        "--skip", "-s", type=int, default=1,
        help="Process every Nth frame (default: 1 = all frames).",
    )

    # Calibration
    cal_group = parser.add_mutually_exclusive_group()
    cal_group.add_argument(
        "--calibration", "-c", type=float, default=None,
        help="Manual calibration ratio in px/mm.",
    )
    cal_group.add_argument(
        "--calibrate-from", type=str, default=None,
        help="Path to a reference image for auto-calibration.",
    )
    parser.add_argument(
        "--ref-diameter", type=float, default=4.0,
        help="Known diameter of reference object in mm (default: 4.0).",
    )

    # Detection parameters
    parser.add_argument(
        "--min-radius", type=int, default=50,
        help="Minimum bubble radius in pixels (default: 50).",
    )
    parser.add_argument(
        "--max-radius", type=int, default=500,
        help="Maximum bubble radius in pixels (default: 500).",
    )
    parser.add_argument(
        "--clip-limit", type=float, default=3.0,
        help="CLAHE clip limit for contrast enhancement (default: 3.0).",
    )

    # Post-processing
    parser.add_argument(
        "--smooth", type=int, default=0,
        help="Temporal median smoothing window size (0 = no smoothing).",
    )

    # Visualization
    parser.add_argument(
        "--visualize", "-v", action="store_true",
        help="Save annotated frames with detection overlay.",
    )
    parser.add_argument(
        "--vis-dir", type=str, default="annotated_frames",
        help="Directory for annotated frames (default: annotated_frames/).",
    )
    parser.add_argument(
        "--plot", "-p", action="store_true",
        help="Generate time-series plots after processing.",
    )

    # Logging
    parser.add_argument(
        "--verbose", action="store_true",
        help="Enable verbose logging output.",
    )

    return parser.parse_args()


def compute_evaporation_rates(
    df: pd.DataFrame,
    time_col: str = "timestamp_s",
    vol_col: str = "volume_mm3",
) -> pd.Series:
    """Compute instantaneous evaporation rate as dV/dt.

    Uses central finite differences for interior points and
    forward/backward differences at the boundaries.

    Args:
        df: DataFrame with time and volume columns.
        time_col: Name of the time column.
        vol_col: Name of the volume column.

    Returns:
        Series of evaporation rates (mm³/s). Negative values indicate
        volume decrease (evaporation).
    """
    if vol_col not in df.columns or df[vol_col].isna().all():
        return pd.Series([None] * len(df), name="evap_rate_mm3_s")

    dt = df[time_col].diff()
    dv = df[vol_col].diff()
    rate = dv / dt

    # Replace inf/nan at boundaries
    rate = rate.replace([np.inf, -np.inf], np.nan)

    return rate.rename("evap_rate_mm3_s")


def temporal_smooth(series: pd.Series, window: int) -> pd.Series:
    """Apply rolling median filter to smooth time-series data.

    Args:
        series: Input data series.
        window: Window size for the median filter.

    Returns:
        Smoothed series.
    """
    if window <= 1:
        return series
    return series.rolling(window, center=True, min_periods=1).median()


def main() -> int:
    """Main entry point for video analysis."""
    args = parse_args()

    # Configure logging
    level = logging.DEBUG if args.verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )

    # Validate input
    video_path = Path(args.input)
    if not video_path.exists():
        logger.error("Video file not found: %s", video_path)
        return 1

    # Determine calibration
    px_to_mm = args.calibration

    if args.calibrate_from:
        logger.info("Auto-calibrating from: %s", args.calibrate_from)
        ref_frame = load_image(args.calibrate_from)
        if ref_frame is None:
            logger.error("Failed to load calibration image.")
            return 1
        px_to_mm = calibrate(
            ref_frame,
            known_diameter_mm=args.ref_diameter,
            min_radius=args.min_radius,
            max_radius=args.max_radius,
            clip_limit=args.clip_limit,
        )
        if px_to_mm is None:
            logger.error("Auto-calibration failed.")
            return 1
        logger.info("Calibration: %.2f px/mm", px_to_mm)

    if px_to_mm is None:
        logger.warning(
            "No calibration provided. Results will be in pixel units only."
        )

    # Process video frames
    results = []
    processed = 0
    failed = 0

    logger.info("Processing video: %s (fps=%.1f, skip=%d)", video_path.name, args.fps, args.skip)

    for frame_num, frame in frame_iterator(video_path, skip=args.skip):
        timestamp_s = frame_num / args.fps

        detection = detect_bubble(
            frame,
            px_to_mm=px_to_mm,
            min_radius=args.min_radius,
            max_radius=args.max_radius,
            clip_limit=args.clip_limit,
        )

        if detection is None:
            logger.debug("Frame %d: no bubble detected.", frame_num)
            failed += 1
            continue

        # Build result row (frame_id and timestamp first for easy reading)
        row = {
            "frame_id": frame_num,
            "timestamp_s": round(timestamp_s, 4),
            **detection.to_dict(),
        }
        results.append(row)
        processed += 1

        # Progress reporting every 100 processed frames
        if processed % 100 == 0:
            logger.info("  Processed %d frames (frame #%d, t=%.1fs)...", processed, frame_num, timestamp_s)

        # Save annotated frame if requested
        if args.visualize:
            vis_path = Path(args.vis_dir) / f"frame_{frame_num:06d}.png"
            save_annotated_frame(frame, detection, vis_path)

    if not results:
        logger.error("No bubbles detected in the entire video.")
        return 1

    # Convert to DataFrame for post-processing
    df = pd.DataFrame(results)

    # Apply temporal smoothing if requested
    if args.smooth > 1:
        logger.info("Applying temporal smoothing (window=%d)...", args.smooth)
        smooth_cols = [
            "equiv_diameter_px", "major_axis_px", "minor_axis_px",
            "eccentricity",
        ]
        if px_to_mm is not None:
            smooth_cols.extend([
                "equiv_diameter_mm", "major_axis_mm", "minor_axis_mm",
                "area_mm2", "surface_mm2", "volume_mm3",
            ])
        for col in smooth_cols:
            if col in df.columns:
                df[col] = temporal_smooth(df[col], args.smooth)

    # Compute evaporation rate
    if "volume_mm3" in df.columns and df["volume_mm3"].notna().any():
        df["evap_rate_mm3_s"] = compute_evaporation_rates(df)

    # Export results
    df.to_csv(args.output, index=False)
    logger.info(
        "Done. Processed: %d frames, Failed: %d, Output: %s",
        processed, failed, args.output,
    )

    # Generate plots if requested
    if args.plot:
        logger.info("Generating time-series plots...")
        plot_timeseries(args.output, show=False)

    return 0


if __name__ == "__main__":
    sys.exit(main())
