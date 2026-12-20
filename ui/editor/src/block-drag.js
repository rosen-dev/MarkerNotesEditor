import { Plugin, PluginKey } from "@milkdown/kit/prose/state";
import { applyBlockDrop, findDropTarget, getBlockDragSelection } from "./drop-target.js";

const blockDragKey = new PluginKey("MARKER_BLOCK_DRAG");

export function createBlockDragPlugin() {
  return new Plugin({
    key: blockDragKey,
    view(view) {
      const line = document.createElement("div");
      line.className = "marker-drop-line";
      line.style.cssText =
        "position:fixed;z-index:90;height:2px;background:#2383e2;border-radius:2px;pointer-events:none;display:none;";
      document.body.appendChild(line);

      let activeTarget = null;

      const hide = () => {
        activeTarget = null;
        line.style.display = "none";
      };

      const onDragOver = (event) => {
        const sel = getBlockDragSelection(view);
        if (!sel || !view.editable) return hide();
        event.preventDefault();
        event.stopPropagation();
        if (event.dataTransfer) event.dataTransfer.dropEffect = "move";

        const target = findDropTarget(view, event.clientY, sel);
        if (!target) return hide();
        activeTarget = target;
        line.style.left = `${Math.round(target.left)}px`;
        line.style.top = `${Math.round(target.lineY - 1)}px`;
        line.style.width = `${Math.round(target.width)}px`;
        line.style.display = "block";
      };

      const onDrop = (event) => {
        const sel = getBlockDragSelection(view);
        if (!sel || !view.editable) return hide();
        event.preventDefault();
        event.stopPropagation();

        const target = findDropTarget(view, event.clientY, sel) || activeTarget;
        hide();
        view.dragging = null;
        view.dom.dataset.dragging = "false";
        if (target) applyBlockDrop(view, sel, target);
      };

      const onDragLeave = (event) => {
        if (event.relatedTarget && !view.dom.contains(event.relatedTarget)) hide();
      };

      const listeners = [
        [view.dom, "dragover", onDragOver],
        [view.dom, "drop", onDrop],
        [view.dom, "dragend", hide],
        [view.dom, "dragleave", onDragLeave],
        [document, "dragend", hide],
      ];
      listeners.forEach(([el, type, fn]) => el.addEventListener(type, fn, true));

      return {
        destroy() {
          hide();
          line.remove();
          listeners.forEach(([el, type, fn]) => el.removeEventListener(type, fn, true));
        },
      };
    },
  });
}
