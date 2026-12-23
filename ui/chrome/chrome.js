(function () {
  "use strict";

  const EDGES = ["n", "s", "w", "e", "nw", "ne", "sw", "se"];

  const root = document.getElementById("chromeRoot");
  root.innerHTML = `
    <header class="window-bar">
      <div class="window-drag-area" id="windowDragArea"></div>
      <div class="window-controls">
        <button type="button" class="win-btn" id="minimizeWindowBtn" title="最小化" aria-label="最小化">
          <svg width="12" height="12" viewBox="0 0 12 12" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round"><path d="M2 6h8" /></svg>
        </button>
        <button type="button" class="win-btn win-btn-close" id="closeWindowBtn" title="关闭" aria-label="关闭">
          <svg width="12" height="12" viewBox="0 0 12 12" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round"><path d="M2.5 2.5l7 7M9.5 2.5l-7 7" /></svg>
        </button>
      </div>
    </header>
    ${EDGES.map((edge) => `<div class="win-resize win-resize-${edge}" data-resize="${edge}"></div>`).join("")}
  `;

  const bridge = window.appBridge;

  document.getElementById("minimizeWindowBtn").addEventListener("click", () => bridge.minimizeWindow());
  document.getElementById("closeWindowBtn").addEventListener("click", () => bridge.closeWindow());
  document.getElementById("windowDragArea").addEventListener("mousedown", (e) => {
    if (e.button === 0) bridge.startDrag();
  });

  root.querySelectorAll(".win-resize").forEach((handle) => {
    handle.addEventListener("mousedown", (e) => {
      if (e.button !== 0 || document.body.classList.contains("ui-minimal")) return;
      e.preventDefault();
      e.stopPropagation();
      bridge.startResize(handle.dataset.resize);
    });
  });
})();
