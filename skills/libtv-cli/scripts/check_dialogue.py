"""Verify that the decoded AAC is exactly the local FFmpeg encode of the isolated mix."""
from pathlib import Path
import subprocess
import sys
import tempfile
import wave


FF = ["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-n"]


def pcm_hash(path):
    # Include both channels, every pause, and the encoder's final padded block.
    return subprocess.check_output(FF + ["-i", path, "-map", "0:a:0", "-c:a", "pcm_s16le",
        "-f", "hash", "-hash", "sha256", "-"], stderr=subprocess.DEVNULL)


def check(master, reference):
    with wave.open(str(reference), "rb") as wav:
        if wav.getparams()[:3] != (2, 2, 48000) or not wav.getnframes():
            raise SystemExit("INVALID_DIALOGUE")
    # The release encoder is deterministic. Compare decoded audio, not container bytes
    # or raw PCM against lossy AAC. A different encoder also requires review.
    with tempfile.TemporaryDirectory() as folder:
        clean = Path(folder) / "control.m4a"
        subprocess.run(FF + ["-i", reference, "-map", "0:a:0", "-c:a", "aac", "-ar", "48000",
            "-ac", "2", clean], check=True, stderr=subprocess.DEVNULL)
        if pcm_hash(master) != pcm_hash(clean):
            raise SystemExit("SOURCE_AUDIO")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("Usage: python check_dialogue.py MASTER.mp4 dialogue.wav")
    try:
        check(*sys.argv[1:])
    except (OSError, EOFError, wave.Error, subprocess.CalledProcessError):
        sys.exit("MEDIA_ERROR")
    print("PASS decoded dialogue including silence")
