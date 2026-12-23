(function () {
  "use strict";

  const root = document.getElementById("editorRoot");
  const view = window.mountEditorView(root);
  const { editorViewport, editorHost, sourceEditor, notesNameInput, sourceModeBtn, copyMarkdownBtn } = view.els;

  let sourceMode = false;
  let readonly = false;
  let emptyState = false;
  let suppressChange = false;
  let ready = false;
  const changeListeners = [];
  const readyListeners = [];

  const isLocked = () => readonly || emptyState;
  const currentMarkdown = () => (sourceMode ? sourceEditor.value : editor.getMarkdown());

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

  function syncInteractive() {
    const locked = isLocked();
    editor.setReadonly(locked);
    view.setInteractiveUI(locked, emptyState);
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
      view.setSourceModeUI(sourceMode);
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

  function resetScroll() {
    editorViewport.scrollTop = 0;
    sourceEditor.scrollTop = 0;
  }

  function setNote(payload) {
    const data = payload || {};
    const name = typeof data.name === "string" ? data.name : "";
    const markdown = typeof data.markdown === "string" ? data.markdown : "";
    suppressChange = true;
    try {
      emptyState = false;
      view.setEmptyHint("");
      notesNameInput.value = name;
      view.syncTitle();
      sourceEditor.value = markdown;
      editor.setMarkdown(markdown);
    } finally {
      suppressChange = false;
    }
    syncInteractive();
    resetScroll();
  }

  function clearNote(hint) {
    suppressChange = true;
    try {
      emptyState = true;
      if (sourceMode) applySourceMode(false);
      notesNameInput.value = "";
      view.syncTitle();
      sourceEditor.value = "";
      editor.setMarkdown("");
      view.setEmptyHint(hint);
    } finally {
      suppressChange = false;
    }
    syncInteractive();
    resetScroll();
  }

  editorViewport.addEventListener("mousedown", (e) => {
    if (isLocked()) return;
    if (
      e.target === editorViewport ||
      e.target === editorHost ||
      e.target.classList.contains("document-container") ||
      e.target.classList.contains("markdown-host") ||
      e.target.classList.contains("milkdown")
    ) {
      e.preventDefault();
      focusEditor();
    }
  });

  notesNameInput.addEventListener("input", () => {
    view.syncTitle();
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
      .then(() => view.showToast("已复制 Markdown"))
      .catch(() => view.showToast("复制失败"));
  });

  document.addEventListener("keydown", (e) => {
    if ((e.ctrlKey || e.metaKey) && !e.shiftKey && e.key === "/") {
      if (emptyState) return;
      e.preventDefault();
      toggleSourceMode();
    }
  });

  notesNameInput.value = "";
  view.syncTitle();
  syncInteractive();

  window.editorAPI = {
    setNote,
    clearNote,
    getNote: () => ({ name: notesNameInput.value, markdown: currentMarkdown() }),
    setReadonly,
    showToast: view.showToast,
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
