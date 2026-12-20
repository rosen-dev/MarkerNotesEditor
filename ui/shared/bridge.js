(function () {
  "use strict";

  let native = null;

  window.appBridge = {
    minimizeWindow: () => native?.minimizeWindow(),
    closeWindow: () => (native ? native.closeWindow() : window.close()),
    startDrag: () => native?.startDrag(),
    startResize: (edges) => native?.startResize(edges),
  };

  if (!/QtWebEngine/i.test(navigator.userAgent)) return;

  const script = document.createElement("script");
  script.src = "qrc:///qtwebchannel/qwebchannel.js";
  script.onload = () => {
    if (typeof QWebChannel === "undefined" || !window.qt?.webChannelTransport) return;
    new QWebChannel(qt.webChannelTransport, (channel) => {
      native = channel.objects.appBridge;
    });
  };
  document.head.appendChild(script);
})();
