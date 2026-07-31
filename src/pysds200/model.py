"""Parsed representation of the scanner's ``<ScannerInfo>`` status document.

``GSI`` (get) and ``PSI`` (push) both return the same XML shape. The document
varies by radio mode: a *conventional* scan carries a ``<ConvFrequency>``
element, a *trunked* scan carries ``<Site>`` / ``<TGID>`` / ``<SiteFrequency>``
instead. :class:`ScannerInfo` normalises both so callers can read
``.channel``, ``.tgid`` and ``.frequency_mhz`` without caring which mode the
radio is in.
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from typing import Dict, List, Optional


def _to_float(text: Optional[str]) -> Optional[float]:
    """Parse a possibly-unit-suffixed numeric field, e.g. ``" 154.4150MHz"``."""
    if not text:
        return None
    cleaned = text.strip().rstrip("MHz").rstrip("mHz").strip()
    try:
        return float(cleaned)
    except ValueError:
        return None


def _tgid_number(raw: Optional[str]) -> Optional[int]:
    """``"TGID:16"`` -> ``16``; tolerate a bare number too."""
    if not raw:
        return None
    token = raw.split(":", 1)[-1].strip()
    try:
        return int(token)
    except ValueError:
        return None


@dataclass
class ScannerInfo:
    """A single snapshot of what the scanner is doing right now.

    ``elements`` holds the raw attribute dict of each top-level element keyed by
    tag name (last occurrence wins for singletons); ``xml`` is the source
    document. The convenience properties below are the ergonomic surface.
    """

    mode: Optional[str] = None          # ScannerInfo@Mode, e.g. "Trunk Scan Hold"
    v_screen: Optional[str] = None      # ScannerInfo@V_Screen, e.g. "trunk_scan"
    elements: Dict[str, dict] = field(default_factory=dict)
    xml: str = ""

    # -- construction --------------------------------------------------------
    @classmethod
    def from_xml(cls, xml_text: str) -> "ScannerInfo":
        # The scanner may prefix an XML declaration; ElementTree handles it.
        root = ET.fromstring(xml_text)
        if root.tag != "ScannerInfo":
            # Some firmwares wrap or the caller passed a fragment; find it.
            found = root.find(".//ScannerInfo")
            if found is None:
                raise ValueError(f"not a ScannerInfo document (root <{root.tag}>)")
            root = found
        elements: Dict[str, dict] = {}
        for child in root:
            elements[child.tag] = dict(child.attrib)
        return cls(
            mode=root.attrib.get("Mode"),
            v_screen=root.attrib.get("V_Screen"),
            elements=elements,
            xml=xml_text,
        )

    # -- convenience accessors ----------------------------------------------
    def _attr(self, tag: str, attr: str) -> Optional[str]:
        return self.elements.get(tag, {}).get(attr)

    @property
    def is_trunked(self) -> bool:
        return "TGID" in self.elements or "Site" in self.elements

    @property
    def system(self) -> Optional[str]:
        return self._attr("System", "Name")

    @property
    def department(self) -> Optional[str]:
        return self._attr("Department", "Name")

    @property
    def site(self) -> Optional[str]:
        return self._attr("Site", "Name")

    @property
    def channel(self) -> Optional[str]:
        """Human-readable name of the active channel/talkgroup, either mode."""
        return self._attr("TGID", "Name") or self._attr("ConvFrequency", "Name")

    @property
    def tgid(self) -> Optional[int]:
        return _tgid_number(self._attr("TGID", "TGID"))

    @property
    def frequency_mhz(self) -> Optional[float]:
        return _to_float(
            self._attr("ConvFrequency", "Freq") or self._attr("SiteFrequency", "Freq")
        )

    @property
    def modulation(self) -> Optional[str]:
        return self._attr("ConvFrequency", "Mod") or self._attr("TGID", "Mod")

    @property
    def service_type(self) -> Optional[str]:
        return self._attr("ConvFrequency", "SvcType") or self._attr("TGID", "SvcType")

    # -- <Property> live meters ---------------------------------------------
    @property
    def signal(self) -> Optional[int]:
        """Front-panel signal-bar meter (0-5), from ``<Property Sig=...>``."""
        raw = self._attr("Property", "Sig")
        return int(raw) if raw and raw.isdigit() else None

    @property
    def rssi(self) -> Optional[float]:
        return _to_float(self._attr("Property", "Rssi"))

    @property
    def squelch_open(self) -> bool:
        """True when audio is actually present (signal meter above zero)."""
        sig = self.signal
        return sig is not None and sig > 0

    @property
    def recording(self) -> bool:
        return self._attr("Property", "Rec") == "On"

    @property
    def p25_status(self) -> Optional[str]:
        return self._attr("Property", "P25Status")

    # -- tagging helper ------------------------------------------------------
    def tag(self) -> Dict[str, object]:
        """A flat dict of the fields worth attaching to a transcription row."""
        return {
            "mode": self.mode,
            "system": self.system,
            "department": self.department,
            "site": self.site,
            "channel": self.channel,
            "tgid": self.tgid,
            "frequency_mhz": self.frequency_mhz,
            "modulation": self.modulation,
            "service_type": self.service_type,
            "signal": self.signal,
            "rssi": self.rssi,
            "p25_status": self.p25_status,
            "trunked": self.is_trunked,
        }

    def __str__(self) -> str:  # pragma: no cover - cosmetic
        bits: List[str] = []
        if self.system:
            bits.append(self.system)
        if self.department:
            bits.append(self.department)
        if self.channel:
            bits.append(self.channel)
        if self.tgid is not None:
            bits.append(f"TGID:{self.tgid}")
        if self.frequency_mhz is not None:
            bits.append(f"{self.frequency_mhz:.4f}MHz")
        head = " / ".join(bits) if bits else (self.mode or "idle")
        return f"<ScannerInfo {head}{' *' if self.squelch_open else ''}>"
