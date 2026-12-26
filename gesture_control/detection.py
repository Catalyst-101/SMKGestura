"""Detection module: wraps MediaPipe's HandLandmarker and smooths its output."""

from __future__ import annotations

from dataclasses import dataclass

import mediapipe as mp
import numpy as np
from mediapipe.tasks.python import BaseOptions, vision

from config import DetectionConfig, FilterConfig
from gesture_control.filters import OneEuroFilter


@dataclass
class HandData:
    # 21x3 arrays, ordered as in MediaPipe's hand model.
    image: np.ndarray  # Smoothed x/y as a fraction of the frame; used for drawing.
    world: np.ndarray  # Smoothed metres around the hand's centre; used for geometry.
    raw_image: np.ndarray  # Unsmoothed image points; has no lag, used for swipes and cursor.
    aspect: float  # Frame width / height.
    handedness: str
    score: float


def _to_array(landmarks) -> np.ndarray:
    return np.array([(p.x, p.y, p.z) for p in landmarks], dtype=np.float64)


def physical_hand(label, mirrored, swap=False):
    """The bundled Tasks model labels unreflected frames anatomically."""
    if label not in ("Left", "Right"):
        return None
    return ("Left" if label == "Right" else "Right") if mirrored != swap else label


class HandDetector:
    swap = False
    uncertain = False

    def __init__(self, cfg: DetectionConfig, filters: FilterConfig) -> None:
        if not cfg.model_path.exists():
            raise FileNotFoundError(
                f"Hand model not found at {cfg.model_path}. Run `python scripts/download_model.py` once while online."
            )
        options = vision.HandLandmarkerOptions(
            base_options=BaseOptions(model_asset_path=str(cfg.model_path)),
            running_mode=vision.RunningMode.VIDEO,
            num_hands=cfg.num_hands,
            min_hand_detection_confidence=cfg.min_detection_confidence,
            min_hand_presence_confidence=cfg.min_presence_confidence,
            min_tracking_confidence=cfg.min_tracking_confidence,
        )
        self._landmarker = vision.HandLandmarker.create_from_options(options)
        self._last_ts_ms = -1
        self.dual = cfg.num_hands == 2
        self.mirror = True
        self.dominant = "Right"
        self.secondary = None
        self.history = {}
        self.pairs = {
            k: (
                OneEuroFilter(filters.landmark_min_cutoff, filters.landmark_beta, filters.d_cutoff),
                OneEuroFilter(filters.landmark_min_cutoff, 5 * filters.landmark_beta, filters.d_cutoff),
            )
            for k in ("Left", "Right")
        }
        self._image_filter = OneEuroFilter(filters.landmark_min_cutoff, filters.landmark_beta, filters.d_cutoff)
        # World points are in metres, so they span about 1/5 the range of image points,
        # and speeds scale the same way. beta is adjusted to keep the same behaviour.
        self._world_filter = OneEuroFilter(filters.landmark_min_cutoff, filters.landmark_beta * 5.0, filters.d_cutoff)

    def detect(self, rgb: np.ndarray, timestamp: float) -> HandData | None:
        # VIDEO mode requires strictly increasing timestamps.
        ts_ms = max(int(timestamp * 1000), self._last_ts_ms + 1)
        self._last_ts_ms = ts_ms

        image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
        result = self._landmarker.detect_for_video(image, ts_ms)
        self.secondary = None
        if self.dual:
            return self.assign(result, timestamp, rgb.shape[1] / rgb.shape[0])
        if not result.hand_landmarks:
            return None

        raw_image = _to_array(result.hand_landmarks[0])
        raw_world = _to_array(result.hand_world_landmarks[0])
        category = result.handedness[0][0]
        return HandData(
            image=self._image_filter(raw_image, timestamp),
            world=self._world_filter(raw_world, timestamp),
            raw_image=raw_image,
            aspect=rgb.shape[1] / rgb.shape[0],
            handedness=physical_hand(category.category_name, self.mirror, self.swap),
            score=category.score,
        )

    def assign(self, result, t, aspect):
        self.secondary = None
        self.uncertain = False
        candidates = {}
        for points, world, labels in zip(result.hand_landmarks, result.hand_world_landmarks, result.handedness):
            if not labels:
                continue
            label = labels[0]
            role = physical_hand(label.category_name, self.mirror, self.swap)
            if not role or label.score < 0.70:
                self.uncertain = True
                continue
            if role in candidates:
                self.uncertain = True
                return None
            candidates[role] = (_to_array(points), _to_array(world), label.score)
        # Never force a second identity. Reject overlap or a jump onto the other track.
        if len(candidates) == 2:
            wrists = [v[0][0, :2] for v in candidates.values()]
            if np.linalg.norm((wrists[0] - wrists[1]) * [aspect, 1]) < 0.055:
                self.uncertain = True
                return None
        primary = None
        for role, (raw, world, score) in candidates.items():
            prior = self.history.get(role)
            opposite = self.history.get("Left" if role == "Right" else "Right")
            here = raw[0, :2]
            if opposite and t - opposite[1] < 0.22 and np.linalg.norm(here - opposite[0]) < 0.09:
                if not prior or t - prior[1] > 0.22 or np.linalg.norm(here - prior[0]) > 0.12:
                    self.uncertain = True
                    continue
            a, b = self.pairs[role]
            if not prior or t - prior[1] > 0.25:
                a.reset()
                b.reset()
            self.history[role] = (here, t)
            data = HandData(a(raw, t), b(world, t), raw, aspect, role, score)
            if role == self.dominant:
                primary = data
            else:
                self.secondary = data
        return primary

    def reset_filters(self) -> None:
        """Forget motion history, so a returning hand does not slide in from its old position."""
        self._image_filter.reset()
        self._world_filter.reset()

    def close(self) -> None:
        self._landmarker.close()
