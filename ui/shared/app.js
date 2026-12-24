(function () {
  "use strict";

  const bridge = window.appBridge;
  const editorAPI = window.editorAPI;
  const draftBanner = window.draftBanner;
  if (!bridge) return;

  const bannerRoot = document.getElementById("draftBannerRoot");
  let latestEditorHeight = 0;
  let latestBannerHeight = bannerRoot ? Math.ceil(bannerRoot.getBoundingClientRect().height) : 0;
  let lastSentEditorHeight = -1;
  let lastSentBannerHeight = -1;

  const pushContentHeight = () => {
    if (latestEditorHeight === lastSentEditorHeight && latestBannerHeight === lastSentBannerHeight) {
      return;
    }
    lastSentEditorHeight = latestEditorHeight;
    lastSentBannerHeight = latestBannerHeight;
    bridge.setContentHeight(latestEditorHeight, latestBannerHeight);
  };

  if (editorAPI) {
    editorAPI.onReady(() => bridge.notifyReady());
    editorAPI.onChange(({ name, markdown }) => bridge.notifyChange(name, markdown));
    if (typeof editorAPI.onCompositionChange === "function") {
      editorAPI.onCompositionChange((composing) => bridge.notifyComposition(composing));
    }
    if (typeof editorAPI.onExitRequested === "function") {
      editorAPI.onExitRequested(() => bridge.requestExitEdit());
    }
    if (typeof editorAPI.onContentHeightChange === "function") {
      editorAPI.onContentHeightChange((height) => {
        latestEditorHeight = Math.max(0, Math.ceil(height || 0));
        pushContentHeight();
      });
    }
  }

  if (bannerRoot && typeof ResizeObserver !== "undefined") {
    new ResizeObserver(() => {
      const next = Math.ceil(bannerRoot.getBoundingClientRect().height);
      if (next !== latestBannerHeight) {
        latestBannerHeight = next;
        pushContentHeight();
      }
    }).observe(bannerRoot);
  }

  if (draftBanner) {
    draftBanner.onAction((action) => {
      if (action === "locate") {
        bridge.locateDraft();
      } else if (action === "confirmSave") {
        bridge.confirmSaveDraft();
      } else if (action === "discard") {
        bridge.discardDraft();
      }
    });
  }

  const isStatusInput = (el) =>
    Boolean(el && typeof el.matches === "function" && el.matches(".status-bar input, .status-bar textarea"));

  document.addEventListener("focusin", (e) => {
    if (isStatusInput(e.target)) bridge.setChromePinned(true);
  });

  document.addEventListener("focusout", (e) => {
    if (isStatusInput(e.target) && !isStatusInput(e.relatedTarget)) {
      bridge.setChromePinned(false);
    }
  });
})();
