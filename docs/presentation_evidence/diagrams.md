# Implementation diagrams

## Runtime ownership

```mermaid
flowchart LR
    Camera[OpenCV capture] --> Engine[MediaPipe and geometric recognition]
    Engine --> Gate{Interaction coordinator}
    Gate -->|Normal| Mapper[ActionMapper]
    Gate -->|Activate| Wheel[Wheel sectors and explicit confirmation]
    Gate -->|Pose prefix| Sequence[Sequence matching]
    Mapper --> Router[ProfileRouter and permissions]
    Wheel --> Router
    Sequence --> Router
    Router --> Runner[StepRunner]
    Runner --> Controller[Real or simulated controller]
    Engine --> Snapshot[One latest world sample]
    Snapshot --> Render[Qt 3D projection]
    Engine --> HUD[OpenCV HUD and Qt preview]
```

## Gesture sequence and wheel

```mermaid
stateDiagram-v2
    Idle --> Wheel: Shortcut or held activation
    Wheel --> Wheel: Move through sectors
    Wheel --> Guard: New confirmation over armed sector
    Wheel --> Release: Cancel or tracking loss
    Idle --> Prefix: Stable matching pose
    Prefix --> Prefix: Valid next pose
    Prefix --> Guard: Full match or pending shorter winner
    Prefix --> Release: Error or expiry without match
    Guard --> Worker: Allowed and available
    Guard --> Release: Blocked
    Worker --> Release: Finish or interrupt
    Release --> Idle: Neutral or no hand
```

Emergency pause supersedes every active state.

