(function () {
  "use strict";

  const DEFAULT_TEXT = "正在保存 Marker Notes，请勿操作";
  const root = document.getElementById("overlayRoot");
  if (!root) return;

  const editorRoot = document.getElementById("editorRoot");
  const draftBannerRoot = document.getElementById("draftBannerRoot");
  const chromeRoot = document.getElementById("chromeRoot");
  const lockTargets = [editorRoot, draftBannerRoot].filter(Boolean);

  root.innerHTML = `
    <div class="editor-overlay" id="editorOverlay" role="status" aria-live="polite" aria-busy="true" hidden>
      <div class="overlay-banner">
        <span class="overlay-spinner" aria-hidden="true"></span>
        <span class="overlay-text" id="overlayText"></span>
        <span class="overlay-progress" aria-hidden="true"></span>
      </div>
    </div>
  `;

  const overlayEl = document.getElementById("editorOverlay");
  const textEl = document.getElementById("overlayText");
  let visible = false;
  let prevFocus = null;
  let prevSelection = null;
  let prevRange = null;

  const canRestoreFocus = (el) => {
    if (!el || !el.isConnected || !document.hasFocus()) return false;
    if (el.disabled || el.readOnly) return false;
    if (el.getAttribute("contenteditable") === "false") return false;
    if (el.closest("[hidden]") || el.closest("[inert]")) return false;
    return true;
  };

  const stopIfLocked = (e) => {
    if (!visible) return;
    if (chromeRoot && chromeRoot.contains(e.target) && !e.ctrlKey && !e.metaKey && !e.altKey) return;
    e.preventDefault();
    e.stopImmediatePropagation();
  };

  window.addEventListener("keydown", stopIfLocked, true);
  window.addEventListener("keyup", stopIfLocked, true);
  window.addEventListener("keypress", stopIfLocked, true);

  ["mousedown", "mouseup", "click", "dblclick", "contextmenu", "wheel", "dragstart", "drop"].forEach((type) => {
    overlayEl.addEventListener(type, (e) => {
      e.preventDefault();
      e.stopPropagation();
    });
  });

  function show(text) {
    textEl.textContent = typeof text === "string" && text.trim() ? text : DEFAULT_TEXT;
    if (!visible) {
      const active = document.activeElement;
      if (active && lockTargets.some((el) => el.contains(active))) {
        prevFocus = active;
        if (typeof active.selectionStart === "number" && typeof active.selectionEnd === "number") {
          prevSelection = {
            start: active.selectionStart,
            end: active.selectionEnd,
            direction: active.selectionDirection || "none",
          };
          prevRange = null;
        } else {
          prevSelection = null;
          const domSel = window.getSelection();
          if (domSel && domSel.rangeCount > 0) {
            const range = domSel.getRangeAt(0);
            prevRange = active.contains(range.startContainer) && active.contains(range.endContainer)
              ? range.cloneRange()
              : null;
          } else {
            prevRange = null;
          }
        }
      } else {
        prevFocus = null;
        prevSelection = null;
        prevRange = null;
      }
    }
    visible = true;
    overlayEl.hidden = false;
    lockTargets.forEach((el) => {
      if (el.contains(document.activeElement) && typeof document.activeElement.blur === "function") {
        document.activeElement.blur();
      }
      el.inert = true;
    });
  }

  function hide() {
    const target = prevFocus;
    const sel = prevSelection;
    const range = prevRange;
    prevFocus = null;
    prevSelection = null;
    prevRange = null;
    visible = false;
    overlayEl.hidden = true;
    lockTargets.forEach((el) => {
      el.inert = false;
    });
    if (canRestoreFocus(target)) {
      target.focus({ preventScroll: true });
      if (sel && typeof target.setSelectionRange === "function") {
        try {
          target.setSelectionRange(sel.start, sel.end, sel.direction);
        } catch {
        }
      } else if (
        range &&
        range.startContainer.isConnected &&
        range.endContainer.isConnected &&
        target.contains(range.startContainer) &&
        target.contains(range.endContainer)
      ) {
        const domSel = window.getSelection();
        if (domSel) {
          domSel.removeAllRanges();
          domSel.addRange(range);
        }
      }
    }
  }

  window.editorOverlay = {
    show,
    hide,
    isVisible: () => visible,
  };
})();
