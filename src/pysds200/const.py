"""Protocol constants for the Uniden SDS-series remote command interface.

Values here are functional interface facts taken from Uniden's published
"SDS Series Remote Command Specification" and from observed on-the-wire
behaviour. See ``docs/PROTOCOL.md`` for the notes this module is built from.
"""

from __future__ import annotations

# Default network command endpoint of an SDS200 on Ethernet.
# The scanner listens for ASCII commands on this UDP port. (The SDS100, which
# has no Ethernet, exposes the same command set over its USB CDC serial port.)
DEFAULT_HOST = "192.168.1.100"
DEFAULT_UDP_PORT = 50536

# Every command and every response line is terminated with a carriage return.
TERMINATOR = "\r"

# Field delimiter within a command / response line.
DELIMITER = ","

# RTSP audio server. The scanner serves live receiver audio as G.711 mu-law,
# 8 kHz mono, at this path over standard RTSP (TCP 554, media over RTP/UDP).
RTSP_PORT = 554
RTSP_PATH = "au:scanner.au"

# --- Commands (subset; see the spec for the full set) -----------------------
CMD_MODEL = "MDL"          # -> model string, e.g. "SDS200"
CMD_VERSION = "VER"        # -> firmware version string
CMD_STATUS = "STS"         # -> display/status snapshot
CMD_GET_INFO = "GSI"       # -> <ScannerInfo> XML (request/response)
CMD_PUSH_INFO = "PSI"      # -> <ScannerInfo> XML, pushed periodically
CMD_GET_LCD_TEXT = "GLT"   # -> <GLT> XML (menu/list text)
CMD_KEY = "KEY"            # KEY,<key>,<mode>  press a front-panel key
CMD_VOLUME = "VOL"         # VOL,<0-29>        get/set volume
CMD_SQUELCH = "SQL"        # SQL,<0-15>        get/set squelch

# --- Response sentinels -----------------------------------------------------
RESP_OK = "OK"
RESP_NG = "NG"             # "no good" — command refused in current state
RESP_ERR = "ERR"          # followed by a 4-digit error code

# Error codes returned as ``<CMD>,ERR,<code>``.
ERROR_CODES = {
    "0001": "FILE ACCESS ERROR",
    "0002": "LOW BATTERY",
    "0003": "SESSION OVER LIMIT",
    "0004": "RTC LOST",
}

# --- Audio format facts (RTSP stream) --------------------------------------
AUDIO_SAMPLE_RATE = 8000
AUDIO_CHANNELS = 1
AUDIO_CODEC = "PCMU"  # G.711 mu-law
