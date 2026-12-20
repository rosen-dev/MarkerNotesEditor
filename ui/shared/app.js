(function () {
  "use strict";

  const bridge = window.appBridge;
  const editorAPI = window.editorAPI;
  const draftBanner = window.draftBanner;
  if (!bridge) return;

  if (editorAPI) {
    editorAPI.onReady(() => bridge.notifyReady());
    editorAPI.onChange(({ name, markdown }) => bridge.notifyChange(name, markdown));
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
})();
