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
  let lastReportedHeight = -1;
  let heightRaf = 0;
  let lastViewportWidth = 0;
  let pmObserver = null;
  let slashOpenOnKeydown = false;
  let domComposing = false;
  let lastReportedComposing = false;
  let compositionSettleTimer = 0;
  let blurResetTimer = 0;
  const changeListeners = [];
  const compositionListeners = [];
  const readyListeners = [];
  const heightListeners = [];
  const exitListeners = [];

  const isLocked = () => readonly || emptyState;
  const isComposing = () => domComposing || (!sourceMode && editor.isComposing());
  const currentMarkdown = () => (sourceMode ? sourceEditor.value : editor.getMarkdown());

  function clearCompositionTimers() {
    if (compositionSettleTimer) {
      clearTimeout(compositionSettleTimer);
      compositionSettleTimer = 0;
    }
    if (blurResetTimer) {
      clearTimeout(blurResetTimer);
      blurResetTimer = 0;
    }
  }

  function emitComposition(next) {
    const value = Boolean(next);
    if (value === lastReportedComposing) return;
    lastReportedComposing = value;
    compositionListeners.forEach((fn) => fn(value));
  }

  function resetCompositionState() {
    clearCompositionTimers();
    domComposing = false;
    emitComposition(false);
  }

  function finishComposition(force) {
    clearCompositionTimers();
    if (!force && !sourceMode && editor.isComposing()) {
      compositionSettleTimer = setTimeout(() => finishComposition(false), 20);
      return;
    }
    if (!domComposing && !lastReportedComposing) return;
    domComposing = false;
    view.syncTitle();
    scheduleContentHeight();
    emitComposition(false);
    emitChange();
  }

  function measureContentHeight() {
    const vpStyle = getComputedStyle(editorViewport);
    const vpBorders =
      (parseFloat(vpStyle.borderTopWidth) || 0) +
      (parseFloat(vpStyle.borderBottomWidth) || 0);
    if (emptyState) {
      return Math.ceil(vpBorders);
    }
    const docContainer = editorViewport.firstElementChild;
    const docStyle = docContainer ? getComputedStyle(docContainer) : null;
    const docPad = docStyle
      ? (parseFloat(docStyle.paddingTop) || 0) + (parseFloat(docStyle.paddingBottom) || 0)
      : 0;
    let innerHeight = 0;
    if (sourceMode) {
      const prevScroll = sourceEditor.scrollTop;
      sourceEditor.style.flex = "0 0 auto";
      sourceEditor.style.height = "0px";
      innerHeight = sourceEditor.scrollHeight;
      sourceEditor.style.flex = "";
      sourceEditor.style.height = "";
      sourceEditor.scrollTop = prevScroll;
    } else {
      const pm = editorHost.querySelector(".ProseMirror");
      if (pm) {
        innerHeight = pm.getBoundingClientRect().height;
      }
    }
    return Math.ceil(vpBorders + docPad + innerHeight + 0.5);
  }

  function emitContentHeight(force) {
    const h = measureContentHeight();
    if (!force && h === lastReportedHeight) return;
    lastReportedHeight = h;
    heightListeners.forEach((fn) => fn(h));
  }

  function scheduleContentHeight() {
    if (heightRaf) return;
    if (document.hidden) {
      emitContentHeight(false);
      return;
    }
    heightRaf = requestAnimationFrame(() => {
      heightRaf = 0;
      emitContentHeight(false);
    });
  }

  function observeProseMirror() {
    if (typeof ResizeObserver === "undefined" || pmObserver) return;
    const pm = editorHost.querySelector(".ProseMirror");
    if (!pm) return;
    pmObserver = new ResizeObserver(() => {
      if (!sourceMode && !emptyState) scheduleContentHeight();
    });
    pmObserver.observe(pm);
  }

  const emitChange = (markdownOverride) => {
    if (suppressChange || isLocked() || isComposing()) return;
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
      if (!sourceMode) {
        emitChange(md);
        scheduleContentHeight();
      }
    },
    onReady: () => {
      ready = true;
      observeProseMirror();
      emitContentHeight(true);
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

  const focusEditorEnd = () => {
    if (isLocked()) return;
    if (sourceMode) {
      sourceEditor.focus();
      const end = sourceEditor.value.length;
      sourceEditor.setSelectionRange(end, end);
      sourceEditor.scrollTop = sourceEditor.scrollHeight;
    } else {
      editor.focusEnd();
    }
  };

  function syncInteractive() {
    const locked = isLocked();
    editor.setReadonly(locked);
    view.setInteractiveUI(locked, emptyState);
  }

  function applySourceMode(next) {
    resetCompositionState();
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
    emitContentHeight(false);
    scheduleContentHeight();
  }

  function toggleSourceMode() {
    if (emptyState) return;
    applySourceMode(!sourceMode);
    focusEditor();
  }

  function setReadonly(value) {
    readonly = !!value;
    if (isLocked()) resetCompositionState();
    syncInteractive();
  }

  function resetScroll() {
    editorViewport.scrollTop = 0;
    sourceEditor.scrollTop = 0;
  }

  function setNote(payload) {
    resetCompositionState();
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
    observeProseMirror();
    emitContentHeight(false);
    scheduleContentHeight();
  }

  function clearNote(hint) {
    resetCompositionState();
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
    emitContentHeight(false);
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

  root.addEventListener(
    "compositionstart",
    () => {
      if (isLocked()) return;
      clearCompositionTimers();
      domComposing = true;
      emitComposition(true);
    },
    true
  );

  root.addEventListener(
    "compositionend",
    () => {
      if (!domComposing) return;
      clearCompositionTimers();
      compositionSettleTimer = setTimeout(() => finishComposition(false), 30);
    },
    true
  );

  window.addEventListener("blur", () => {
    if (compositionSettleTimer) {
      finishComposition(true);
    } else if (domComposing) {
      clearCompositionTimers();
      blurResetTimer = setTimeout(() => finishComposition(true), 50);
    }
  });

  notesNameInput.addEventListener("input", (e) => {
    view.syncTitle();
    if (e.isComposing || (domComposing && !compositionSettleTimer)) return;
    if (!e.isComposing && domComposing) {
      clearCompositionTimers();
      domComposing = false;
      emitComposition(false);
    }
    emitChange();
  });
  notesNameInput.addEventListener("keydown", (e) => {
    if (!e.isComposing && e.keyCode !== 229 && (e.key === "Enter" || e.key === "ArrowDown")) {
      e.preventDefault();
      focusEditor();
    }
  });

  sourceEditor.addEventListener("input", (e) => {
    if (!sourceMode) return;
    scheduleContentHeight();
    if (e.isComposing || (domComposing && !compositionSettleTimer)) return;
    if (!e.isComposing && domComposing) {
      clearCompositionTimers();
      domComposing = false;
      emitComposition(false);
    }
    emitChange(sourceEditor.value);
  });

  if (typeof ResizeObserver !== "undefined") {
    new ResizeObserver(() => {
      const w = Math.round(editorViewport.clientWidth);
      if (w !== lastViewportWidth) {
        lastViewportWidth = w;
        if (sourceMode && !emptyState) scheduleContentHeight();
      }
    }).observe(editorViewport);
  }

  sourceModeBtn.addEventListener("click", toggleSourceMode);
  copyMarkdownBtn.addEventListener("click", () => {
    if (emptyState) return;
    navigator.clipboard
      .writeText(currentMarkdown())
      .then(() => view.showToast("已复制 Markdown"))
      .catch(() => view.showToast("复制失败"));
  });

  window.addEventListener(
    "keydown",
    (e) => {
      if (e.key === "Escape") {
        slashOpenOnKeydown = Boolean(document.querySelector('.milkdown-slash-menu[data-show="true"]'));
      }
    },
    true
  );

  document.addEventListener("keydown", (e) => {
    if ((e.ctrlKey || e.metaKey) && !e.shiftKey && e.key === "/") {
      if (emptyState) return;
      e.preventDefault();
      toggleSourceMode();
      return;
    }
    if (
      e.key === "Escape" &&
      !e.isComposing &&
      e.keyCode !== 229 &&
      !e.ctrlKey &&
      !e.metaKey &&
      !e.altKey &&
      !e.shiftKey
    ) {
      const wasSlashOpen = slashOpenOnKeydown;
      slashOpenOnKeydown = false;
      if (wasSlashOpen || isLocked()) return;
      const inProseMirror = Boolean(
        !sourceMode && e.target && typeof e.target.closest === "function" && e.target.closest(".ProseMirror")
      );
      if (e.defaultPrevented && !inProseMirror) return;
      e.preventDefault();
      if (compositionSettleTimer) {
        finishComposition(true);
      }
      exitListeners.forEach((fn) => fn());
    }
  });

  notesNameInput.value = "";
  view.syncTitle();
  syncInteractive();

  window.editorAPI = {
    setNote,
    clearNote,
    getNote: () => ({ name: notesNameInput.value, markdown: currentMarkdown() }),
    isComposing,
    getContentHeight: measureContentHeight,
    focusEnd: focusEditorEnd,
    setReadonly,
    showToast: view.showToast,
    onChange: (fn) => {
      if (typeof fn === "function") changeListeners.push(fn);
    },
    onCompositionChange: (fn) => {
      if (typeof fn === "function") compositionListeners.push(fn);
    },
    onExitRequested: (fn) => {
      if (typeof fn === "function") exitListeners.push(fn);
    },
    onContentHeightChange: (fn) => {
      if (typeof fn !== "function") return;
      heightListeners.push(fn);
      if (ready) {
        queueMicrotask(() => fn(measureContentHeight()));
      }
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
