# SMKGestura — Human-Computer Interaction (HCI) Evaluation & Design Report

**Product:** SMKGestura  
**Tagline:** *Your hands. Your interface.*  
**Version:** 1.0.0  
**Course Context:** Human-Computer Interaction & Computer Graphics  
**Evaluation Status:** Interface implementation complete; automated non-hardware regression tests executed; empirical human usability testing and live webcam hardware trials marked `[Pending Evaluation]`.

---

## 1. Design Objectives

SMKGestura reimagines the open-source HandGestureSoftware engine as a cohesive, desktop-grade touchless virtual workspace. The redesign pursues five primary HCI and engineering objectives:

1. **System Transparency & Trust:** Webcam-driven desktop control introduces elevated risk of unintended clicks, keystrokes, or privacy anxiety. Every active mode (Idle, Active Control, Practice Simulation, Paused, Camera Offline) must remain unmistakably legible across the top bar, sidebar, dashboard, live HUD, and pinned mini-view.
2. **Safe Onboarding & Error Prevention:** New users should be able to explore, rehearse, and verify gesture recognition inside an isolated Practice Mode before granting real OS cursor or shortcut control.
3. **Visual Precision & Low Cognitive Load:** Replace ad-hoc dark-only styling with a structured Swiss minimalist grid, clear typographic hierarchy, semantic status badges (combining icons and text rather than relying on color alone), and progressive disclosure of advanced timing parameters.
4. **Accessible Dual-Theme Ergonomics:** Provide Light Mode (`#F5F5F5` / `#FFFFFF`) as the default high-legibility workspace theme alongside an intentional Dark Mode (`#171717` / `#222222`), linked via the Cyber Lime (`#B8F34B`) design system with accessible contrast in both themes.
5. **Preservation of Deterministic Engine Behavior:** Maintain the underlying MediaPipe + One-Euro filter + hold-to-confirm state machine and permission architecture intact without introducing experimental eye tracking or non-functional UI controls.

---

## 2. Target Users

| User Persona | Primary Goals | Key HCI Needs |
|---|---|---|
| **Desktop Productivity & Accessibility Users** | Hands-free cursor movement, clicking, app/URL launching, and media control without physical strain. | Predictable hold-to-confirm feedback, pinch calibration, emergency pause (`Ctrl+Alt+G`), and low false-activation rates. |
| **Presenters & Media Consumers** | Controlling slides, virtual desktops, volume, and media playback from 30–80 cm away. | Glanceable pinned mini-camera view, per-application gesture overrides (e.g., PowerPoint), and unmistakable mode indicators. |
| **Custom Workflow Builders** | Creating custom hand poses and multi-step macros (shortcuts, text, delays, URLs). | Guided 3-step wizard, live pose verification (`TryItPanel`), permission prompts in plain language, and undoable deletions. |
| **University HCI & Graphics Evaluators** | Inspecting live landmark tracking, testing gesture recognition latency, and evaluating usability heuristics. | Real-time FPS & landmark visualization in Cyber Lime, dry-run Practice Mode sandbox, and structured evaluation templates. |

---

## 3. Design Rationale

### 3.1 Swiss Minimalism & Industrial Desktop Aesthetics
Desktop productivity software demands calm, scannable information density rather than decorative gradients, glassmorphism, or oversized hero panels. SMKGestura organizes all controls on a 4px spacing grid (`4, 8, 12, 16, 20, 24, 28, 32 px`) with restrained `6–10 px` border radii, `1 px` structural dividers, and zero decorative blur or neon glow effects.

### 3.2 Cyber Lime Design System & Dual-Theme Contrast
- **Strategic Accent Usage:** Cyber Lime (`#B8F34B`) is reserved strictly for high-salience signifiers: primary calls to action (`Start`, `Add gesture`, `Save`), active navigation border accents, toggle switches, slider tracks, and real-time hand skeleton tracking overlays.
- **Accessible Text Pairing:** Because `#B8F34B` has low luminance contrast against pure white (`#FFFFFF`), SMKGestura never places raw `#B8F34B` text on light surfaces. Light Mode pairs `#B8F34B` button fills with `#171717` text (`13.7:1` contrast) and uses deep olive-lime `#3F6208` for accent text on `#FFFFFF`/`#EEF9D2`. Semantic status colors (`#63D471` Success, `#F4B942` Warning, `#E85D5D` Error, `#5C8DFF` Info) use darkened high-contrast text variants on light surfaces and always pair color with geometric vector icons and text labels.

### 3.3 Navigation & Information Architecture
The original 5-page flat sidebar (`Home`, `Gestures`, `Apps`, `Permissions`, `Settings`) hid calibration inside a Settings button, mixed gesture browsing with learning, and lacked a dedicated About/Licensing view. SMKGestura restructures navigation into three logical tiers inside a collapsible sidebar (`228 px` expanded / `66 px` icon-only collapsed):
- **Workspace:** `Dashboard`, `Gestures`, `Applications`, `Practice`
- **Configuration:** `Calibration`, `Permissions`
- **Support & System (bottom-anchored):** `Gesture Guide`, `Settings`, `About`

---

## 4. Applicable HCI Principles

| Principle | Concrete Application in SMKGestura |
|---|---|
| **Fitts's Law** | Primary controls (`Start` / `Stop`, `Pause`, `Practice mode`, `Add gesture`, `Begin Calibration`) have generous hit targets (`min-height >= 34–40 px`), pinned header placement, and zero-overlap spacing. |
| **Hick's Law** | Gestures page introduces category filter pills (`All`, `Cursor & Navigation`, `Media & System`, `Custom`, `Pose Library`) and search; Settings separates into 7 clean thematic cards. |
| **Gestalt Principles (Proximity, Similarity, Enclosure)** | Related settings, permission categories, and camera telemetry badges are grouped into bordered cards with consistent `8–12 px` internal spacing and clear `12 px` inter-card gaps. |
| **Affordances & Signifiers** | Interactive cards (`poseCard`) show hover surface shifts and pointer cursors; disabled ready-made poses explain *why* they are locked (`Used by your "..." gesture`). |
| **Mode-Error Prevention** | Practice Mode displays an explicit `Safe Simulation Guarantee` banner and badge; active desktop control vs. practice vs. paused states are mirrored in the Top Bar, Sidebar footer, Dashboard status tile, and Pinned Camera caption. |
| **Progressive Disclosure** | Timing sliders (`hold_frames`, `cooldown_s`) are tucked inside `MoreOptions` in gesture dialogs; advanced multi-step macro editing is separated from the single-action dropdown via `Do several things in a row`. |
| **Accessible Keyboard Navigation & Contrast** | Custom `Toggle` controls support `Qt.StrongFocus` keyboard focus rings, all widgets obey `QPalette` and QSS focus borders, and text sizes follow a desktop hierarchy (`26 px` page title, `18 px` section, `14 px` component, `13 px` body, `12 px` secondary, `11 px` status). |

---

## 5. Heuristic Evaluation (Nielsen's 10 Usability Heuristics)

Severity scale: **0** = Not a usability problem, **1** = Cosmetic, **2** = Minor, **3** = Major, **4** = Usability catastrophe.

| # | Heuristic | Relevant Interface Component | Identified Usability Issue (Pre-Redesign Gap) | Severity | Recommended Improvement | Implementation Status |
|---|---|---|---|---|---|---|
| 1 | **Visibility of system status** | Top Bar, Dashboard Preview, Pinned Camera, Practice Page | Camera connection state, hand detection state, and real-time FPS were buried inside raw OpenCV text or split across plain labels; Practice Mode vs. Active Control lacked a persistent top-level distinction. | 3 | Add persistent icon+text `StatusBadge` pills in the Top Bar and Preview header (`Camera Offline/Live`, `Hand Detected/No Hand`, live FPS, `Active Control` vs. `Practice Mode`), plus real-time recognition feedback on the Practice page. | **Implemented** |
| 2 | **Match between system and the real world** | Gestures, Gesture Guide, Calibration, Settings | Technical terms (`hold_frames`, `cooldown_s`, `pinch_ratio`) can confuse non-technical users; gesture learning required opening modal dialogs one by one. | 2 | Keep plain-language summaries (`0.3 s`, `Open File Explorer`), add a dedicated `Gesture Guide` encyclopedia with animated hand demos, and present Calibration as a plain 2-step physical pose guide. | **Implemented** |
| 3 | **User control and freedom** | Gestures (Undo Delete), Dashboard, Top Bar, Emergency Pause | Deleting a custom gesture was immediately irreversible after confirmation; stopping/pausing tracking from sub-pages required returning to Home. | 3 | Add an inline **Undo** banner (`undo_banner`) after custom gesture deletion (restoring gesture + per-app overrides), expose Start/Stop in the Top Bar on sub-pages, and keep `Ctrl+Alt+G` emergency pause visible across pages. | **Implemented** |
| 4 | **Consistency and standards** | Global Design System, Sidebar, Icons, Light/Dark Themes | Original UI used an inconsistent dark-only teal palette with hardcoded colors inside custom painters (`illustrations.py`) and no Light Mode option. | 2 | Centralize all tokens in `theme.py` (Cyber Lime Light default + Dark Mode), unify vector line icons in `icons.py`, and dynamically theme all custom `QPainter` canvases and dialogs. | **Implemented** |
| 5 | **Error prevention** | Practice Page, Wizard, StepEditor, Permissions | Users could accidentally start active desktop control when intending to practice, or disable permissions without realizing which gestures depend on them. | 3 | Provide a dedicated `Practice` page locked to `DryRunController`, validate hotkey/URL/wait steps inline before saving, prevent duplicate pose collisions in `GestureWizard`, and warn with affected gesture names before disabling permissions. | **Implemented** |
| 6 | **Recognition rather than recall** | Gestures Page, Practice Page, Apps Page | Long vertical gesture lists lacked search/category filters; users had to remember what a pose looked like or search manually across 11+ items. | 2 | Add real-time search and category filter pills on `Gestures` and `Applications`, show visual hand illustrations inline on every gesture row, and display expected actions alongside live demos on `Practice`. | **Implemented** |
| 7 | **Flexibility and efficiency of use** | Collapsible Sidebar, Dashboard Quick Access, Per-App Overrides | Fixed-width sidebar consumed screen real estate on smaller displays; jumping from Dashboard to Calibration or Apps required extra navigation steps. | 2 | Implement a collapsible icon-only sidebar (`228 px` <-> `66 px`) with tooltips, add a `Quick Access` 2x2 grid and preview `Expand` toggle on Dashboard, and add search filtering to `Applications` and `AppOverridesDialog`. | **Implemented** |
| 8 | **Aesthetic and minimalist design** | Entire Application Shell & Cards | Legacy dark teal aesthetic and ungrouped welcome/settings blocks felt utilitarian and lacked visual hierarchy. | 2 | Apply Swiss grid spacing, crisp 1px borders, restrained Cyber Lime accents, compact dismissible welcome card, and clean section grouping across Settings and Permissions. | **Implemented** |
| 9 | **Help users recognize, diagnose, and recover from errors** | Calibration Page, RecordPoseDialog, Permissions Page | Failed recordings, missing hands, or Windows-level camera blocks showed plain text without clear recovery paths. | 3 | Add semantic `Banner` alerts (`warning`/`error`) with explicit recovery steps (lighting, 30–80 cm framing, Windows privacy shortcut link, and `Recalibrate` / `Try again` actions). | **Implemented** |
| 10 | **Help and documentation** | Gesture Guide Page, About Page, Welcome Banner | Guidance was scattered across modal dialogs and README; in-app troubleshooting and license notices were minimal. | 2 | Add dedicated `Gesture Guide` (animated demos, step-by-step instructions, troubleshooting) and `About` (offline privacy guarantees, runtime stack, MIT license & third-party notices) pages. | **Implemented** |

---

## 6. Usability Testing Methodology

### 6.1 Participant Profile & Environment Setup
- **Target Sample Size:** 5–8 participants (university students / desktop users with varied webcam experience).
- **Hardware / Software Environment:** Windows 11 laptop or desktop with integrated/USB webcam (`>= 640x480 @ 30 FPS`), even front lighting, SMKGestura running in default Light Mode (`settings.json` reset to clean defaults prior to each session).
- **Protocol:** Think-aloud protocol with moderator observation sheet; participants are briefed that camera frames stay strictly local and are never recorded.

### 6.2 Structured Usability Testing Tasks

| Task ID | Task Name | User Scenario & Prompt | Success Criteria |
|---|---|---|---|
| **T1** | **Start Gesture Tracking** | *"Open SMKGestura and start webcam hand tracking in safe Practice Mode."* | Participant enables Practice Mode and starts tracking; camera feed and live status indicators become active. |
| **T2** | **Learn a Default Gesture** | *"Find out how to perform the 'Volume pinch' or 'Peace sign' gesture and identify what it does."* | Participant opens `Gesture Guide` or clicks `Watch how` on `Gestures` and correctly states the pose steps and mapped action. |
| **T3** | **Move and Click the Cursor** | *"Switch to Active Control (or use the Practice Aim Sandbox), point to move the cursor, and pinch to select a target."* | Participant enters `POINTER` mode, aims at the target, and triggers a pinch click cleanly without unintended drags. |
| **T4** | **Create a Custom Gesture** | *"Add a new custom gesture using the 'Rock sign' pose (or record your own pose) that opens a website or mutes audio."* | Participant completes the 3-step `GestureWizard` and verifies recognition in `TryItPanel` or `Gestures`. |
| **T5** | **Enter and Exit Practice Mode** | *"Navigate to Practice Mode, test a gesture safely, then stop practice tracking."* | Participant confirms safe simulation banner, observes live recognition feedback, and exits cleanly. |
| **T6** | **Perform Hand Calibration** | *"Calibrate the pinch sensitivity to match your hand."* | Participant completes both Guided Calibration steps (`Closed Pinch` -> `Wide Spread`) and observes saved status. |
| **T7** | **Switch Themes** | *"Switch the interface from Light Mode to Dark Mode and back to Light Mode."* | Participant locates the top bar or Settings theme toggle and verifies immediate visual transition. |
| **T8** | **Change a Permission** | *"Disable the 'Open websites' permission (or enable 'Type text') and observe the effect."* | Participant navigates to `Permissions`, reads the confirmation/dependency prompt, and toggles the permission. |
| **T9** | **Pause Gesture Control** | *"Pause gesture recognition temporarily without stopping the camera, then resume."* | Participant uses the `Pause` button or `Ctrl+Alt+G` hotkey and verifies `Paused` status across UI indicators. |

---

## 7. Evaluation Metrics & Data Collection Templates

> **Integrity Notice:** No participant sessions or live webcam human trials have been conducted in this environment. All empirical fields below are intentionally marked `[Pending Evaluation]` and must only be populated from real observed user sessions.

### 7.1 Quantitative Usability & Recognition Metrics

| Metric | Definition / Measurement Method | Target Benchmark | Observed Result |
|---|---|---|---|
| **Task Completion Rate (TCR)** | Percentage of tasks T1–T9 completed independently without moderator intervention. | >= 90% | `[Pending Evaluation]` |
| **Mean Task Completion Time** | Elapsed seconds from task prompt end to task completion criterion per task T1–T9. | Task-dependent (10–60 s) | `[Pending Evaluation]` |
| **Number of User Errors** | Count of wrong navigation clicks, failed form validations, or mode confusions per session. | <= 2 per session | `[Pending Evaluation]` |
| **Gesture Recognition Success Rate** | `(Correctly recognized intended gestures / Total intended attempts) x 100%`. | >= 85% | `[Pending Evaluation]` |
| **False Gesture Activation Rate** | Number of unintended actions triggered per 5 minutes of active use. | <= 1 per 5 min | `[Pending Evaluation]` |
| **Interaction Response Latency** | End-to-end camera frame + MediaPipe inference + stability hold delay (`ms`). | Inference <= 30 ms | `[Pending Evaluation]` (live hardware) |
| **User Satisfaction (Post-Task)** | 1–5 Likert rating per task (`1 = Very Difficult`, `5 = Very Easy`). | >= 4.0 / 5.0 | `[Pending Evaluation]` |
| **System Usability Scale (SUS)** | Standard 10-item Brooke (1996) questionnaire scored 0–100. | >= 75.0 | `[Pending Evaluation]` |

### 7.2 Participant Task Recording Template

| Participant ID | T1 Time / Pass | T2 Time / Pass | T3 Time / Pass | T4 Time / Pass | T5 Time / Pass | T6 Time / Pass | T7 Time / Pass | T8 Time / Pass | T9 Time / Pass | Errors | False Triggers |
|---|---|---|---|---|---|---|---|---|---|---|---|
| P01 | `[Pending]` | `[Pending]` | `[Pending]` | `[Pending]` | `[Pending]` | `[Pending]` | `[Pending]` | `[Pending]` | `[Pending]` | `[Pending]` | `[Pending]` |
| P02 | `[Pending]` | `[Pending]` | `[Pending]` | `[Pending]` | `[Pending]` | `[Pending]` | `[Pending]` | `[Pending]` | `[Pending]` | `[Pending]` | `[Pending]` |
| P03 | `[Pending]` | `[Pending]` | `[Pending]` | `[Pending]` | `[Pending]` | `[Pending]` | `[Pending]` | `[Pending]` | `[Pending]` | `[Pending]` | `[Pending]` |
| P04 | `[Pending]` | `[Pending]` | `[Pending]` | `[Pending]` | `[Pending]` | `[Pending]` | `[Pending]` | `[Pending]` | `[Pending]` | `[Pending]` | `[Pending]` |
| P05 | `[Pending]` | `[Pending]` | `[Pending]` | `[Pending]` | `[Pending]` | `[Pending]` | `[Pending]` | `[Pending]` | `[Pending]` | `[Pending]` | `[Pending]` |

### 7.3 System Usability Scale (SUS) Questionnaire Template

Rate each statement from **1 (Strongly Disagree)** to **5 (Strongly Agree)**:

1. I think that I would like to use SMKGestura frequently. `[ 1 | 2 | 3 | 4 | 5 ]`
2. I found SMKGestura unnecessarily complex. `[ 1 | 2 | 3 | 4 | 5 ]`
3. I thought SMKGestura was easy to use. `[ 1 | 2 | 3 | 4 | 5 ]`
4. I think that I would need the support of a technical person to be able to use SMKGestura. `[ 1 | 2 | 3 | 4 | 5 ]`
5. I found the various functions in SMKGestura were well integrated. `[ 1 | 2 | 3 | 4 | 5 ]`
6. I thought there was too much inconsistency in SMKGestura. `[ 1 | 2 | 3 | 4 | 5 ]`
7. I would imagine that most people would learn to use SMKGestura very quickly. `[ 1 | 2 | 3 | 4 | 5 ]`
8. I found SMKGestura very cumbersome to use. `[ 1 | 2 | 3 | 4 | 5 ]`
9. I felt very confident using SMKGestura. `[ 1 | 2 | 3 | 4 | 5 ]`
10. I needed to learn a lot of things before I could get going with SMKGestura. `[ 1 | 2 | 3 | 4 | 5 ]`

**SUS Scoring Formula:**  
`SUS = 2.5 * (sum(odd_items - 1) + sum(5 - even_items))` -> Score range `0–100`.  
**Collected Mean SUS Score:** `[Pending Evaluation]`

---

## 8. Identified Limitations

1. **Hardware & Lighting Dependency:** Gesture tracking relies on a physical monocular RGB webcam; low light increases camera exposure times (reducing FPS) and strong backlighting degrades landmark confidence.
2. **Foreground App Monitoring Scope:** Per-application foreground window detection (`app_watch.py`) uses Win32 APIs and is currently Windows-specific.
3. **Gesture Vocabulary Bounds:** Built-in pointer mode supports cursor movement, left-click, drag, and double-click, but does not yet include native scroll wheel or right-click gestures (users can map shortcuts via custom gestures).
4. **Empirical User Testing Pending:** Automated headless Qt GUI and recognizer fixture tests are verified, while live webcam trials and human SUS scoring remain pending physical test sessions.

---

## 9. Future Improvements

1. **Execute Empirical User Study:** Conduct moderated sessions with 5–8 participants using the Section 6–7 templates and iterate on any discovered bottlenecks.
2. **Scroll & Right-Click Touchless Gestures:** Add ergonomic continuous scrolling and secondary-click gestures inside `POINTER` mode.
3. **Adaptive Calibration Feedback:** Visualize live pinch ratio bars in real time on the Calibration page so users can see their thumb-index ratio relative to `pinch_on_ratio` / `pinch_off_ratio`.
4. **Export/Import Gesture Profiles:** Allow users to back up and share `settings.json` and `calibration.json` profiles directly from Settings.
