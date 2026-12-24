import "@milkdown/crepe/theme/frame.css";
import "@milkdown/crepe/theme/common/prosemirror.css";
import "@milkdown/crepe/theme/common/reset.css";
import "@milkdown/crepe/theme/common/cursor.css";
import "@milkdown/crepe/theme/common/list-item.css";
import "@milkdown/crepe/theme/common/placeholder.css";
import "@milkdown/crepe/theme/common/toolbar.css";
import "@milkdown/crepe/theme/common/code-mirror.css";
import "@milkdown/crepe/theme/common/table.css";
import "@milkdown/crepe/theme/common/block-edit.css";

import { CrepeBuilder } from "@milkdown/crepe/builder";
import { blockEdit } from "@milkdown/crepe/feature/block-edit";
import { codeMirror } from "@milkdown/crepe/feature/code-mirror";
import { listItem } from "@milkdown/crepe/feature/list-item";
import { placeholder } from "@milkdown/crepe/feature/placeholder";
import { table } from "@milkdown/crepe/feature/table";
import { toolbar } from "@milkdown/crepe/feature/toolbar";
import { editorViewCtx } from "@milkdown/kit/core";
import { listenerConfigCtx } from "@milkdown/kit/plugin/listener";
import { trailingConfig } from "@milkdown/kit/plugin/trailing";
import { gapCursor } from "@milkdown/kit/prose/gapcursor";
import { Selection } from "@milkdown/kit/prose/state";
import { $prose } from "@milkdown/kit/utils";
import { createBlockDragPlugin } from "./block-drag.js";

const nativeGapCursor = $prose(() => gapCursor());
const blockDragPlugin = $prose(() => createBlockDragPlugin());

class MilkdownEditor {
  constructor({ parent, initialDoc = "", onChange, onReady }) {
    this._doc = initialDoc;
    this._ready = false;
    this._readonly = false;
    this._suppressChange = false;
    this._onChange = onChange;
    this._onReady = onReady;

    this.crepe = new CrepeBuilder({
      root: parent,
      defaultValue: initialDoc,
      ariaLabel: "Markdown Notes 编辑区",
    })
      .addFeature(listItem)
      .addFeature(placeholder, { text: "输入备注，或输入 / 插入内容..." })
      .addFeature(toolbar, {
        buildToolbar: (builder) => {
          const fnGroup = builder.build().find((g) => g.key === "function");
          if (fnGroup) {
            fnGroup.items = fnGroup.items.filter((item) => item.key !== "link");
          }
        },
      })
      .addFeature(codeMirror, { languages: [], theme: [], copyText: "复制" })
      .addFeature(table, { selectCellOnClick: false })
      .addFeature(blockEdit, { handleInReadonly: false, blockHandle: { getOffset: () => 8 } });

    this.crepe.on((api) => {
      api.markdownUpdated((ctx, markdown, prevMarkdown, info) => {
        if (this._suppressChange || !this._ready || markdown === prevMarkdown) return;
        if (info && Array.isArray(info.origins) && info.origins.includes("external")) return;
        if (ctx.get(editorViewCtx).composing) return;
        this._doc = markdown;
        if (typeof this._onChange === "function") this._onChange(markdown);
      });
    });

    this.crepe.editor
      .config((ctx) => {
        ctx.set(listenerConfigCtx, { debounce: 0 });
        ctx.update(trailingConfig.key, (prev) => ({
          ...prev,
          shouldAppend: (lastNode) => {
            if (!lastNode) return false;
            if (["heading", "paragraph", "bullet_list", "ordered_list"].includes(lastNode.type.name)) {
              return false;
            }
            return true;
          },
        }));
      })
      .use(nativeGapCursor)
      .use(blockDragPlugin);
    this.crepe.create().then(() => {
      this._ready = true;
      if (this._doc !== initialDoc) {
        this.setMarkdown(this._doc);
      }
      if (this._readonly) {
        this.crepe.setReadonly(true);
      }
      if (typeof this._onReady === "function") this._onReady();
    });
  }

  getMarkdown() {
    return this._ready ? this.crepe.getMarkdown() : this._doc;
  }

  setMarkdown(markdown) {
    this._doc = markdown;
    if (!this._ready) return;
    this._suppressChange = true;
    try {
      this.crepe.setMarkdown(markdown, { addToHistory: false, origin: "external" });
    } finally {
      this._suppressChange = false;
    }
  }

  setReadonly(value) {
    this._readonly = !!value;
    this.crepe.setReadonly(this._readonly);
  }

  isComposing() {
    if (!this._ready) return false;
    let composing = false;
    this.crepe.editor.action((ctx) => {
      composing = Boolean(ctx.get(editorViewCtx).composing);
    });
    return composing;
  }

  focus() {
    if (!this._ready || this._readonly) return;
    this.crepe.editor.action((ctx) => {
      ctx.get(editorViewCtx).focus();
    });
  }

  focusEnd() {
    if (!this._ready || this._readonly) return;
    this.crepe.editor.action((ctx) => {
      const view = ctx.get(editorViewCtx);
      const tr = view.state.tr.setSelection(Selection.atEnd(view.state.doc)).scrollIntoView();
      view.dispatch(tr);
      view.focus();
    });
  }
}

window.MilkdownEditor = MilkdownEditor;
