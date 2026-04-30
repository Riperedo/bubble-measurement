"""
Visualization module — Detection overlay and time-series plots.

Provides functions to draw fitted ellipses on frames for visual
verification and to generate time-series plots of bubble evolution.
"""

import logging
from pathlib import Path

import cv2
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from bubble_cv.detection import BubbleDetection

logger = logging.getLogger(__name__)

# Color palette for drawing overlays (BGR format)
COLOR_ELLIPSE = (0, 255, 0)       # Green — fitted ellipse
COLOR_CENTER = (0, 0, 255)        # Red — center point
COLOR_AXES = (255, 255, 0)        # Cyan — major/minor axis lines
COLOR_TEXT_BG = (0, 0, 0)         # Black — text background
COLOR_TEXT_FG = (255, 255, 255)   # White — text foreground


def draw_detection(
    frame: np.ndarray,
    detection: BubbleDetection,
    show_measurements: bool = True,
    thickness: int = 2,
) -> np.ndarray:
    """Draw the fitted ellipse and measurements on a frame.

    Creates an annotated copy of the input frame with the detection
    overlay. The original frame is not modified.

    Args:
        frame: BGR image to annotate.
        detection: BubbleDetection result to visualize.
        show_measurements: Whether to display text measurements.
        thickness: Line thickness for the ellipse and axes.

    Returns:
        Annotated BGR image (copy of original).
    """
    annotated = frame.copy()
    cx = int(detection.center_x_px)
    cy = int(detection.center_y_px)
    major = int(detection.major_axis_px)
    minor = int(detection.minor_axis_px)
    angle = detection.angle_deg

    # Draw fitted ellipse
    cv2.ellipse(
        annotated,
        (cx, cy),
        (major // 2, minor // 2),
        angle,
        0, 360,
        COLOR_ELLIPSE,
        thickness,
    )

    # Draw center crosshair
    cross_size = 10
    cv2.line(annotated, (cx - cross_size, cy), (cx + cross_size, cy), COLOR_CENTER, 1)
    cv2.line(annotated, (cx, cy - cross_size), (cx, cy + cross_size), COLOR_CENTER, 1)
    cv2.circle(annotated, (cx, cy), 3, COLOR_CENTER, -1)

    # Draw major/minor axis lines
    angle_rad = np.radians(angle)
    # Major axis endpoints
    dx_major = int((major / 2) * np.cos(angle_rad))
    dy_major = int((major / 2) * np.sin(angle_rad))
    cv2.line(
        annotated,
        (cx - dx_major, cy - dy_major),
        (cx + dx_major, cy + dy_major),
        COLOR_AXES, 1,
    )
    # Minor axis endpoints
    dx_minor = int((minor / 2) * np.cos(angle_rad + np.pi / 2))
    dy_minor = int((minor / 2) * np.sin(angle_rad + np.pi / 2))
    cv2.line(
        annotated,
        (cx - dx_minor, cy - dy_minor),
        (cx + dx_minor, cy + dy_minor),
        COLOR_AXES, 1,
    )

    # Draw measurement text
    if show_measurements:
        lines = [
            f"Method: {detection.method}",
            f"Axes: {detection.major_axis_px:.0f} x {detection.minor_axis_px:.0f} px",
            f"Ecc: {detection.eccentricity:.3f}",
        ]
        if detection.equiv_diameter_mm is not None:
            lines.append(f"D_eq: {detection.equiv_diameter_mm:.3f} mm")
        if detection.volume_mm3 is not None:
            lines.append(f"Vol: {detection.volume_mm3:.4f} mm3")

        y_offset = 30
        for line in lines:
            # Draw text background for readability
            (tw, th), _ = cv2.getTextSize(line, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 1)
            cv2.rectangle(
                annotated,
                (10, y_offset - th - 4),
                (10 + tw + 4, y_offset + 4),
                COLOR_TEXT_BG, -1,
            )
            cv2.putText(
                annotated, line,
                (12, y_offset),
                cv2.FONT_HERSHEY_SIMPLEX, 0.6,
                COLOR_TEXT_FG, 1, cv2.LINE_AA,
            )
            y_offset += th + 12

    return annotated


def save_annotated_frame(
    frame: np.ndarray,
    detection: BubbleDetection,
    output_path: str | Path,
    show_measurements: bool = True,
) -> None:
    """Save an annotated frame to disk.

    Args:
        frame: Original BGR image.
        detection: Detection result to overlay.
        output_path: Output file path (.png recommended).
        show_measurements: Whether to display text measurements.
    """
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    annotated = draw_detection(frame, detection, show_measurements)
    cv2.imwrite(str(output_path), annotated)
    logger.info("Saved annotated frame: %s", output_path)


def plot_timeseries(
    csv_path: str | Path,
    output_dir: str | Path | None = None,
    show: bool = False,
) -> None:
    """Generate time-series plots from a CSV results file.

    Creates plots for:
        1. Equivalent diameter vs. time
        2. Volume vs. time
        3. Eccentricity vs. time

    Args:
        csv_path: Path to the CSV file with detection results.
        output_dir: Directory to save plot images. If None, saves
            next to the CSV file.
        show: Whether to display plots interactively.
    """
    csv_path = Path(csv_path)
    if not csv_path.exists():
        logger.error("CSV file not found: %s", csv_path)
        return

    df = pd.read_csv(csv_path)
    if output_dir is None:
        output_dir = csv_path.parent
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    # Determine x-axis: prefer timestamp if available, else frame_id
    if "timestamp_s" in df.columns:
        x = df["timestamp_s"]
        x_label = "Time (s)"
    elif "frame_id" in df.columns:
        x = df["frame_id"]
        x_label = "Frame"
    else:
        x = df.index
        x_label = "Sample"

    # Set matplotlib style
    plt.rcParams.update({
        "font.family": "sans-serif",
        "font.size": 12,
        "axes.grid": True,
        "grid.alpha": 0.3,
    })

    # Plot 1: Diameter vs. time
    fig, ax = plt.subplots(figsize=(10, 5))
    if "equiv_diameter_mm" in df.columns and df["equiv_diameter_mm"].notna().any():
        ax.plot(x, df["equiv_diameter_mm"], "o-", color="#2196F3", markersize=3, label="D_eq (mm)")
        ax.set_ylabel("Equivalent Diameter (mm)")
    else:
        ax.plot(x, df["equiv_diameter_px"], "o-", color="#2196F3", markersize=3, label="D_eq (px)")
        ax.set_ylabel("Equivalent Diameter (px)")
    ax.set_xlabel(x_label)
    ax.set_title("Bubble Diameter Evolution")
    ax.legend()
    fig.tight_layout()
    fig.savefig(output_dir / "diameter_vs_time.png", dpi=150)
    logger.info("Saved diameter plot.")
    if show:
        plt.show()
    plt.close(fig)

    # Plot 2: Volume vs. time (only if calibrated)
    if "volume_mm3" in df.columns and df["volume_mm3"].notna().any():
        fig, ax = plt.subplots(figsize=(10, 5))
        ax.plot(x, df["volume_mm3"], "s-", color="#4CAF50", markersize=3, label="Volume (mm³)")
        ax.set_xlabel(x_label)
        ax.set_ylabel("Volume (mm³)")
        ax.set_title("Bubble Volume Evolution")
        ax.legend()
        fig.tight_layout()
        fig.savefig(output_dir / "volume_vs_time.png", dpi=150)
        logger.info("Saved volume plot.")
        if show:
            plt.show()
        plt.close(fig)

    # Plot 3: Eccentricity vs. time
    if "eccentricity" in df.columns:
        fig, ax = plt.subplots(figsize=(10, 5))
        ax.plot(x, df["eccentricity"], "^-", color="#FF9800", markersize=3, label="Eccentricity")
        ax.set_xlabel(x_label)
        ax.set_ylabel("Eccentricity")
        ax.set_title("Bubble Shape Evolution")
        ax.set_ylim(-0.05, 1.05)
        ax.legend()
        fig.tight_layout()
        fig.savefig(output_dir / "eccentricity_vs_time.png", dpi=150)
        logger.info("Saved eccentricity plot.")
        if show:
            plt.show()
        plt.close(fig)

    # Plot 4: Evaporation rate (if available)
    if "evap_rate_mm3_s" in df.columns and df["evap_rate_mm3_s"].notna().any():
        fig, ax = plt.subplots(figsize=(10, 5))
        ax.plot(x, df["evap_rate_mm3_s"], "d-", color="#F44336", markersize=3, label="dV/dt (mm³/s)")
        ax.set_xlabel(x_label)
        ax.set_ylabel("Evaporation Rate (mm³/s)")
        ax.set_title("Instantaneous Evaporation Rate")
        ax.legend()
        fig.tight_layout()
        fig.savefig(output_dir / "evaporation_rate.png", dpi=150)
        logger.info("Saved evaporation rate plot.")
        if show:
            plt.show()
        plt.close(fig)
