(function () {
  "use strict";

  const root = document.getElementById("editorRoot");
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
  const editorViewport = $("editorViewport");
  const emptyHintEl = $("emptyHint");
  const markdownHost = $("markdownHost");
  const editorHost = $("editorHost");
  const sourceEditor = $("sourceEditor");
  const notesNameInput = $("notesNameInput");
  const sourceModeBtn = $("sourceModeBtn");
  const sourceModeLabel = $("sourceModeLabel");
  const copyMarkdownBtn = $("copyMarkdownBtn");
  const toastEl = $("toast");

  let toastTimer = null;
  let sourceMode = false;
  let readonly = false;
  let emptyState = false;
  let suppressChange = false;
  let ready = false;
  const changeListeners = [];
  const readyListeners = [];

  const isLocked = () => readonly || emptyState;

  const emitChange = (markdownOverride) => {
    if (suppressChange || isLocked()) return;
    const payload = {
      name: notesNameInput.value,
      markdown: typeof markdownOverride === "string" ? markdownOverride : currentMarkdown(),
    };
    changeListeners.forEach((fn) => fn(payload));
  };

  const editor = new window.MilkdownEditor({
    parent: editorHost,
    initialDoc: "",
    onChange: (md) => {
      if (!sourceMode) emitChange(md);
    },
    onReady: () => {
      ready = true;
      readyListeners.forEach((fn) => fn());
    },
  });

  const focusEditor = () => {
    if (isLocked()) return;
    if (sourceMode) {
      sourceEditor.focus();
    } else {
      editor.focus();
    }
  };
  const currentMarkdown = () => (sourceMode ? sourceEditor.value : editor.getMarkdown());
  const syncTitle = () => {
    document.title = (notesNameInput.value.trim() || "Untitled") + " - Marker Notes Editor";
  };

  function syncInteractive() {
    const locked = isLocked();
    editor.setReadonly(locked);
    sourceEditor.readOnly = locked;
    notesNameInput.readOnly = locked;
    editorViewport.classList.toggle("is-readonly", locked);
    notesNameInput.classList.toggle("is-readonly", locked);
    sourceModeBtn.disabled = emptyState;
    copyMarkdownBtn.disabled = emptyState;
    notesNameInput.placeholder = emptyState ? "" : "Untitled";
  }

  function showToast(msg, durationMs) {
    const ms = typeof durationMs === "number" && durationMs > 0 ? durationMs : 1500;
    toastEl.textContent = msg;
    toastEl.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => {
      toastEl.hidden = true;
    }, ms);
  }

  function applySourceMode(next) {
    suppressChange = true;
    try {
      sourceMode = !!next;
      if (sourceMode) {
        sourceEditor.value = editor.getMarkdown();
      } else if (sourceEditor.value !== editor.getMarkdown()) {
        editor.setMarkdown(sourceEditor.value);
      }
      editorHost.hidden = sourceMode;
      sourceEditor.hidden = !sourceMode;
      sourceModeBtn.classList.toggle("active", sourceMode);
      sourceModeBtn.setAttribute("aria-pressed", String(sourceMode));
      sourceModeLabel.textContent = sourceMode ? "实时预览" : "源码模式";
    } finally {
      suppressChange = false;
    }
  }

  function toggleSourceMode() {
    if (emptyState) return;
    applySourceMode(!sourceMode);
    focusEditor();
  }

  function setReadonly(value) {
    readonly = !!value;
    syncInteractive();
  }

  function setNote(payload) {
    const data = payload || {};
    const name = typeof data.name === "string" ? data.name : "";
    const markdown = typeof data.markdown === "string" ? data.markdown : "";
    suppressChange = true;
    try {
      emptyState = false;
      emptyHintEl.hidden = true;
      emptyHintEl.textContent = "";
      markdownHost.hidden = false;
      notesNameInput.value = name;
      syncTitle();
      sourceEditor.value = markdown;
      editor.setMarkdown(markdown);
    } finally {
      suppressChange = false;
    }
    syncInteractive();
  }

  function clearNote(hint) {
    suppressChange = true;
    try {
      emptyState = true;
      if (sourceMode) applySourceMode(false);
      notesNameInput.value = "";
      syncTitle();
      sourceEditor.value = "";
      editor.setMarkdown("");
      const text = typeof hint === "string" ? hint.trim() : "";
      if (text) {
        emptyHintEl.textContent = text;
        emptyHintEl.hidden = false;
        markdownHost.hidden = true;
      } else {
        emptyHintEl.textContent = "";
        emptyHintEl.hidden = true;
        markdownHost.hidden = false;
      }
    } finally {
      suppressChange = false;
    }
    syncInteractive();
  }

  editorViewport.addEventListener("mousedown", (e) => {
    if (isLocked()) return;
    if (
      e.target === editorViewport ||
      e.target.classList.contains("document-container") ||
      e.target.classList.contains("markdown-host")
    ) {
      e.preventDefault();
      focusEditor();
    }
  });

  notesNameInput.addEventListener("input", () => {
    syncTitle();
    emitChange();
  });
  notesNameInput.addEventListener("keydown", (e) => {
    if (!e.isComposing && (e.key === "Enter" || e.key === "ArrowDown")) {
      e.preventDefault();
      focusEditor();
    }
  });

  sourceEditor.addEventListener("input", () => {
    if (sourceMode) emitChange(sourceEditor.value);
  });

  sourceModeBtn.addEventListener("click", toggleSourceMode);
  copyMarkdownBtn.addEventListener("click", () => {
    if (emptyState) return;
    navigator.clipboard
      .writeText(currentMarkdown())
      .then(() => showToast("已复制 Markdown"))
      .catch(() => showToast("复制失败"));
  });

  document.addEventListener("keydown", (e) => {
    if ((e.ctrlKey || e.metaKey) && !e.shiftKey && e.key === "/") {
      if (emptyState) return;
      e.preventDefault();
      toggleSourceMode();
    }
  });

  notesNameInput.value = "";
  syncTitle();
  syncInteractive();

  window.editorAPI = {
    setNote,
    clearNote,
    getNote: () => ({ name: notesNameInput.value, markdown: currentMarkdown() }),
    setReadonly,
    showToast,
    onChange: (fn) => {
      if (typeof fn === "function") changeListeners.push(fn);
    },
    onReady: (fn) => {
      if (typeof fn !== "function") return;
      if (ready) {
        queueMicrotask(fn);
      } else {
        readyListeners.push(fn);
      }
    },
  };
})();
