"""Offline fixtures shared by the two unittest discovery commands."""
import json
import math
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
import wave


ROOT = Path(__file__).resolve().parents[1]
LIB = ROOT / "skills/lulu-video"
COLOR = "setparams=range=tv:color_primaries=bt709:color_trc=bt709:colorspace=bt709"


def ffmpeg(*args):
    return subprocess.check_output(["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-n", *args])


def streams(path):
    return json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-count_frames", "-show_streams", "-of", "json", path
    ]))["streams"]


def clip(path, color, frames, *, size="270x480", tagged=True, tone=False):
    duration = frames / 25
    audio = "sine=f=3000:r=48000" if tone else "anullsrc=r=48000:cl=stereo"
    ffmpeg("-f", "lavfi", "-i", f"color=c={color}:s={size}:r=25:d={duration}",
           "-f", "lavfi", "-i", f"{audio}:d={duration}", "-ac", "2",
           "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac",
           "-vf", COLOR if tagged else "setsar=0", path)


def voice(path, hz, samples, pause=range(0)):
    # Cosine starts nonzero, so the first audible sample is unambiguous.
    pcm = b"".join(struct.pack("<hh", x, x) for x in (
        0 if i in pause else round(8000 * math.cos(2 * math.pi * hz * i / 48000))
        for i in range(samples)))
    with wave.open(str(path), "wb") as wav:
        wav.setparams((2, 2, 48000, 0, "NONE", "PCM"))
        wav.writeframes(pcm)
    return pcm


class OfflineCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="lulu-m1-")
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name)

    def script(self, name, *args, stdin=None):
        path = LIB / "scripts" / name
        self.assertTrue(path.is_file(), f"未满足，缺少生产入口 {name}")
        return subprocess.run([sys.executable, "-B", "-X", "utf8", path, *args],
                              cwd=self.work, input=stdin, capture_output=True, encoding="utf-8")

    def render(self, shots, output, *args):
        timeline = self.work / "timeline.json"
        timeline.write_text(json.dumps(shots, ensure_ascii=False), encoding="utf-8")
        return self.script("render.py", timeline, output, *args)
