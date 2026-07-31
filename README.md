# pysds200

A small, dependency-light **Python client for Uniden SDS-series scanners**
(SDS200 over Ethernet, SDS100 over USB), speaking Uniden's published
**remote command protocol** (`UDP:50536`).

The scanner has already done the hard part — trunk-tracking a P25 system and
looking the talkgroup up in its database — so instead of raw audio you get
**structured, human-readable status**: system, department, talkgroup *name* and
numeric TGID, frequency, and live signal. That makes an SDS a clean source for
logging, mapping, and speech-to-text pipelines. `pysds200` reads that status and
points you at the receiver's RTSP audio stream.

> **Status:** early. Parsing is verified against the documented `<ScannerInfo>`
> examples; the network command path (`UDP:50536`) is established by
> implementers rather than spelled out in Uniden's PDF — treat the port as
> empirically confirmed. Pure standard library, no dependencies.

## How it fits together

```mermaid
flowchart LR
    SDS["Uniden SDS200<br/>P25 trunk-tracking scanner"]
    LIB["pysds200<br/>Scanner client"]
    FF["ffmpeg / RTSP client"]
    APP["your pipeline<br/>logging · speech-to-text · mapping"]
    SDS -- "UDP:50536 GSI/PSI<br/>system · dept · TGID · freq" --> LIB
    SDS -- "RTSP :554 · G.711 μ-law 8kHz<br/>rtsp://ip/au:scanner.au" --> FF
    LIB -- "ScannerInfo snapshots" --> APP
    FF -- "audio" --> APP
```

Put the scanner on the network with a static IP. `pysds200` polls its status
over UDP; audio is a separate standard RTSP stream you consume however you like.

## Quick start

```python
from pysds200 import Scanner

with Scanner("192.168.1.50") as s:
    print(s.model(), s.version())        # "SDS200" "1.23.45"

    info = s.get_info()                  # one ScannerInfo snapshot (GSI)
    print(info.system, info.department, info.channel, info.tgid, info.frequency_mhz)

    # Stream live status: callback on every poll.
    s.on_info = lambda i: print(i) if i.squelch_open else None
    s.stream(hz=5)                       # background; s.stop() to end
    ...
```

`ScannerInfo` normalises conventional and trunked modes, so `.channel`,
`.tgid`, and `.frequency_mhz` work either way. `info.tag()` gives a flat dict of
the fields worth attaching to a logged or transcribed row.

## Audio

```python
s.audio_url()      # 'rtsp://192.168.1.50/au:scanner.au'  (G.711 μ-law, 8 kHz mono)
```

```bash
ffmpeg -rtsp_transport udp -i rtsp://192.168.1.50/au:scanner.au -ar 16000 -ac 1 out.wav
```

The SDS200's RTSP server can freeze under long runs; for always-on capture,
tap the **Rec-Out** jack into a USB audio ADC instead. See
[`docs/PROTOCOL.md`](docs/PROTOCOL.md).

## Examples

- [`examples/monitor_cli.py`](examples/monitor_cli.py) — print every active call
  as the scanner tunes to it.
- [`examples/record_with_metadata.py`](examples/record_with_metadata.py) —
  record audio (ffmpeg) while logging synchronised `ScannerInfo` metadata to
  JSONL, the join a transcription pipeline builds on.

## Install

```bash
pip install -e .
```

Requires Python ≥ 3.9. Tests (`python -m pytest`) are offline — they parse the
documented XML samples and need no hardware.

## Protocol

See [`docs/PROTOCOL.md`](docs/PROTOCOL.md) for the command grammar, the
`<ScannerInfo>` element/attribute map, the RTSP details, and the audio/metadata
time-alignment notes.

## License

MIT
