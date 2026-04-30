# Development History

## 2026-04-30 — Initial Plan Review

- **Action:** Reviewed `Plan de desarrollo.md` (Evaporation Analysis System)
- **Findings:** 
  - Plan has a solid 4-phase structure (Preprocessing → Segmentation → Geometry → Video Export)
  - Examined actual DinoLite microscope images and identified critical challenges:
    - Extreme illumination variation between image sets
    - Specular highlights and refraction artifacts inside the sphere
    - Low-contrast boundaries in dark image sets
    - Non-uniform background with texture/scratches
  - Prototype code has minor bugs (redundant threshold value, incorrect falsy check)
- **Recommendations:**
  - Use Hough Circle Transform as primary detection method instead of contour-based approach
  - Implement ROI tracking to eliminate light source contamination
  - Make channel selection and thresholding fully adaptive
  - Add temporal smoothing (Kalman filter or moving median) for video mode
  - Add validation/visualization phase to verify detections
  - Enhance CSV output with timestamp, circularity, evaporation rate, and confidence metrics

## 2026-04-30 — Revised Review (User Clarifications)

- **User feedback incorporated:**
  - Only low-illumination (dark red) images will be used — bright orange images are out of scope
  - The dark images show a metallic particle for reference; actual targets are **bubbles**
  - Final geometry fit must be **elliptical, not circular** (bubbles deform)
- **Revised priorities:**
  1. CLAHE contrast enhancement becomes the #1 priority (low dynamic range images)
  2. Two-stage detection: Hough Circle for coarse localization → Ellipse fitting for measurement
  3. Geometry formulas updated from sphere to spheroid (oblate/prolate)
  4. CSV output enhanced with ellipse-specific columns (major/minor axes, eccentricity, angle)
- **New considerations:**
  - Bubble transparency may reduce edge contrast further vs. metallic particles
  - Internal reflections and contact angle effects are bubble-specific challenges
  - Uniform dark background is actually an advantage (no light source contamination)

## 2026-04-30 — BubbleCV Implementation Complete

- **Package implemented:** `bubble_cv/` with 6 modules:
  - `preprocessing.py` — CLAHE contrast enhancement, automatic channel selection
  - `detection.py` — Two-stage Hough Circle + `cv2.fitEllipse()` detection with `BubbleDetection` dataclass
  - `geometry.py` — Spheroid (oblate/prolate) volume, surface area, eccentricity calculations
  - `calibration.py` — Auto-calibration from reference object, validation with error %
  - `visualization.py` — Ellipse overlay on frames, time-series plots (diameter, volume, eccentricity, evaporation rate)
  - `io_utils.py` — Image/video loading, CSV export with streaming support
- **CLI scripts:**
  - `analyze_image.py` — Process single image or directory, with `--visualize` and `--calibrate-from` options
  - `analyze_video.py` — Process video frame by frame, with `--skip`, `--smooth`, and `--plot` options
- **Portability:**
  - `requirements.txt` — opencv-python, numpy, pandas, matplotlib
  - `README.md` — Full installation manual in Spanish, tailored for macOS with Homebrew instructions
- **Test results:**
  - 15/15 images detected successfully (100% detection rate)
  - All 15 used `hough+ellipse` method (full pipeline, no fallbacks)
  - Bright images: tight fit, low eccentricity (~0.11), consistent across 11 samples
  - Dark images: detection successful but higher eccentricity (~0.2–0.64) due to lower contrast
  - Video pipeline: 6/6 frames detected from `.mov` file with `--skip 30`
  - CSV output includes all planned columns with correct formatting
