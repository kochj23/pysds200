#!/usr/bin/env python3
"""Record the scanner's audio while logging synchronised call metadata.

    python examples/record_with_metadata.py 192.168.1.50 ./out

Writes ``out/audio.wav`` (via ffmpeg, from the RTSP stream) and, alongside it,
``out/meta.jsonl`` -- one timestamped ``ScannerInfo.tag()`` per polled snapshot.
A downstream pipeline (VAD -> speech-to-text) can then join a transcribed
segment to whichever metadata row was current at that wall-clock time.

This is the join pattern a transcription pipeline builds on; the VAD and
speech-to-text themselves are intentionally left to the consumer. Requires
``ffmpeg`` on PATH for the audio half (the metadata half needs nothing).

NOTE: the SDS200's RTSP server is known to freeze occasionally; a production
capture should watch for RTP starvation and restart ffmpeg, or tap the Rec-Out
jack into a USB ADC instead. See docs/PROTOCOL.md.
"""

import json
import os
import subprocess
import sys
import time

from pysds200 import Scanner


def main() -> int:
    host = sys.argv[1] if len(sys.argv) > 1 else Scanner().host
    outdir = sys.argv[2] if len(sys.argv) > 2 else "."
    os.makedirs(outdir, exist_ok=True)

    s = Scanner(host).connect()
    print(f"connected to {s.model()} at {host}", flush=True)

    meta_path = os.path.join(outdir, "meta.jsonl")
    meta_file = open(meta_path, "a", encoding="utf-8")

    def on_info(info):
        row = {"ts": time.time(), **info.tag()}
        meta_file.write(json.dumps(row) + "\n")
        meta_file.flush()

    s.on_info = on_info
    s.stream(hz=5)  # background metadata logger

    # Audio half: pull the RTSP stream to a wav via ffmpeg.
    wav = os.path.join(outdir, "audio.wav")
    cmd = [
        "ffmpeg", "-nostdin", "-loglevel", "warning",
        "-rtsp_transport", "udp", "-i", s.audio_url(),
        "-ar", "16000", "-ac", "1", "-y", wav,
    ]
    print("recording audio ->", wav, "(Ctrl-C to stop)", flush=True)
    print("metadata ->", meta_path, flush=True)
    try:
        subprocess.run(cmd, check=False)
    except FileNotFoundError:
        print("ffmpeg not found; logging metadata only. Ctrl-C to stop.", flush=True)
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            pass
    except KeyboardInterrupt:
        pass
    finally:
        s.close()
        meta_file.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
