(function () {
  "use strict";

  const INITIAL_NAME = "调色修改意见";
  const INITIAL_MARKDOWN = [
    "## 画面整体反馈",
    "",
    "肤色稍微偏青，建议在 **Node 3** 中微调 `Offset` 并保留高光层次，阴影部分压稳一点。",
    "",
    "> 目标参考：保持日落时的暖色调氛围，但不要让窗外天空过曝。",
    "",
    "### 待办清单",
    "",
    "- [x] 检查主镜头白平衡与色卡匹配",
    "- [ ] 降低窗外高光 `Gain` 约 0.08",
    "- [ ] 对人物面部追踪做柔和 *Power Window* 提亮",
    "",
    "| 节点 | 调整项 | 目标值 |",
    "| --- | --- | --- |",
    "| Node 2 | Contrast | `1.12` |",
    "| Node 3 | Pivot | `0.435` |",
    "| Node 4 | Saturation | `54` |",
    "",
    "```python",
    "# 示例备注代码片段",
    "gain = 0.08",
    'print(f"Adjust gain: -{gain}")',
    "```",
  ].join("\n");

  const root = document.getElementById("editorRoot");
  root.innerHTML = `
    <main class="editor-viewport" id="editorViewport">
      <article class="document-container">
        <section class="markdown-host" aria-label="Markdown Notes 编辑区">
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
  const editorHost = $("editorHost");
  const sourceEditor = $("sourceEditor");
  const notesNameInput = $("notesNameInput");
  const sourceModeBtn = $("sourceModeBtn");
  const sourceModeLabel = $("sourceModeLabel");
  const toastEl = $("toast");

  let toastTimer = null;
  let sourceMode = false;

  const editor = new window.MilkdownEditor({ parent: editorHost, initialDoc: INITIAL_MARKDOWN });

  const focusEditor = () => (sourceMode ? sourceEditor.focus() : editor.focus());
  const currentMarkdown = () => (sourceMode ? sourceEditor.value : editor.getMarkdown());
  const syncTitle = () => {
    document.title = (notesNameInput.value.trim() || "Untitled") + " - Marker Notes Editor";
  };

  function showToast(msg) {
    toastEl.textContent = msg;
    toastEl.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => {
      toastEl.hidden = true;
    }, 1500);
  }

  function toggleSourceMode() {
    sourceMode = !sourceMode;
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
    focusEditor();
  }

  editorViewport.addEventListener("mousedown", (e) => {
    if (
      e.target === editorViewport ||
      e.target.classList.contains("document-container") ||
      e.target.classList.contains("markdown-host")
    ) {
      e.preventDefault();
      focusEditor();
    }
  });

  notesNameInput.addEventListener("input", syncTitle);
  notesNameInput.addEventListener("keydown", (e) => {
    if (!e.isComposing && (e.key === "Enter" || e.key === "ArrowDown")) {
      e.preventDefault();
      focusEditor();
    }
  });

  sourceModeBtn.addEventListener("click", toggleSourceMode);
  $("copyMarkdownBtn").addEventListener("click", () => {
    navigator.clipboard
      .writeText(currentMarkdown())
      .then(() => showToast("已复制 Markdown"))
      .catch(() => showToast("复制失败"));
  });

  document.addEventListener("keydown", (e) => {
    if ((e.ctrlKey || e.metaKey) && !e.shiftKey && e.key === "/") {
      e.preventDefault();
      toggleSourceMode();
    }
  });

  notesNameInput.value = INITIAL_NAME;
  syncTitle();
})();
