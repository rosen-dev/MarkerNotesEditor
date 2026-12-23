from __future__ import annotations

from collections.abc import Callable

from PyQt6.QtCore import QObject
from PyQt6.QtNetwork import QLocalServer, QLocalSocket

DEFAULT_SERVER_NAME = "MarkerNotesEditor_SingleInstance_v1"
ACTIVATE_CMD = b"activate\n"


class SingleInstanceGuard(QObject):
    def __init__(
        self,
        server_name: str = DEFAULT_SERVER_NAME,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._server_name = server_name
        self._server: QLocalServer | None = None
        self._on_activate: Callable[[], None] | None = None

    def set_on_activate(self, callback: Callable[[], None]) -> None:
        self._on_activate = callback

    def try_acquire(self) -> bool:
        probe = QLocalSocket()
        probe.connectToServer(self._server_name)
        if probe.waitForConnected(250):
            probe.write(ACTIVATE_CMD)
            probe.flush()
            probe.waitForBytesWritten(250)
            probe.disconnectFromServer()
            return False

        QLocalServer.removeServer(self._server_name)
        server = QLocalServer(self)
        server.newConnection.connect(self._handle_connection)
        if not server.listen(self._server_name):
            return False
        self._server = server
        return True

    def close(self) -> None:
        if self._server is not None:
            self._server.close()
            self._server = None

    def _handle_connection(self) -> None:
        if self._server is None:
            return
        triggered = False
        while self._server.hasPendingConnections():
            sock = self._server.nextPendingConnection()
            if sock is None:
                continue
            sock.readAll()
            sock.disconnectFromServer()
            sock.deleteLater()
            triggered = True
        if triggered and self._on_activate is not None:
            self._on_activate()
