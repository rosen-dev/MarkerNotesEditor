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
import { gapCursor } from "@milkdown/kit/prose/gapcursor";
import { $prose } from "@milkdown/kit/utils";
import { createBlockDragPlugin } from "./block-drag.js";

const nativeGapCursor = $prose(() => gapCursor());
const blockDragPlugin = $prose(() => createBlockDragPlugin());

class MilkdownEditor {
  constructor({ parent, initialDoc = "" }) {
    this._doc = initialDoc;
    this._ready = false;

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
      .addFeature(blockEdit, { blockHandle: { getOffset: () => 8 } });

    this.crepe.editor.use(nativeGapCursor).use(blockDragPlugin);
    this.crepe.create().then(() => {
      this._ready = true;
    });
  }

  getMarkdown() {
    return this._ready ? this.crepe.getMarkdown() : this._doc;
  }

  setMarkdown(markdown) {
    this._doc = markdown;
    if (this._ready) this.crepe.setMarkdown(markdown);
  }

  focus() {
    if (!this._ready) return;
    this.crepe.editor.action((ctx) => {
      ctx.get(editorViewCtx).focus();
    });
  }
}

window.MilkdownEditor = MilkdownEditor;
