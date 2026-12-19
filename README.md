# MarkerNotesEditor

Standalone frameless, always-on-top Notion-light desktop UI for editing a marker note, built with PyQt6 + Qt WebEngine + Milkdown (Crepe) (100% offline).

## Run

```powershell
pip install -r requirements.txt
python main.py
```

Rebuild the Milkdown Crepe offline bundle (only needed after editing `ui/src/milkdown-editor.js`):

```powershell
npm --prefix ui run build
```

## Features

- **Frameless Always-on-Top Window**: 8-direction native edge/corner resize, top drag strip, and internal Copy / Minimize / Close buttons.
- **Milkdown Crepe WYSIWYG Editor**: Typora-style live Markdown editing (headings, quotes, task checkboxes, GFM tables, editable code blocks, `/` slash menu, floating selection toolbar) with a seamless `Ctrl+/` raw Markdown Source Mode toggle.
- **Notes Name**: plain-text single-line title input in the bottom bar (no Markdown rendering).
