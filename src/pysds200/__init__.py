"""pysds200 -- a dependency-light Python client for Uniden SDS-series scanners.

Speaks Uniden's published remote command protocol (``UDP:50536``) to read the
scanner's live status -- system, department, talkgroup name + numeric TGID,
frequency, signal -- as parsed :class:`ScannerInfo` snapshots, and points you at
the RTSP audio stream for the receiver's audio.

The scanner has already done the trunk-tracking and database lookup, so you get
human-readable names, not raw TGIDs -- which makes it a clean source for logging,
transcription, and mapping pipelines.

Clean-room: implemented only from Uniden's published remote command
specification and observed on-the-wire behaviour. See ``docs/PROTOCOL.md``.
"""

from __future__ import annotations

from .client import Scanner, ScannerError
from .model import ScannerInfo

__version__ = "0.1.0"

from . import const as Const  # noqa: E402  (re-export as a namespace)

__all__ = ["Scanner", "ScannerError", "ScannerInfo", "Const", "__version__"]
