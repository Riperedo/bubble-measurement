"""
Detection module — Two-stage bubble detection.

Stage 1: Hough Circle Transform for coarse localization
    - Finds approximate center and radius of the bubble
    - Robust to internal highlights and low contrast

Stage 2: Ellipse fitting for precise measurement
    - Extracts ROI around the Hough detection
    - Applies adaptive thresholding within the ROI
    - Fits an ellipse to the largest contour via cv2.fitEllipse()
"""

import logging
from dataclasses import dataclass, field

import cv2
import numpy as np

from bubble_cv.geometry import (
    eccentricity,
    ellipse_area,
    equivalent_diameter,
    spheroid_surface,
    spheroid_volume,
)
from bubble_cv.preprocessing import preprocess

logger = logging.getLogger(__name__)


@dataclass
class BubbleDetection:
    """Result of a bubble detection on a single frame.

    All _px fields are in pixel units.
    All _mm fields are in millimeters (only populated if px_to_mm is provided).
    """

    # Pixel-space measurements
    center_x_px: float = 0.0
    center_y_px: float = 0.0
    major_axis_px: float = 0.0
    minor_axis_px: float = 0.0
    angle_deg: float = 0.0
    equiv_diameter_px: float = 0.0
    eccentricity: float = 0.0

    # Physical measurements (mm) — None if uncalibrated
    major_axis_mm: float | None = None
    minor_axis_mm: float | None = None
    equiv_diameter_mm: float | None = None
    area_mm2: float | None = None
    surface_mm2: float | None = None
    volume_mm3: float | None = None

    # Detection metadata
    confidence: float = 0.0
    method: str = ""
    contour: np.ndarray = field(default_factory=lambda: np.array([]))

    def to_dict(self) -> dict:
        """Convert to a flat dictionary suitable for CSV export."""
        return {
            "center_x_px": round(self.center_x_px, 2),
            "center_y_px": round(self.center_y_px, 2),
            "major_axis_px": round(self.major_axis_px, 2),
            "minor_axis_px": round(self.minor_axis_px, 2),
            "angle_deg": round(self.angle_deg, 2),
            "equiv_diameter_px": round(self.equiv_diameter_px, 2),
            "eccentricity": round(self.eccentricity, 4),
            "major_axis_mm": round(self.major_axis_mm, 4) if self.major_axis_mm is not None else None,
            "minor_axis_mm": round(self.minor_axis_mm, 4) if self.minor_axis_mm is not None else None,
            "equiv_diameter_mm": round(self.equiv_diameter_mm, 4) if self.equiv_diameter_mm is not None else None,
            "area_mm2": round(self.area_mm2, 4) if self.area_mm2 is not None else None,
            "surface_mm2": round(self.surface_mm2, 4) if self.surface_mm2 is not None else None,
            "volume_mm3": round(self.volume_mm3, 4) if self.volume_mm3 is not None else None,
            "confidence": round(self.confidence, 4),
            "method": self.method,
        }


def detect_coarse(
    gray: np.ndarray,
    min_radius: int = 50,
    max_radius: int = 500,
    dp: float = 1.2,
    param1: float = 100,
    param2: float = 30,
) -> tuple[int, int, int] | None:
    """Stage 1: Coarse bubble localization via Hough Circle Transform.

    Args:
        gray: Preprocessed grayscale image.
        min_radius: Minimum expected bubble radius in pixels.
        max_radius: Maximum expected bubble radius in pixels.
        dp: Inverse ratio of accumulator resolution to image resolution.
        param1: Upper Canny edge threshold (the lower is half).
        param2: Accumulator threshold for circle detection. Lower values
            detect more circles but with more false positives.

    Returns:
        Tuple (center_x, center_y, radius) in pixels, or None if no
        circle is detected.
    """
    circles = cv2.HoughCircles(
        gray,
        cv2.HOUGH_GRADIENT,
        dp=dp,
        minDist=gray.shape[0] // 2,  # Only expect one bubble
        param1=param1,
        param2=param2,
        minRadius=min_radius,
        maxRadius=max_radius,
    )

    if circles is None:
        logger.debug("Hough Circle Transform found no circles.")
        return None

    # Take the first (strongest) detection
    cx, cy, r = np.round(circles[0, 0]).astype(int)
    logger.debug("Hough detection: center=(%d, %d), radius=%d", cx, cy, r)
    return (cx, cy, r)


def fit_ellipse(
    gray: np.ndarray,
    center: tuple[int, int, int],
    margin_factor: float = 1.5,
    morph_kernel: int = 5,
) -> tuple[tuple[float, float], tuple[float, float], float, np.ndarray] | None:
    """Stage 2: Fit an ellipse to the bubble contour within a ROI.

    Extracts a region of interest around the coarse detection, applies
    adaptive thresholding, finds contours, and fits an ellipse to the
    largest contour.

    Args:
        gray: Preprocessed grayscale image (same as used for Stage 1).
        center: Tuple (cx, cy, radius) from the coarse detection.
        margin_factor: How much larger the ROI is compared to the
            detected radius (1.5 = 50% margin on each side).
        morph_kernel: Size of the morphological closing kernel.

    Returns:
        Tuple of ((center_x, center_y), (major_axis, minor_axis),
        angle_degrees, contour) in full-image coordinates, or None
        if fitting fails.
    """
    cx, cy, r = center
    h, w = gray.shape[:2]

    # Extract ROI with margin
    margin = int(r * margin_factor)
    y1 = max(0, cy - margin)
    y2 = min(h, cy + margin)
    x1 = max(0, cx - margin)
    x2 = min(w, cx + margin)

    roi = gray[y1:y2, x1:x2]

    if roi.size == 0:
        logger.warning("Empty ROI extracted. Skipping ellipse fitting.")
        return None

    # Adaptive thresholding within ROI for better local adaptation
    thresh = cv2.adaptiveThreshold(
        roi, 255,
        cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY_INV,
        blockSize=max(11, (r // 5) | 1),  # Ensure odd
        C=5,
    )

    # Morphological closing to fill gaps inside the bubble
    kernel = np.ones((morph_kernel, morph_kernel), np.uint8)
    thresh = cv2.morphologyEx(thresh, cv2.MORPH_CLOSE, kernel)

    # Find contours in the ROI
    contours, _ = cv2.findContours(
        thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
    )

    if not contours:
        logger.debug("No contours found in ROI. Falling back to Hough circle.")
        return None

    # Select the largest contour (the bubble)
    cnt = max(contours, key=cv2.contourArea)

    # fitEllipse requires at least 5 points
    if len(cnt) < 5:
        logger.debug("Contour has fewer than 5 points. Cannot fit ellipse.")
        return None

    # Fit the ellipse
    ellipse = cv2.fitEllipse(cnt)
    (ecx, ecy), (axis1, axis2), angle = ellipse

    # Translate center back to full-image coordinates
    ecx += x1
    ecy += y1

    # Translate contour points back to full-image coordinates
    cnt_full = cnt.copy()
    cnt_full[:, :, 0] += x1
    cnt_full[:, :, 1] += y1

    # axis1 and axis2 from fitEllipse are full axis lengths (not semi-axes)
    # Ensure major >= minor
    major_axis = max(axis1, axis2)
    minor_axis = min(axis1, axis2)

    return ((ecx, ecy), (major_axis, minor_axis), angle, cnt_full)


def detect_bubble(
    frame: np.ndarray,
    px_to_mm: float | None = None,
    min_radius: int = 50,
    max_radius: int = 500,
    hough_dp: float = 1.2,
    hough_param1: float = 100,
    hough_param2: float = 30,
    margin_factor: float = 1.5,
    blur_kernel: int = 7,
    clip_limit: float = 3.0,
) -> BubbleDetection | None:
    """Full two-stage bubble detection pipeline.

    Stage 1 (Hough): Coarse localization → approximate center and radius.
    Stage 2 (Ellipse): Precise fitting → major/minor axes and angle.

    If Stage 2 fails, falls back to the Hough circle (circular fit).

    Args:
        frame: BGR color image from the microscope.
        px_to_mm: Pixels-per-millimeter calibration ratio.
            If None, only pixel measurements are returned.
        min_radius: Minimum bubble radius in pixels.
        max_radius: Maximum bubble radius in pixels.
        hough_dp: Hough accumulator resolution ratio.
        hough_param1: Hough upper Canny threshold.
        hough_param2: Hough accumulator threshold.
        margin_factor: ROI margin factor for ellipse fitting.
        blur_kernel: Gaussian blur kernel size.
        clip_limit: CLAHE clip limit.

    Returns:
        BubbleDetection dataclass with all measurements, or None if
        no bubble is detected.
    """
    # Preprocess the frame
    gray = preprocess(frame, blur_kernel=blur_kernel, clip_limit=clip_limit)

    # Stage 1: Coarse detection
    coarse = detect_coarse(
        gray,
        min_radius=min_radius,
        max_radius=max_radius,
        dp=hough_dp,
        param1=hough_param1,
        param2=hough_param2,
    )

    if coarse is None:
        logger.warning("No bubble detected (Hough failed).")
        return None

    # Stage 2: Ellipse fitting
    ellipse_result = fit_ellipse(
        gray, coarse, margin_factor=margin_factor
    )

    result = BubbleDetection()

    if ellipse_result is not None:
        (ecx, ecy), (major, minor), angle, contour = ellipse_result
        # fitEllipse returns full axis lengths; convert to semi-axes
        # for geometry calculations
        semi_major = major / 2.0
        semi_minor = minor / 2.0

        result.center_x_px = ecx
        result.center_y_px = ecy
        result.major_axis_px = major
        result.minor_axis_px = minor
        result.angle_deg = angle
        result.equiv_diameter_px = equivalent_diameter(semi_major, semi_minor) * 2.0
        result.eccentricity = eccentricity(semi_major, semi_minor)
        result.confidence = 1.0
        result.method = "hough+ellipse"
        result.contour = contour
    else:
        # Fallback to Hough circle (circular approximation)
        cx, cy, r = coarse
        result.center_x_px = float(cx)
        result.center_y_px = float(cy)
        result.major_axis_px = float(r * 2)
        result.minor_axis_px = float(r * 2)
        result.angle_deg = 0.0
        result.equiv_diameter_px = float(r * 2)
        result.eccentricity = 0.0
        result.confidence = 0.5  # Lower confidence for fallback
        result.method = "hough_only"
        result.contour = np.array([])
        logger.info("Ellipse fitting failed. Using Hough circle as fallback.")

    # Convert to physical units if calibrated
    if px_to_mm is not None:
        semi_major_mm = (result.major_axis_px / 2.0) / px_to_mm
        semi_minor_mm = (result.minor_axis_px / 2.0) / px_to_mm

        result.major_axis_mm = result.major_axis_px / px_to_mm
        result.minor_axis_mm = result.minor_axis_px / px_to_mm
        result.equiv_diameter_mm = result.equiv_diameter_px / px_to_mm
        result.area_mm2 = ellipse_area(semi_major_mm, semi_minor_mm)
        result.surface_mm2 = spheroid_surface(semi_major_mm, semi_minor_mm)
        result.volume_mm3 = spheroid_volume(semi_major_mm, semi_minor_mm)

    return result
