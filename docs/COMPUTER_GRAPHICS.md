# Rendering tracked hands and strings

## Desktop ink

See [annotation graphics and file format](ANNOTATION.md#engineering-notes) for the editable vector layer, path stroking, geometric hit testing, inverse erasure masks, affine transforms, alpha composition and high-DPI display mapping. The 3D landmark inspector below remains independent.

`HandData.world` holds 21 filtered XYZ coordinates in metres around the detected hand. These are model estimates, separate from normalized image coordinates. Use Workspace → 3D hand or Split view. Drag or use arrows to orbit, Q/E to roll, wheel or +/− to zoom, R or Reset for the front. Front, Side and Top set fixed orientations. View toggles axes, grid, tips, numbering and perspective. Choose joints, bones or both.

## Transformations in gui/spatial.py

For each hand subtract its own centroid, scale the local skeleton by the aspect-corrected image radius divided by the largest world radius (floor 0.001), then translate x and y by the image centroid relative to frame centre. Both hands share a camera plane. For column vectors apply R = Rz Ry Rx. The implementation stores rows and multiplies by R transpose. With c and s denoting cosine and sine of each respective angle, the matrices are

```text
Rx = [1 0 0; 0 c -s; 0 s c]
Ry = [c 0 s; 0 1 0; -s 0 c]
Rz = [c -s 0; s c 0; 0 0 1]
```

Orthographic mode keeps x,y. Perspective scales by 4/max(2,4+z). Map to logical pixels using 0.94 × min(width/aspect,height) × zoom plus viewport center. The older centered projection is still used for isolated world-only fixtures. Qt y increases downward. Zoom is clamped to 0.35–3.

QPainter draws antialiased joint disks and line segments using HAND_CONNECTIONS, with depth-dependent size, wrist and fingertip accents. Average bone z and joint z determine far-to-near order. Painter sorting approximates occlusion, so crossed bones can be imperfect. There is no mesh, calibrated physical depth or GPU depth buffer. Grid is screen aligned. Axes rotate with the model.

One snapshot replaces the previous sample. Each hand fades out independently after loss and expires after 350 ms. Green follows the primary role and blue the secondary. The role filter affects only rendering. The preview and 3D view share inference. The [example](presentation_evidence/light_recorded_thumb_fixture.png) renders an existing recorded thumb landmark fixture. It is an isolated renderer check, not a live capture.

See [Air Strings](AIR_STRINGS.md) for the finite-segment intersections and time-based vibration renderer.
