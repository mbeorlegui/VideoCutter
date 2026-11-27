# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

- **Primary users:** Sports coaches and match video analysts preparing tactical video clips for team talks, match reviews, and player feedback sessions.
- **Technical profile:** Primarily non-technical or semi-technical coaching staff who need fast, reliable video cutting without learning full non-linear editing suites.

## Product Purpose

VideoCutter enables coaches and analysts to turn full match recordings (local files or YouTube/direct video links) and a plain list of time ranges into frame-accurate tactical clips—exported either as a single ordered compilation video or as separate named clips—in minutes from a single unified desktop workspace.

Success means a coach can paste or drop a match video and a timestamp sheet, catch any malformed or out-of-range timestamps immediately before processing, export cleanly without watermarks or accounts, and revisit past match sessions from local history.

## Positioning

- **Timeline-free batch speed:** Paste or import a plain-text list of timestamp ranges with optional tactical titles and process an entire match analysis from one screen—no timeline scrubbing, track juggling, or complex project setup.
- **100% local, free, and private:** Runs locally with bundled FFmpeg/FFprobe and `yt-dlp`, with no watermarks, no subscriptions, and no mandatory cloud accounts (unlike paid sports analysis suites or upload-limited web clippers).
- **Zero-friction simplicity:** Purpose-built for non-technical coaching workflows, avoiding the steep learning curve of general-purpose editors like DaVinci Resolve or Premiere Pro.
- **Unified local + URL workflow with reusable history:** Handles both local match files and YouTube/direct links in the same interface while keeping a lightweight local session history (storing paths/URLs and timestamp lists without duplicating large video files).

## Operating Context

- **Environment:** Desktop workstation or laptop running Windows (64-bit), often used during evening/post-match review sessions as well as daytime prep before training or team talks.
- **Core workflow:**
  1. Select a local match video (browse or drag-and-drop) or paste a YouTube/direct URL with target download resolution (default `720p`).
  2. Paste, type, or import (`.txt`/`.csv` or drag-and-drop) a list of timestamp ranges with optional tactical titles, validated live row-by-row before export.
  3. Export as a single ordered merged video or separate ordered clips, optionally burning a discreet 3-second title badge in the top corner, and open the output folder directly when finished.
- **Materials & artifacts:** Match recordings (`.mp4`, `.mkv`, `.mov`, `.avi`, `.webm`, `.m4v`, `.ts`), plain-text timestamp notes, and local SQLite session history stored in `%LOCALAPPDATA%\VideoCutter\history.db`.

## Capabilities and Constraints

- **Target runtime (current v1.0):** Windows 64-bit local desktop application built with Python 3.11+, PySide6, FFmpeg/FFprobe, and `yt-dlp`, packaged via PyInstaller + Inno Setup (`.exe` installer and portable folder). Note: `## Platform` uses `web` because this schema reserves `ios`/`android`/`adaptive` for mobile OS targets; all product work must respect Windows desktop ergonomics and PySide6 capabilities.
- **No mandatory accounts or cloud:** Core v1.0 workflow is single-user, offline-capable for local files, and stores preferences and history strictly on disk (`settings.json` and `history.db`).
- **Multilingual UI:** Live language switching across Spanish (default), English, and Italian, with strict key parity enforced by automated tests (`src/videocutter/i18n/locales/{es,en,it}.json`).
- **Single-screen, player-free v1.0 scope:** Frame-accurate FFmpeg cutting without embedding a heavy video player; live text-to-table validation and elapsed-time progress feedback with clean cancellation.
- **Post-v1.0 open directions (not yet committed to a specific release):**
  - Authenticated/private video platforms (Google Drive, Veo, Dropbox, Hudl via browser cookies or OAuth).
  - Potential multiplatform expansion (macOS or web).
  - Optional quick frame preview, hardware encoding acceleration (NVENC/QuickSync/AMF), `yt-dlp` self-updater, analysis tag presets, and chapter markers.

## Brand Commitments

- **Product name:** VideoCutter.
- **Existing emblem asset:** Custom geometric **Cinta en V** monogram combining a 60° perforated cinema film-strip arm and a sheared cutting blade (`assets/brand/videocutter-symbol.svg`, `src/videocutter/ui/icons.py`, and `packaging/videocutter.ico`).
- **Voice:** Direct, practical, sports-analysis terminology (e.g., *Momentos a cortar*, *cortes*, *análisis de partidos*) in natural Rioplatense/neutral Spanish, English, and Italian.

## Evidence on Hand

- Working desktop codebase under `src/videocutter/` (domain, application, infrastructure, i18n, UI) and packaging scripts under `packaging/`.
- Automated test suite (`tests/unit/` and `tests/integration/`) covering timestamp parsing, validation, history storage, job runner, FFmpeg processing, i18n parity, and headless Qt UI smoke tests.
- Product scope and roadmap documented in `README.md` and `ROADMAP.md`.
- **Absences (do not fabricate):** No customer testimonials, club logos, usage metrics, pricing tiers, or published marketing case studies exist in the repository.

## Product Principles

1. **Speed from notes to clips:** Every interaction should shorten the path from a coach's timestamp list to ready-to-play tactical video without timeline overhead.
2. **Validate before processing:** Catch formatting mistakes, inverted ranges, missing local files, and duration overflows clearly upfront so long FFmpeg jobs never fail silently midway.
3. **Calm, zero-friction clarity for non-technical users:** Keep the entire match-cutting workflow visible on one well-proportioned screen with plain, action-oriented labels in the user's language.
4. **Respect local ownership and long sessions:** Keep files, history, and processing local with zero bloat, low visual fatigue across daytime and evening review environments, and clear progress/elapsed-time feedback.
5. **Preserve core simplicity as capabilities grow:** Future additions (private platform logins, multiplatform support, presets) must never compromise the instant offline single-screen workflow.

## Accessibility & Inclusion

- **Visual comfort:** Support comfortable viewing across both bright daytime and dim evening match-review rooms (eye-friendly light and dark modes with clear contrast and readable tabular timestamps).
- **Internationalization:** Maintain complete, natural UI copy and validation messages across Spanish, English, and Italian.
