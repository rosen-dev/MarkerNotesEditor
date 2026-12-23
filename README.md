# MarkerNotesEditor

Standalone frameless, always-on-top desktop editor for DaVinci Resolve Timeline Marker notes, built with PyQt6 + Qt WebEngine + Milkdown (Crepe) (100% offline).

## Prerequisites

In DaVinci Resolve, enable **Preferences → System → General → External scripting using → Local**.

## Run

```powershell
pip install -r requirements.txt
python main.py
```

Rebuild the Milkdown Crepe offline bundle (only needed after editing `ui/editor/src/*.js` or `ui/editor/package.json`):

```powershell
npm --prefix ui/editor run build
```

## Architecture

- **Entry Point**:
  - `main.py`: application entry point assembling `MarkerNotesWindow`, `SystemTrayController`, and `MarkerNotesController`.
- **UI Layer (`ui/`, pure UI with zero business logic)**:
  - **Desktop Window Shell (`ui/shell/`)**:
    - `ui/shell/window.py`: frameless always-on-top PyQt6 WebEngine window, auto show/hide without stealing focus, and public UI API.
    - `ui/shell/window_chrome.py`: translucent fade-out chrome mask and post-fade click-through hit-test region.
    - `ui/shell/window_bridge.py`: `QWebChannel` bridge and Win32 `MouseActivateFilter`.
    - `ui/shell/window_geometry.py`: `QSettings` window position/size persistence with multi-monitor bounds check.
    - `ui/shell/tray.py`: system tray icon, show/hide toggle, and safe quit trigger.
    - `ui/shell/app_icon.py`: runtime application icon rendering.
  - **Web View Modules (`ui/`)**:
    - `ui/index.html`: assembly entry mounting `#chromeRoot`, `#draftBannerRoot`, `#editorRoot`, `#overlayRoot`.
    - `ui/shared/`: `#8c8c8c` theme tokens (`base.css`), Qt bridge facade (`bridge.js`), and module wiring (`app.js`).
    - `ui/chrome/`: frameless top drag bar, minimize/close buttons, and 8-direction resize handles (`standalone.html` for isolated testing).
    - `ui/editor/`: Milkdown Crepe WYSIWYG editor, block drag-and-drop, Source Mode (`Ctrl+/`), Copy Markdown button, Notes Name input, and toast (`standalone.html` for isolated testing).
    - `ui/overlay/`: saving lock overlay with `inert`/keyboard lock and focus/caret restoration (`standalone.html` for isolated testing).
    - `ui/draft-banner/`: two-step unsaved draft recovery banner (`standalone.html` for isolated testing).
- **DaVinci Resolve Backend (`backend/`)**:
  - `resolve_guard.py`: Win32 window state guard preventing calls during Resolve startup or Project Manager screen.
  - `resolve_rpc.py`, `rpc_transport.py`, `subprocess_client.py`: isolated headless subprocess with hard timeouts and UTF-8/ASCII JSON protocol.
  - `resolve_session.py`, `resolve_client.py`, `resolve_loader.py`: Timeline Marker polling, cross-timeline playhead locate, safe update with rollback and read-after-write verification.
  - `timecode.py`: SMPTE Drop-Frame / Non-Drop-Frame timecode conversion.
  - `draft_store.py` & `draft_recovery.py`: atomic local persistence and two-step recovery flow for the single pending unsaved draft.
  - `worker.py` & `controller.py`: background worker thread and state-machine controller (adaptive 80ms/500ms polling, 1s debounce & blur/close autosave, auto show/hide).
