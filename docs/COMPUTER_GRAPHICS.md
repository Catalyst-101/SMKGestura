# Rendering a tracked hand

## Window scene and ink

The new overview uses CPU-side NumPy transforms and QPainter software rendering. Each real window gets a rectangle in local space. Scale, yaw and translation place it in the scene. The camera applies pitch, yaw and a translation of −9 on z. A perspective divide scales x and inverted y by 1.45 × zoom × the smaller viewport dimension divided by depth. QTransform maps a reference rectangle onto the projected quadrilateral. Average depth determines paint order and reverse-order point-in-polygon tests pick the visible panel. Crossing panels can expose the limits of this approximation. Layout interpolation moves 23% toward the goal per timer tick. DWM supplies a separate native preview on request.

Arrange maps physical monitor work rectangles to a fitted Qt canvas with a uniform scale. Pointer movement maps back to monitor pixels. Two-hand size changes use an aspect-corrected wrist distance ratio. Annotation uses monitor-local Qt coordinates and quadratic midpoint interpolation, arrowhead vectors, shape and text paths, image-bound clipping, antialiasing, source-over alpha and a clear composition mode for erasing. Undo retains up to 60 prior stroke lists. The laser is painted separately and omitted from exported ink. Editable files normalize points by display size.

`HandData.world` holds 21 filtered XYZ coordinates in metres around the detected hand. These are model estimates, separate from normalized image coordinates. Use Workspace → 3D hand or Split view. Drag or use arrows to orbit, Q/E to roll, wheel or +/− to zoom, R or Reset for the front. Front, Side and Top set fixed orientations. View toggles axes, grid, tips, numbering and perspective. Choose joints, bones or both.

## Transformations in gui/spatial.py

For each point p subtract the centroid. For column vectors apply R = Rz Ry Rx. The implementation stores rows and multiplies by R transpose. With c and s denoting cosine and sine of each respective angle, the matrices are

```text
Rx = [1 0 0; 0 c -s; 0 s c]
Ry = [c 0 s; 0 1 0; -s 0 c]
Rz = [c -s 0; s c 0; 0 0 1]
```

Divide by the largest rotated radius with a 0.001 floor. This removes global movement and size changes while preserving relative articulation. Orthographic mode keeps x,y. Perspective multiplies them by 4/(4+z), equivalent to a fixed view offset of four normalized radii. Map to logical pixels using 0.39 × min(width,height) × zoom plus viewport center. Qt y increases downward. Zoom is clamped to 0.35–3.

QPainter draws antialiased joint disks and line segments using HAND_CONNECTIONS, with depth-dependent size, wrist and fingertip accents. Average bone z and joint z determine far-to-near order. Painter sorting approximates occlusion, so crossed bones can be imperfect. There is no mesh, calibrated physical depth or GPU depth buffer. Grid is screen aligned. Axes rotate with the model.

One snapshot replaces the previous sample. Missing, stale or malformed coordinates clear the hand. The preview and 3D view share inference. The [example](presentation_evidence/light_recorded_thumb_fixture.png) renders an existing recorded thumb landmark fixture. It is an isolated renderer check, not a live capture.
