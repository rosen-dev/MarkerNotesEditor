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
    visible = false;
    overlayEl.hidden = true;
    lockTargets.forEach((el) => {
      el.inert = false;
    });
  }

  window.editorOverlay = {
    show,
    hide,
    isVisible: () => visible,
  };
})();
