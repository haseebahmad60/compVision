"""Lightweight $1$ gesture recognizer for magic drawing runes."""

from __future__ import annotations

import math

__all__ = ["RuneRecognizer"]


def resample(points: list[tuple[float, float]], n: int) -> list[tuple[float, float]]:
    """Resample a path of points into n equidistant points."""
    if not points:
        return [(0.0, 0.0)] * n
    if len(points) == 1:
        return [points[0]] * n

    dists = [0.0]
    for i in range(1, len(points)):
        dists.append(dists[-1] + math.dist(points[i], points[i - 1]))

    total_dist = dists[-1]
    if total_dist < 1e-5:
        return [points[0]] * n

    resampled = []
    for i in range(n):
        target = (i / (n - 1)) * total_dist
        idx = 0
        while idx < len(dists) - 1 and dists[idx + 1] < target:
            idx += 1
        d0 = dists[idx]
        d1 = dists[idx + 1]
        if abs(d1 - d0) < 1e-6:
            resampled.append(points[idx])
        else:
            t = (target - d0) / (d1 - d0)
            p0 = points[idx]
            p1 = points[idx + 1]
            resampled.append((
                p0[0] + t * (p1[0] - p0[0]),
                p0[1] + t * (p1[1] - p0[1])
            ))
    return resampled


def centroid(points: list[tuple[float, float]]) -> tuple[float, float]:
    """Find the geometric center of a point set."""
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    return sum(xs) / len(points), sum(ys) / len(points)


def rotate_to_zero(points: list[tuple[float, float]]) -> list[tuple[float, float]]:
    """Rotate points around centroid so the first point is at angle 0."""
    cx, cy = centroid(points)
    theta = math.atan2(points[0][1] - cy, points[0][0] - cx)
    cos_t = math.cos(-theta)
    sin_t = math.sin(-theta)
    rotated = []
    for x, y in points:
        nx = (x - cx) * cos_t - (y - cy) * sin_t + cx
        ny = (x - cx) * sin_t + (y - cy) * cos_t + cy
        rotated.append((nx, ny))
    return rotated


def scale_to_square(points: list[tuple[float, float]], size: float = 100.0) -> list[tuple[float, float]]:
    """Scale points uniformly to fit within a bounding box centered at origin."""
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)
    w = max_x - min_x
    h = max_y - min_y
    scale = size / max(w, h, 1e-6)
    cx, cy = centroid(points)

    scaled = []
    for x, y in points:
        nx = (x - cx) * scale
        ny = (y - cy) * scale
        scaled.append((nx, ny))
    return scaled


def path_distance(path1: list[tuple[float, float]], path2: list[tuple[float, float]]) -> float:
    """Calculate the average Euclidean distance between corresponding points in two paths."""
    if len(path1) != len(path2) or not path1:
        return 999999.0
    return sum(math.dist(p1, p2) for p1, p2 in zip(path1, path2, strict=True)) / len(path1)


class RuneRecognizer:
    """A lightweight $1$ Gesture Recognizer template matcher for rune shapes."""

    def __init__(self) -> None:
        """Define and pre-process standard shape templates."""
        self._templates: dict[str, list[tuple[float, float]]] = {}
        self._init_templates()

    def recognize(
        self,
        stroke: list[tuple[float, float]],
        *,
        min_stroke_length: float = 100.0,
        closure_ratio_threshold: float = 0.35,
        min_confidence: float = 0.70,
        margin_threshold: float = 0.08,
    ) -> str | None:
        """Attempt to recognize a stroke as one of the 5 pre-defined templates.

        Args:
            stroke: Collected raw points of a single drawing stroke.
            min_stroke_length: Minimum total path length in pixels.
            closure_ratio_threshold: Maximum ratio of start-end distance over bounding box size.
            min_confidence: Minimum similarity threshold.
            margin_threshold: Minimum difference in confidence between best and second best match.

        Returns:
            The name of the matched rune ('circle', 'triangle', 'square', 'star', 'infinity')
            or None if no match meets the strict validation criteria.
        """
        if len(stroke) < 8:
            return None

        # 1. Minimum stroke size check (total path length)
        total_length = 0.0
        for i in range(1, len(stroke)):
            total_length += math.dist(stroke[i], stroke[i - 1])
        if total_length < min_stroke_length:
            return None

        # 2. Closure check
        # Get bounding box size
        xs = [p[0] for p in stroke]
        ys = [p[1] for p in stroke]
        w = max(xs) - min(xs)
        h = max(ys) - min(ys)
        box_size = max(w, h, 1e-6)

        start_end_dist = math.dist(stroke[0], stroke[-1])
        if start_end_dist / box_size > closure_ratio_threshold:
            # Paths must be closed to prevent false activation
            return None

        # 3. Normalize the drawn stroke
        resampled = resample(stroke, 64)
        rotated = rotate_to_zero(resampled)
        normalized = scale_to_square(rotated, size=100.0)

        # 4. Match against templates
        matches: list[tuple[str, float]] = []
        for name, template in self._templates.items():
            dist = path_distance(normalized, template)
            # Convert average distance (0 to ~100) into a confidence score (0.0 to 1.0)
            confidence = max(0.0, 1.0 - (dist / 100.0))
            matches.append((name, confidence))

        # Sort by confidence descending
        matches.sort(key=lambda x: x[1], reverse=True)
        best_name, best_conf = matches[0]
        second_name, second_conf = matches[1]

        # 5. Best-vs-second confidence margin & minimum confidence checks
        if best_conf >= min_confidence and (best_conf - second_conf) >= margin_threshold:
            return best_name

        return None

    def _init_templates(self) -> None:
        raw_shapes: dict[str, list[tuple[float, float]]] = {}

        # 1. Circle
        circle = []
        for i in range(64):
            theta = i * 2.0 * math.pi / 63.0
            circle.append((math.cos(theta) * 50.0, math.sin(theta) * 50.0))
        raw_shapes["circle"] = circle

        # 2. Square
        square = []
        # Connect (-50, -50) -> (50, -50) -> (50, 50) -> (-50, 50) -> (-50, -50)
        for i in range(16):
            square.append((-50.0 + i * 6.25, -50.0))
        for i in range(16):
            square.append((50.0, -50.0 + i * 6.25))
        for i in range(16):
            square.append((50.0 - i * 6.25, 50.0))
        for i in range(16):
            square.append((-50.0, 50.0 - i * 6.25))
        raw_shapes["square"] = square

        # 3. Triangle
        triangle = []
        # Equilateral triangle vertices: (0, -50), (43.3, 25), (-43.3, 25)
        # We divide 64 points into 3 segments: 21, 21, 22 points
        for i in range(21):
            t = i / 21.0
            triangle.append((t * 43.3, -50.0 + t * 75.0))
        for i in range(21):
            t = i / 21.0
            triangle.append((43.3 - t * 86.6, 25.0))
        for i in range(22):
            t = i / 21.0
            triangle.append((-43.3 + t * 43.3, 25.0 - t * 75.0))
        raw_shapes["triangle"] = triangle

        # 4. Star
        star = []
        # 5-pointed star. We alternate outer radius 50 and inner radius 20
        angles = [i * math.pi / 5.0 for i in range(11)]
        points = []
        for index, angle in enumerate(angles):
            r = 50.0 if index % 2 == 0 else 20.0
            points.append((math.sin(angle) * r, -math.cos(angle) * r))
        # Resample points to 64 points
        star = resample(points, 64)
        raw_shapes["star"] = star

        # 5. Infinity
        infinity = []
        # Lemniscate of Bernoulli: x = a*cos(t)/(1+sin^2(t)), y = a*sin(t)*cos(t)/(1+sin^2(t))
        for i in range(64):
            t = i * 2.0 * math.pi / 63.0
            denom = 1.0 + (math.sin(t) ** 2.0)
            x = (50.0 * math.cos(t)) / denom
            y = (50.0 * math.sin(t) * math.cos(t)) / denom
            # Map Lemniscate to standard coordinates
            infinity.append((x, y))
        raw_shapes["infinity"] = infinity

        # Normalize all templates so they align perfectly
        for name, pts in raw_shapes.items():
            res = resample(pts, 64)
            rot = rotate_to_zero(res)
            self._templates[name] = scale_to_square(rot, size=100.0)
