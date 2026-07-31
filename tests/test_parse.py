"""Offline tests: parse real <ScannerInfo> documents from the Uniden spec.

No hardware required -- these exercise the XML normalisation in model.py.
"""

from pysds200 import ScannerInfo

# Conventional-scan example, taken verbatim from Uniden's remote command spec.
CONVENTIONAL = """<?xml version="1.0" encoding="utf-8"?>
<ScannerInfo Mode="Scan" V_Screen="conventional_scan">
  <MonitorList Name="Full Database" Index="4294967295" ListType="FullDb" />
  <System Name="Calcasieu" Index="283" SystemType="Conventional" Hold="On" />
  <Department Name="Calcasieu Parish - Parish Fire &amp; Medical" Index="286" Hold="Off" />
  <ConvFrequency Name="DeQuincy Fire Department" Index="290" Freq=" 154.4150MHz"
       Mod="NFM" Hold="On" SvcType="Fire Dispatch" />
  <Property VOL="0" SQL="9" Sig="3" Rec="Off" P25Status="None" Rssi="0.377" />
</ScannerInfo>"""

# Trunked-scan example (Site + TGID + SiteFrequency).
TRUNKED = """<ScannerInfo Mode="Trunk Scan Hold" V_Screen="trunk_scan">
  <System Name="Calcasieu 911" Index="1" SystemType="Motorola" Hold="Off" />
  <Department Name="Law Enforcement" Index="2" Hold="Off" />
  <Site Name="Simulcast" Index="3" />
  <TGID Name="Sheriff Dispatch" TGID="TGID:16" Mod="Digital" SvcType="Law Dispatch" />
  <SiteFrequency Name="" Freq=" 851.0375MHz" />
  <Property VOL="10" SQL="0" Sig="5" Rec="On" P25Status="P25" Rssi="0.812" />
</ScannerInfo>"""

IDLE = '<ScannerInfo Mode="Scan" V_Screen="conventional_scan"><Property Sig="0" /></ScannerInfo>'


def test_conventional_fields():
    info = ScannerInfo.from_xml(CONVENTIONAL)
    assert info.mode == "Scan"
    assert info.system == "Calcasieu"
    assert info.department == "Calcasieu Parish - Parish Fire & Medical"
    assert info.channel == "DeQuincy Fire Department"
    assert info.frequency_mhz == 154.4150
    assert info.modulation == "NFM"
    assert info.service_type == "Fire Dispatch"
    assert info.is_trunked is False
    assert info.tgid is None
    assert info.signal == 3
    assert info.squelch_open is True


def test_trunked_fields():
    info = ScannerInfo.from_xml(TRUNKED)
    assert info.is_trunked is True
    assert info.site == "Simulcast"
    assert info.channel == "Sheriff Dispatch"
    assert info.tgid == 16
    assert info.frequency_mhz == 851.0375
    assert info.service_type == "Law Dispatch"
    assert info.p25_status == "P25"
    assert info.recording is True
    assert info.rssi == 0.812


def test_idle_has_no_signal():
    info = ScannerInfo.from_xml(IDLE)
    assert info.squelch_open is False
    assert info.channel is None


def test_tag_is_flat_and_complete():
    tag = ScannerInfo.from_xml(TRUNKED).tag()
    assert tag["system"] == "Calcasieu 911"
    assert tag["tgid"] == 16
    assert tag["trunked"] is True
    assert set(tag) == {
        "mode", "system", "department", "site", "channel", "tgid",
        "frequency_mhz", "modulation", "service_type", "signal",
        "rssi", "p25_status", "trunked",
    }
