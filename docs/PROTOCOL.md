# SDS-series remote command protocol — implementation notes

These are the interface facts `pysds200` is built from, taken from Uniden's
published *SDS Series Remote Command Specification* and corroborated by
on-the-wire behaviour. This is a clean-room summary, not a copy of the spec.

## Transport

- **Network (SDS200):** the scanner listens for commands on **UDP port 50536**.
  Put the scanner on Ethernet with a static IP and send datagrams there.
- **Serial (SDS100):** the same command set is exposed over the USB CDC serial
  port (the SDS100 has no Ethernet). `pysds200` currently implements the UDP
  transport; the command/response grammar is identical if you wire up serial.

## Command grammar

- A command is an ASCII line: `CMD[,arg1[,arg2...]]` terminated by `\r` (CR).
- The reply is a line in the same shape, also `\r`-terminated:
  - `CMD,<value...>` — success with data (e.g. `MDL,SDS200`)
  - `CMD,OK` — success, no data
  - `CMD,NG` — "no good": the command is invalid **in the current scanner
    state** (raised as `ScannerError`)
  - `CMD,ERR,<code>` — error with a 4-digit code (raised as `ScannerError`):
    `0001` file access, `0002` low battery, `0003` session over limit,
    `0004` RTC lost.

Commands implemented here: `MDL` (model), `VER` (firmware), `GSI` (get status),
plus the raw `Scanner.command()` for anything else in the spec (`STS`, `GLT`,
`KEY`, `VOL`, `SQL`, …).

## Status: `GSI` and `PSI`

Both return the **same** `<ScannerInfo>` XML document; `GSI` is
request/response, `PSI` asks the scanner to **push** the document periodically
(interval is a command parameter).

`pysds200` drives status by **polling `GSI`** (`Scanner.stream(hz=…)`) rather
than `PSI`, because polling is the firmware-guaranteed path and its cadence is
fully under our control. `PSI` push is reachable via `Scanner.command("PSI", …)`
if you want to experiment; the guaranteed minimum push interval is **not
documented**, so validate it against your own fast-cycling trunked traffic
before relying on it.

### `<ScannerInfo>` shape

The document varies by radio mode. Common elements:

- `ScannerInfo@Mode`, `@V_Screen` — e.g. `Mode="Trunk Scan Hold"`.
- `<System Name Index SystemType Hold>`
- `<Department Name Index Hold>`
- Conventional mode: `<ConvFrequency Name Freq Mod SvcType>` (`Freq` is a
  unit-suffixed string like `" 154.4150MHz"`).
- Trunked mode: `<Site Name>`, `<TGID Name TGID Mod SvcType>` (`TGID` is
  `"TGID:16"`), `<SiteFrequency Freq>`.
- `<Property VOL SQL Sig Rec P25Status Rssi Mute …>` — live meters. `Sig` is the
  0–5 signal-bar meter; treat `Sig > 0` as "audio present".

`ScannerInfo` normalises conventional vs trunked so `.channel`, `.tgid` and
`.frequency_mhz` work in both modes. `.tag()` returns a flat dict of the fields
worth attaching to a logged/transcribed row.

> **Gate on `Sig`, not on element presence.** The scanner's Delay/Hold keeps a
> department/TGID *displayed* after the carrier drops, so metadata can be
> present with no audio. Use `.squelch_open` (Sig > 0) to detect real activity.

## Audio (RTSP)

The scanner serves live receiver audio over standard **RTSP** (TCP 554, media
over RTP/UDP) at:

```
rtsp://<ip>/au:scanner.au
```

Codec is **G.711 μ-law, 8 kHz mono** (`Scanner.audio_url()` returns the URL).
Any RTSP client works, e.g.:

```
ffmpeg -rtsp_transport udp -i rtsp://<ip>/au:scanner.au -ar 16000 -ac 1 out.wav
```

Caveat: the SDS200 RTSP server is known to freeze after a while and need a
power-cycle. For an always-on capture, either watchdog the RTP stream and
restart the client, or tap the **Rec-Out** 3.5 mm jack (fixed line level) into a
USB audio ADC and capture that instead — analog never wedges and captures at a
higher sample rate.

## Time alignment

Audio and metadata are two streams. Timestamp both off one clock and sample the
"current" metadata at the moment a transmission's audio begins (the VAD rising
edge) — that's the robust join. On very short back-to-back calls on different
talkgroups, tags can slip by one; mitigate with a fast poll and by keying on
`Sig`/`Rec` transitions.
