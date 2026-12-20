# MarkerNotesEditor

Standalone frameless, always-on-top Notion-light desktop UI for editing a marker note, built with PyQt6 + Qt WebEngine + Milkdown (Crepe) (100% offline).

## Run

```powershell
pip install -r requirements.txt
python main.py
```

Rebuild the Milkdown Crepe offline bundle (only needed after editing `ui/editor/src/*.js`):

```powershell
npm --prefix ui/editor run build
```

## UI Layout

- `ui/index.html`: assembly entry, empty containers (`#chromeRoot`, `#editorRoot`, `#overlayRoot`) plus script/style references.
- `ui/shared/`: design tokens (`base.css`) and Qt bridge facade (`bridge.js`, `window.appBridge`).
- `ui/chrome/`: window shell only (drag strip, minimize, close, 8 resize handles). `standalone.html` for isolated testing.
- `ui/editor/`: everything about the note (Milkdown editor, block drag, source mode, Notes Name, copy button, toast, build config). `standalone.html` for isolated testing.
- `ui/overlay/`: editor-scoped saving/locking overlay (`window.editorOverlay`: top Notion-style banner + subtle veil + `inert`/keyboard lock). `standalone.html` for isolated testing.

## Features

- **Frameless Always-on-Top Window**: 8-direction native edge/corner resize, top drag strip, and internal Copy / Minimize / Close buttons.
- **Milkdown Crepe WYSIWYG Editor**: Typora-style live Markdown editing (headings, quotes, task checkboxes, GFM tables, editable code blocks, `/` slash menu, floating selection toolbar) with a seamless `Ctrl+/` raw Markdown Source Mode toggle.
- **Notes Name**: plain-text single-line title input in the bottom bar (no Markdown rendering).
