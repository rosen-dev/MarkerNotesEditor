(function () {
  "use strict";

  let native = null;
  const queue = [];

  const callNative = (method, args) => {
    if (native && typeof native[method] === "function") {
      native[method](...args);
      return;
    }
    if (isQt) {
      queue.push([method, args]);
    }
  };

  const isQt = /QtWebEngine/i.test(navigator.userAgent);

  window.appBridge = {
    minimizeWindow: () => native?.minimizeWindow(),
    closeWindow: () => (native ? native.closeWindow() : window.close()),
    startDrag: () => native?.startDrag(),
    startResize: (edges) => native?.startResize(edges),
    setChromePinned: (pinned) => callNative("setChromePinned", [Boolean(pinned)]),
    setContentHeight: (editorHeight, extraHeight) =>
      callNative("setContentHeight", [Math.round(editorHeight || 0), Math.round(extraHeight || 0)]),
    notifyReady: () => callNative("notifyReady", []),
    notifyChange: (name, markdown) => callNative("notifyChange", [name, markdown]),
    notifyComposition: (composing) => callNative("notifyComposition", [Boolean(composing)]),
    requestExitEdit: () => callNative("requestExitEdit", []),
    locateDraft: () => callNative("locateDraft", []),
    confirmSaveDraft: () => callNative("confirmSaveDraft", []),
    discardDraft: () => callNative("discardDraft", []),
  };

  if (!isQt) return;

  const script = document.createElement("script");
  script.src = "qrc:///qtwebchannel/qwebchannel.js";
  script.onload = () => {
    if (typeof QWebChannel === "undefined" || !window.qt?.webChannelTransport) return;
    new QWebChannel(qt.webChannelTransport, (channel) => {
      native = channel.objects.appBridge;
      while (queue.length > 0) {
        const [method, args] = queue.shift();
        if (typeof native[method] === "function") {
          native[method](...args);
        }
      }
    });
  };
  document.head.appendChild(script);
})();
