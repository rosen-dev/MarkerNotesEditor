(function () {
  "use strict";

  const root = document.getElementById("draftBannerRoot");
  if (!root) return;

  root.innerHTML = `
    <div class="draft-banner" id="draftBanner" role="alert" hidden>
      <div class="draft-banner-main">
        <svg class="draft-banner-icon" width="14" height="14" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
          <path d="M8 1.8 14.5 13.5H1.5L8 1.8z" />
          <path d="M8 6.2v3.5" />
          <circle cx="8" cy="11.8" r="0.6" fill="currentColor" stroke="none" />
        </svg>
        <span class="draft-banner-text" id="draftBannerText"></span>
      </div>
      <div class="draft-banner-actions">
        <button type="button" class="draft-btn draft-btn-locate" id="draftPrimaryBtn"></button>
        <button type="button" class="draft-btn draft-btn-discard" id="draftDiscardBtn">放弃草稿</button>
      </div>
    </div>
  `;

  const bannerEl = document.getElementById("draftBanner");
  const textEl = document.getElementById("draftBannerText");
  const primaryBtn = document.getElementById("draftPrimaryBtn");
  const discardBtn = document.getElementById("draftDiscardBtn");

  let visible = false;
  let step = "unlocated";
  let confirmDiscard = false;
  let discardTimer = null;
  const actionListeners = [];

  const emitAction = (action) => {
    actionListeners.forEach((fn) => fn(action));
  };

  function resetDiscard() {
    confirmDiscard = false;
    clearTimeout(discardTimer);
    discardTimer = null;
    discardBtn.textContent = "放弃草稿";
    discardBtn.classList.remove("confirming");
  }

  function applyStep(nextStep) {
    step = nextStep === "located" ? "located" : "unlocated";
    primaryBtn.textContent = step === "located" ? "确认保存" : "定位到原位置";
    primaryBtn.classList.toggle("draft-btn-locate", step !== "located");
    primaryBtn.classList.toggle("draft-btn-confirm", step === "located");
  }

  function buildMessage(options) {
    if (options.message) return options.message;
    const target = options.target || "原 Marker";
    if (options.step === "mismatch") {
      return `当前项目不匹配，请先在 DaVinci 打开《${options.project || target}》`;
    }
    if (options.step === "located") {
      return `已定位到原 Marker · ${target}，确认保存？`;
    }
    return `保存失败，已锁定草稿 · ${target}`;
  }

  primaryBtn.addEventListener("click", () => {
    resetDiscard();
    emitAction(step === "located" ? "confirmSave" : "locate");
  });

  discardBtn.addEventListener("click", () => {
    if (!confirmDiscard) {
      confirmDiscard = true;
      discardBtn.textContent = "确认放弃?";
      discardBtn.classList.add("confirming");
      clearTimeout(discardTimer);
      discardTimer = setTimeout(resetDiscard, 3000);
      return;
    }
    resetDiscard();
    emitAction("discard");
  });

  function show(options) {
    const opts = options || {};
    resetDiscard();
    const msg = buildMessage(opts);
    textEl.textContent = msg;
    textEl.title = msg;
    applyStep(opts.step);
    visible = true;
    bannerEl.hidden = false;
  }

  function hide() {
    resetDiscard();
    visible = false;
    bannerEl.hidden = true;
  }

  window.draftBanner = {
    show,
    hide,
    isVisible: () => visible,
    onAction: (fn) => {
      if (typeof fn === "function") actionListeners.push(fn);
    },
  };
})();
