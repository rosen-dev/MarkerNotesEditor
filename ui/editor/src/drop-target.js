import { NodeSelection } from "@milkdown/kit/prose/state";

export function getBlockDragSelection(view) {
  const dragging = view.dragging;
  return dragging?.move && dragging.node instanceof NodeSelection ? dragging.node : null;
}

function collectCandidates(view, container, startPos) {
  const candidates = [];
  container.forEach((child, offset) => {
    const pos = startPos + offset;
    const dom = view.nodeDOM(pos);
    if (!(dom instanceof HTMLElement)) return;
    const rect = dom.getBoundingClientRect();
    if (rect.height > 0) candidates.push({ pos, end: pos + child.nodeSize, rect });
  });
  return candidates;
}

function pickFromCandidates(candidates, clientY) {
  if (!candidates.length) return null;
  for (let i = 0; i < candidates.length; i++) {
    const c = candidates[i];
    if (clientY < c.rect.top + c.rect.height / 2) {
      return {
        pos: c.pos,
        lineY: i === 0 ? c.rect.top : (candidates[i - 1].rect.bottom + c.rect.top) / 2,
        left: c.rect.left,
        width: c.rect.width,
      };
    }
  }
  const last = candidates[candidates.length - 1];
  return { pos: last.end, lineY: last.rect.bottom, left: last.rect.left, width: last.rect.width };
}

function isTopLevelListItem(sel) {
  return sel.node.type.name === "list_item" && sel.$from.depth === 1;
}

export function findDropTarget(view, clientY, sel) {
  if (isTopLevelListItem(sel)) {
    const listPos = sel.$from.before(1);
    const listNode = sel.$from.node(1);
    const listDom = view.nodeDOM(listPos);
    const listRect = listDom instanceof HTMLElement ? listDom.getBoundingClientRect() : null;

    if (!listRect || clientY < listRect.top || clientY > listRect.bottom) {
      const topTarget = pickFromCandidates(collectCandidates(view, view.state.doc, 0), clientY);
      if (!topTarget) return null;
      if (listNode.childCount === 1 && (topTarget.pos === listPos || topTarget.pos === listPos + listNode.nodeSize)) {
        return null;
      }
      return { ...topTarget, mode: "lift" };
    }
  }

  const target = pickFromCandidates(collectCandidates(view, sel.$from.parent, sel.$from.start()), clientY);
  if (!target || target.pos === sel.from || target.pos === sel.to) return null;
  return { ...target, mode: "sibling" };
}

export function applyBlockDrop(view, sel, target) {
  const { from, to, node } = sel;
  let deleteFrom = from;
  let deleteTo = to;
  let insertNode = node;
  let selectOffset = 0;

  if (target.mode === "lift" && isTopLevelListItem(sel)) {
    const listPos = sel.$from.before(1);
    const listNode = sel.$from.node(1);
    const listEnd = listPos + listNode.nodeSize;
    if (listNode.childCount === 1) {
      deleteFrom = listPos;
      deleteTo = listEnd;
      if (deleteFrom <= target.pos && target.pos <= deleteTo) return;
    }
    insertNode = listNode.type.create(listNode.attrs, node);
    selectOffset = 1;
  } else if (target.pos === from || target.pos === to) {
    return;
  }

  const tr = view.state.tr.delete(deleteFrom, deleteTo);
  const insertPos = target.pos <= deleteFrom ? target.pos : target.pos - (deleteTo - deleteFrom);
  tr.insert(insertPos, insertNode);

  const selPos = insertPos + selectOffset;
  const selNode = selPos < tr.doc.content.size ? tr.doc.nodeAt(selPos) : null;
  if (selNode && NodeSelection.isSelectable(selNode)) {
    tr.setSelection(NodeSelection.create(tr.doc, selPos));
  }
  view.focus();
  view.dispatch(tr.setMeta("uiEvent", "drop"));
}
