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

  const $ = (id) => document.getElementById(id);
  const editorViewport = $("editorViewport");
  const editorHost = $("editorHost");
  const sourceEditor = $("sourceEditor");
  const notesNameInput = $("notesNameInput");
  const sourceModeBtn = $("sourceModeBtn");
  const sourceModeLabel = $("sourceModeLabel");
  const toastEl = $("toast");

  let appBridge = null;
  let toastTimer = null;
  let sourceMode = false;

  const editor = new window.MilkdownEditor({ parent: editorHost, initialDoc: INITIAL_MARKDOWN });

  const focusEditor = () => (sourceMode ? sourceEditor.focus() : editor.focus());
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
    const md = sourceMode ? sourceEditor.value : editor.getMarkdown();
    if (appBridge?.copyText) appBridge.copyText(md, () => showToast("已复制 Markdown"));
    else navigator.clipboard?.writeText(md).then(() => showToast("已复制 Markdown")).catch(() => {});
  });
  $("minimizeWindowBtn").addEventListener("click", () => appBridge?.minimizeWindow?.());
  $("closeWindowBtn").addEventListener("click", () => (appBridge?.closeWindow ? appBridge.closeWindow() : window.close()));
  $("windowDragArea").addEventListener("mousedown", (e) => {
    if (e.button === 0) appBridge?.startDrag?.();
  });

  document.querySelectorAll(".win-resize").forEach((handle) => {
    handle.addEventListener("mousedown", (e) => {
      if (e.button !== 0) return;
      e.preventDefault();
      e.stopPropagation();
      appBridge?.startResize?.(handle.dataset.resize || "");
    });
  });

  document.addEventListener("keydown", (e) => {
    if ((e.ctrlKey || e.metaKey) && !e.shiftKey && e.key === "/") {
      e.preventDefault();
      toggleSourceMode();
    }
  });

  if (/QtWebEngine/i.test(navigator.userAgent)) {
    const script = document.createElement("script");
    script.src = "qrc:///qtwebchannel/qwebchannel.js";
    script.onload = () => {
      if (typeof QWebChannel === "undefined" || !window.qt?.webChannelTransport) return;
      new QWebChannel(qt.webChannelTransport, (channel) => {
        appBridge = channel.objects.appBridge;
      });
    };
    document.head.appendChild(script);
  }

  notesNameInput.value = INITIAL_NAME;
  syncTitle();
})();
