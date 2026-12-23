(function () {
  "use strict";

  function mountEditorView(root) {
    root.innerHTML = `
      <main class="editor-viewport" id="editorViewport">
        <article class="document-container">
          <div class="empty-hint" id="emptyHint" hidden></div>
          <section class="markdown-host" id="markdownHost" aria-label="Markdown Notes 编辑区">
            <div class="editor-host" id="editorHost"></div>
            <textarea id="sourceEditor" class="source-editor" spellcheck="false" aria-label="Markdown 源码编辑区" hidden></textarea>
          </section>
        </article>
      </main>
      <footer class="status-bar">
        <button type="button" class="status-btn" id="sourceModeBtn" aria-pressed="false" title="切换源码模式 / 实时预览 (Ctrl+/)">
          <span class="status-mode-icon">&lt;/&gt;</span>
          <span id="sourceModeLabel">源码模式</span>
        </button>
        <span class="bar-sep"></span>
        <button type="button" class="status-btn" id="copyMarkdownBtn" title="复制 Markdown 内容" aria-label="复制 Markdown 内容">
          <svg width="14" height="14" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
            <rect x="5.5" y="5.5" width="8" height="8" rx="1.5" />
            <path d="M10.5 5.5V4a1.5 1.5 0 0 0-1.5-1.5H4A1.5 1.5 0 0 0 2.5 4v5A1.5 1.5 0 0 0 4 10.5h1.5" />
          </svg>
          <span>复制markdown</span>
        </button>
        <input type="text" id="notesNameInput" class="notes-name-input" placeholder="Untitled" autocomplete="off" spellcheck="false" title="Notes Name（纯文本，不支持 Markdown）" aria-label="Notes Name（纯文本）" />
      </footer>
      <div class="toast" id="toast" role="status" aria-live="polite" hidden></div>
    `;

    const $ = (id) => document.getElementById(id);
    const els = {
      editorViewport: $("editorViewport"),
      emptyHintEl: $("emptyHint"),
      markdownHost: $("markdownHost"),
      editorHost: $("editorHost"),
      sourceEditor: $("sourceEditor"),
      notesNameInput: $("notesNameInput"),
      sourceModeBtn: $("sourceModeBtn"),
      sourceModeLabel: $("sourceModeLabel"),
      copyMarkdownBtn: $("copyMarkdownBtn"),
      toastEl: $("toast"),
    };

    let toastTimer = null;

    function syncTitle() {
      document.title = (els.notesNameInput.value.trim() || "Untitled") + " - Marker Notes Editor";
    }

    function showToast(msg, durationMs) {
      const ms = typeof durationMs === "number" && durationMs > 0 ? durationMs : 1500;
      els.toastEl.textContent = msg;
      els.toastEl.hidden = false;
      clearTimeout(toastTimer);
      toastTimer = setTimeout(() => {
        els.toastEl.hidden = true;
      }, ms);
    }

    function setSourceModeUI(sourceMode) {
      els.editorHost.hidden = sourceMode;
      els.sourceEditor.hidden = !sourceMode;
      els.sourceModeBtn.classList.toggle("active", sourceMode);
      els.sourceModeBtn.setAttribute("aria-pressed", String(sourceMode));
      els.sourceModeLabel.textContent = sourceMode ? "实时预览" : "源码模式";
    }

    function setEmptyHint(text) {
      const cleaned = typeof text === "string" ? text.trim() : "";
      els.emptyHintEl.textContent = cleaned;
      els.emptyHintEl.hidden = !cleaned;
      els.markdownHost.hidden = Boolean(cleaned);
    }

    function setInteractiveUI(locked, emptyState) {
      els.sourceEditor.readOnly = locked;
      els.notesNameInput.readOnly = locked;
      els.editorViewport.classList.toggle("is-readonly", locked);
      els.notesNameInput.classList.toggle("is-readonly", locked);
      els.sourceModeBtn.disabled = emptyState;
      els.copyMarkdownBtn.disabled = emptyState;
      els.notesNameInput.placeholder = emptyState ? "" : "Untitled";
    }

    return { els, syncTitle, showToast, setSourceModeUI, setEmptyHint, setInteractiveUI };
  }

  window.mountEditorView = mountEditorView;
})();
