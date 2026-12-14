import hashlib
import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import List, Optional, Tuple

import cv2
import numpy as np

TELEMETRY_SCHEMA_VERSION = "3.0.0"


@dataclass(frozen=True)
class FigureTelemetry:
    asset_sha256: str
    intrinsic_width_px: int
    intrinsic_height_px: int
    has_alpha: bool
    # Up to K=3 dominant non-neutral CIE L*a*b* centroids: L in [0,100], a,b in [-128,127]
    dominant_lab_centers: List[Tuple[float, float, float]]
    # Normalized horizontal gaze/facing direction in [-1.0, 1.0] (None if non-portrait)
    gaze_x: Optional[float]
    from_cache: bool = False


def extract_dominant_chromatic_lab(
    rgb: np.ndarray,
    alpha_mask: Optional[np.ndarray] = None,
    k: int = 3,
) -> List[Tuple[float, float, float]]:
    """
    Extracts up to K dominant non-neutral CIE L*a*b* color centroids from an RGB
    image array, ignoring transparent pixels and near-white/achromatic ink.
    """
    if rgb.ndim != 3 or rgb.shape[2] < 3:
        return []

    lab_u8 = cv2.cvtColor(rgb[:, :, :3], cv2.COLOR_RGB2LAB).reshape(-1, 3).astype(np.float32)
    lab = np.empty_like(lab_u8)
    lab[:, 0] = lab_u8[:, 0] * (100.0 / 255.0)
    lab[:, 1] = lab_u8[:, 1] - 128.0
    lab[:, 2] = lab_u8[:, 2] - 128.0

    valid = (lab[:, 0] > 10.0) & (lab[:, 0] < 92.0)
    chroma = np.hypot(lab[:, 1], lab[:, 2])
    valid &= chroma > 18.0

    if alpha_mask is not None:
        valid &= alpha_mask.reshape(-1) >= 128

    chromatic = lab[valid]
    if len(chromatic) == 0:
        return []

    actual_k = min(k, len(chromatic))
    if actual_k == 1:
        mean_c = chromatic.mean(axis=0)
        return [(round(float(mean_c[0]), 3), round(float(mean_c[1]), 3), round(float(mean_c[2]), 3))]

    # Deterministic subsample cap for large high-DPI images
    if len(chromatic) > 25000:
        step = len(chromatic) // 25000
        chromatic = chromatic[::step]

    cv2.setRNGSeed(0)
    criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 20, 1.0)
    _, labels, centers = cv2.kmeans(
        chromatic, actual_k, None, criteria, 3, cv2.KMEANS_PP_CENTERS
    )
    counts = np.bincount(labels.flatten(), minlength=actual_k)
    order = np.argsort(-counts)
    return [
        (
            round(float(centers[idx, 0]), 3),
            round(float(centers[idx, 1]), 3),
            round(float(centers[idx, 2]), 3),
        )
        for idx in order
    ]


def estimate_portrait_gaze_x(rgb: np.ndarray) -> Optional[float]:
    """
    Estimates horizontal gaze/head-turn orientation in [-1.0, 1.0] where negative
    indicates looking left and positive indicates looking right.
    Uses MediaPipe FaceLandmarker if MEDIAPIPE_FACE_LANDMARKER_MODEL is configured,
    falling back offline to OpenCV's bundled Haar face/eye cascades.
    """
    model_env = os.environ.get("MEDIAPIPE_FACE_LANDMARKER_MODEL", "").strip()
    if model_env and Path(model_env).is_file():
        try:
            import mediapipe as mp  # type: ignore[import-not-found]
            from mediapipe.tasks import python as mp_python  # type: ignore[import-not-found]
            from mediapipe.tasks.python import vision as mp_vision  # type: ignore[import-not-found]

            options = mp_vision.FaceLandmarkerOptions(
                base_options=mp_python.BaseOptions(model_asset_path=model_env),
                num_faces=1,
            )
            with mp_vision.FaceLandmarker.create_from_options(options) as landmarker:
                mp_img = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
                res = landmarker.detect(mp_img)
                if res.face_landmarks:
                    lm = res.face_landmarks[0]
                    # Landmark 1: nose tip; 33: right eye outer; 263: left eye outer
                    nose_x = float(lm[1].x)
                    eye_left_x = float(lm[33].x)
                    eye_right_x = float(lm[263].x)
                    inter_ocular = max(1e-4, abs(eye_right_x - eye_left_x))
                    eye_mid_x = 0.5 * (eye_left_x + eye_right_x)
                    raw_gaze = (nose_x - eye_mid_x) / (0.5 * inter_ocular)
                    return round(max(-1.0, min(1.0, raw_gaze)), 4)
        except Exception:
            pass

    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    face_xml = Path(cv2.data.haarcascades) / "haarcascade_frontalface_default.xml"
    eye_xml = Path(cv2.data.haarcascades) / "haarcascade_eye.xml"
    if not face_xml.is_file() or not eye_xml.is_file():
        return None

    face_cascade = cv2.CascadeClassifier(str(face_xml))
    eye_cascade = cv2.CascadeClassifier(str(eye_xml))
    faces = face_cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(48, 48))
    if len(faces) == 0:
        return None

    # Largest detected face
    fx, fy, fw, fh = max(faces, key=lambda rect: int(rect[2]) * int(rect[3]))
    upper_face = gray[fy : fy + int(0.6 * fh), fx : fx + fw]
    eyes = eye_cascade.detectMultiScale(upper_face, scaleFactor=1.1, minNeighbors=3, minSize=(14, 14))
    if len(eyes) < 2:
        return None

    # Take two largest eye detections and measure eye-pair midpoint shift inside face box
    top_eyes = sorted(eyes, key=lambda r: int(r[2]) * int(r[3]), reverse=True)[:2]
    eye_centers_x = [float(ex) + 0.5 * float(ew) for ex, _, ew, _ in top_eyes]
    eye_mid_x = 0.5 * sum(eye_centers_x)
    face_mid_x = 0.5 * float(fw)
    norm_shift = (eye_mid_x - face_mid_x) / max(1.0, 0.25 * float(fw))
    return round(max(-1.0, min(1.0, norm_shift)), 4)


def extract_and_cache_telemetry(
    image_path: Path,
    cache_dir: Path,
    detect_portrait_gaze: bool = True,
) -> FigureTelemetry:
    """
    Computes and caches intrinsic figure telemetry (dimensions, CIE L*a*b* centroids,
    and optional portrait horizontal gaze) keyed by asset content SHA-256.
    """
    raw_bytes = image_path.read_bytes()
    digest = hashlib.sha256(
        f"{TELEMETRY_SCHEMA_VERSION}|{int(detect_portrait_gaze)}|".encode("utf-8") + raw_bytes
    ).hexdigest()

    telem_cache_dir = cache_dir.resolve() / "telemetry"
    telem_cache_dir.mkdir(parents=True, exist_ok=True)
    cache_file = telem_cache_dir / f"{digest}.json"

    if cache_file.exists():
        cached_data = json.loads(cache_file.read_text(encoding="utf-8"))
        return FigureTelemetry(
            asset_sha256=cached_data["asset_sha256"],
            intrinsic_width_px=int(cached_data["intrinsic_width_px"]),
            intrinsic_height_px=int(cached_data["intrinsic_height_px"]),
            has_alpha=bool(cached_data["has_alpha"]),
            dominant_lab_centers=[
                (float(c[0]), float(c[1]), float(c[2]))
                for c in cached_data["dominant_lab_centers"]
            ],
            gaze_x=float(cached_data["gaze_x"]) if cached_data["gaze_x"] is not None else None,
            from_cache=True,
        )

    img = cv2.imread(str(image_path), cv2.IMREAD_UNCHANGED)
    if img is None or img.ndim < 2:
        raise ValueError(f"Cannot decode image for telemetry extraction: {image_path}")

    h_px, w_px = img.shape[:2]
    has_alpha = False
    alpha_mask: Optional[np.ndarray] = None

    if img.ndim == 2:
        rgb = cv2.cvtColor(img, cv2.COLOR_GRAY2RGB)
    elif img.shape[2] == 4:
        has_alpha = True
        alpha_mask = img[:, :, 3]
        rgb = cv2.cvtColor(img, cv2.COLOR_BGRA2RGB)
    else:
        rgb = cv2.cvtColor(img[:, :, :3], cv2.COLOR_BGR2RGB)

    lab_centers = extract_dominant_chromatic_lab(rgb, alpha_mask=alpha_mask, k=3)
    gaze_x = estimate_portrait_gaze_x(rgb) if detect_portrait_gaze else None

    record = FigureTelemetry(
        asset_sha256=digest,
        intrinsic_width_px=int(w_px),
        intrinsic_height_px=int(h_px),
        has_alpha=has_alpha,
        dominant_lab_centers=lab_centers,
        gaze_x=gaze_x,
        from_cache=False,
    )
    cache_file.write_text(json.dumps(asdict(record), indent=2), encoding="utf-8")
    return record
