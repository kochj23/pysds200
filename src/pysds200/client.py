"""UDP client for the Uniden SDS-series remote command protocol.

Clean-room: implemented only from Uniden's published remote command
specification and observed on-the-wire behaviour. See ``docs/PROTOCOL.md``.

The scanner is a request/response peer on ``UDP:50536``. Each command is an
ASCII line ``CMD[,arg...]`` terminated by ``\\r``; the reply is a line in the
same shape, ``CMD,OK`` / ``CMD,NG`` / ``CMD,ERR,<code>`` for simple commands, or
an XML document for :meth:`Scanner.get_info`.
"""

from __future__ import annotations

import socket
import threading
import time
from typing import Callable, Optional

from . import const
from .model import ScannerInfo


class ScannerError(RuntimeError):
    """The scanner refused a command (``NG``) or returned an ``ERR`` code."""


class Scanner:
    """A connection to one SDS-series scanner over its UDP command port.

    Example::

        from pysds200 import Scanner

        with Scanner("192.168.1.50") as s:
            print(s.model())            # "SDS200"
            info = s.get_info()         # a ScannerInfo snapshot
            print(info.system, info.channel, info.tgid)

            s.on_info = lambda i: print(i)
            s.stream(hz=5)              # poll + callback until s.stop()
    """

    def __init__(
        self,
        host: str = const.DEFAULT_HOST,
        port: int = const.DEFAULT_UDP_PORT,
        timeout: float = 2.0,
    ) -> None:
        self.host = host
        self.port = port
        self.timeout = timeout
        self._sock: Optional[socket.socket] = None
        self._lock = threading.Lock()

        #: Set this to receive :class:`ScannerInfo` snapshots from :meth:`stream`.
        self.on_info: Optional[Callable[[ScannerInfo], None]] = None
        self._stream_thread: Optional[threading.Thread] = None
        self._stop = threading.Event()

    # -- connection ----------------------------------------------------------
    def connect(self) -> "Scanner":
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.settimeout(self.timeout)
        # ``connect`` on a UDP socket just fixes the peer so we can use
        # send/recv and get ICMP-unreachable errors surfaced.
        sock.connect((self.host, self.port))
        self._sock = sock
        return self

    def close(self) -> None:
        self.stop()
        if self._sock is not None:
            self._sock.close()
            self._sock = None

    def __enter__(self) -> "Scanner":
        return self.connect()

    def __exit__(self, *exc: object) -> None:
        self.close()

    # -- raw command I/O -----------------------------------------------------
    def command(self, cmd: str, *args: object, expect_xml: bool = False) -> str:
        """Send ``cmd[,args]`` and return the response body (terminator stripped).

        For ``expect_xml`` commands the socket is drained until the closing
        ``</...>`` tag arrives (the document can span more than one datagram).
        Raises :class:`ScannerError` on an ``NG`` / ``ERR`` reply.
        """
        if self._sock is None:
            raise ScannerError("not connected; call connect() first")
        line = const.DELIMITER.join([cmd, *(str(a) for a in args)]) + const.TERMINATOR
        with self._lock:
            self._sock.sendall(line.encode("ascii"))
            raw = self._recv(expect_xml=expect_xml)
        return self._unwrap(cmd, raw, expect_xml=expect_xml)

    def _recv(self, expect_xml: bool) -> str:
        assert self._sock is not None
        buf = bytearray()
        deadline = time.monotonic() + self.timeout
        # An XML reply completes at its root close tag; a simple reply completes
        # at the first carriage return. Keep reading datagrams until then.
        done = "</ScannerInfo>" if expect_xml else const.TERMINATOR
        while time.monotonic() < deadline:
            try:
                buf.extend(self._sock.recv(65535))
            except socket.timeout:
                break
            if done in buf.decode("utf-8", errors="replace"):
                break
        return buf.decode("utf-8", errors="replace").strip("\r\n ")

    def _unwrap(self, cmd: str, raw: str, expect_xml: bool) -> str:
        if expect_xml:
            return raw
        # Strip the echoed command prefix if present: "MDL,SDS200" -> "SDS200".
        body = raw
        prefix = cmd + const.DELIMITER
        if body.startswith(prefix):
            body = body[len(prefix):]
        first = body.split(const.DELIMITER, 1)[0]
        if first == const.RESP_NG:
            raise ScannerError(f"{cmd}: refused (NG) in current scanner state")
        if first == const.RESP_ERR:
            code = body.split(const.DELIMITER)[1] if const.DELIMITER in body else "?"
            raise ScannerError(f"{cmd}: ERR {code} ({const.ERROR_CODES.get(code, 'unknown')})")
        return body

    # -- convenience commands -----------------------------------------------
    def model(self) -> str:
        """Model string, e.g. ``"SDS200"``."""
        return self.command(const.CMD_MODEL)

    def version(self) -> str:
        """Firmware version string."""
        return self.command(const.CMD_VERSION)

    def get_info(self) -> ScannerInfo:
        """One :class:`ScannerInfo` snapshot via ``GSI`` (request/response)."""
        return ScannerInfo.from_xml(self.command(const.CMD_GET_INFO, expect_xml=True))

    def audio_url(self) -> str:
        """The RTSP URL of the live receiver audio (G.711 mu-law, 8 kHz mono)."""
        return f"rtsp://{self.host}/{const.RTSP_PATH}"

    # -- continuous status ---------------------------------------------------
    def stream(self, hz: float = 5.0, background: bool = True) -> None:
        """Poll ``GSI`` at ``hz`` and hand each snapshot to :attr:`on_info`.

        Polling ``GSI`` is used rather than the ``PSI`` push because it is the
        firmware-guaranteed path and its cadence is fully under our control.
        With ``background=False`` this blocks the caller until :meth:`stop`.
        """
        self._stop.clear()

        def _loop() -> None:
            period = 1.0 / hz if hz > 0 else 0.0
            while not self._stop.is_set():
                start = time.monotonic()
                try:
                    info = self.get_info()
                    if self.on_info is not None:
                        self.on_info(info)
                except (ScannerError, ValueError, socket.error):
                    # Transient — keep polling; a wedged link will show as gaps.
                    pass
                if period:
                    self._stop.wait(max(0.0, period - (time.monotonic() - start)))

        if background:
            self._stream_thread = threading.Thread(
                target=_loop, name="pysds200-stream", daemon=True
            )
            self._stream_thread.start()
        else:
            _loop()

    def stop(self) -> None:
        """Stop a background :meth:`stream`."""
        self._stop.set()
        if self._stream_thread is not None:
            self._stream_thread.join(timeout=self.timeout + 1.0)
            self._stream_thread = None
