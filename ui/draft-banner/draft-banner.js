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
  let handlers = {};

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
    if (step === "located") {
      if (typeof handlers.onConfirmSave === "function") handlers.onConfirmSave();
    } else if (typeof handlers.onLocate === "function") {
      handlers.onLocate();
    }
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
    if (typeof handlers.onDiscard === "function") handlers.onDiscard();
  });

  function show(options) {
    const opts = options || {};
    resetDiscard();
    handlers = {
      onLocate: opts.onLocate,
      onConfirmSave: opts.onConfirmSave,
      onDiscard: opts.onDiscard,
    };
    const msg = buildMessage(opts);
    textEl.textContent = msg;
    textEl.title = msg;
    applyStep(opts.step);
    visible = true;
    bannerEl.hidden = false;
  }

  function hide() {
    resetDiscard();
    handlers = {};
    visible = false;
    bannerEl.hidden = true;
  }

  window.draftBanner = {
    show,
    hide,
    isVisible: () => visible,
  };

  const demoSteps = [
    {
      label: "1/6 正常态",
      apply: () => {
        if (window.editorOverlay) window.editorOverlay.hide();
        hide();
      },
    },
    {
      label: "2/6 未定位",
      apply: () => {
        if (window.editorOverlay) window.editorOverlay.hide();
        show({ step: "unlocated", target: "Timeline 1 · 01:02:15:08" });
      },
    },
    {
      label: "3/6 项目不匹配",
      apply: () => {
        if (window.editorOverlay) window.editorOverlay.hide();
        show({ step: "mismatch", project: "2026_拉片分析_EP03" });
      },
    },
    {
      label: "4/6 已定位待确认",
      apply: () => {
        if (window.editorOverlay) window.editorOverlay.hide();
        show({ step: "located", target: "Timeline 1 · 01:02:15:08" });
      },
    },
    {
      label: "5/6 二次确认放弃",
      apply: () => {
        if (window.editorOverlay) window.editorOverlay.hide();
        show({ step: "located", target: "Timeline 1 · 01:02:15:08" });
        discardBtn.click();
        clearTimeout(discardTimer);
        discardTimer = null;
      },
    },
    {
      label: "6/6 保存中锁屏",
      apply: () => {
        hide();
        if (window.editorOverlay) window.editorOverlay.show();
      },
    },
  ];

  const demoBar = document.createElement("div");
  demoBar.style.cssText =
    "position:fixed;right:12px;bottom:46px;z-index:250;display:flex;align-items:center;gap:6px;padding:5px 8px;border:1px solid #cfcec9;border-radius:6px;background:#ffffff;box-shadow:0 4px 12px rgba(15,15,15,0.12);font-size:12px;color:#37352f;user-select:none;";
  demoBar.innerHTML =
    '<button type="button" data-act="prev" style="height:24px;padding:0 8px;border:1px solid #e3e2de;border-radius:4px;background:#f7f7f5;cursor:pointer;">上一步</button>' +
    '<span data-act="label" style="min-width:104px;text-align:center;"></span>' +
    '<button type="button" data-act="next" style="height:24px;padding:0 8px;border:1px solid #e3e2de;border-radius:4px;background:#f7f7f5;cursor:pointer;">下一步</button>';
  document.body.appendChild(demoBar);

  const labelEl = demoBar.querySelector('[data-act="label"]');
  let demoIdx = 1;
  const renderDemo = () => {
    const item = demoSteps[demoIdx];
    labelEl.textContent = item.label;
    item.apply();
  };
  demoBar.addEventListener("click", (e) => {
    const act = e.target.getAttribute("data-act");
    if (act === "prev") {
      demoIdx = (demoIdx - 1 + demoSteps.length) % demoSteps.length;
      renderDemo();
    } else if (act === "next") {
      demoIdx = (demoIdx + 1) % demoSteps.length;
      renderDemo();
    }
  });
  renderDemo();
})();
