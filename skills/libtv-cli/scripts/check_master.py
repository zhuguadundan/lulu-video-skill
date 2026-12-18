"""Read-only checks for Lulu's portrait 25 fps MP4 masters. Requires FFmpeg and FFprobe."""
import json
import subprocess
import sys
from pathlib import Path
from collections import Counter

if len(sys.argv) != 2 or not Path(sys.argv[1]).is_file():
    sys.exit("Usage: python check_master.py MASTER.mp4")
path = str(Path(sys.argv[1]).resolve())
errors = []


def probe(fields, stream=None):
    cmd = ["ffprobe", "-v", "error", "-show_entries", fields, "-of", "json"]
    if stream:
        cmd += ["-select_streams", stream]
    return json.loads(subprocess.check_output(cmd + [path]))


streams = probe("stream=codec_type,codec_name,start_time,duration,sample_rate,channels,nb_frames,color_space,color_transfer,color_primaries")["streams"]
v, a = [next((s for s in streams if s["codec_type"] == k), None) for k in ("video", "audio")]
if not v or not a:
    sys.exit("FAIL: missing video or audio")
print(v, a)
if len(streams) != 2:
    errors.append("expected one video and one dialogue stream")
if any(v.get(k) != "bt709" for k in ("color_space", "color_transfer", "color_primaries")):
    errors.append("expected BT.709 matrix, transfer and primaries")
if (v["codec_name"], a["codec_name"], a["sample_rate"], a["channels"]) != ("h264", "aac", "48000", 2):
    errors.append("expected H264/AAC, 48 kHz stereo")
starts = [float(s["start_time"]) for s in (v, a)]
ends = [t + float(s["duration"]) for t, s in zip(starts, (v, a))]
if max(map(abs, starts)) > .04 or any(abs(x - y) > .040001 for x, y in (starts, ends)):
    errors.append("A/V start or end differs by more than one frame")

frames = probe("frame=width,height,pix_fmt,sample_aspect_ratio,pts_time", "v:0")["frames"]
formats = Counter((f["width"], f["height"], f["pix_fmt"], f.get("sample_aspect_ratio")) for f in frames)
print("Decoded formats and frame counts:", formats)
if len(formats) != 1 or any((w, h) not in ((1080, 1920), (2160, 3840)) or fmt != "yuv420p" or sar != "1:1"
                            for w, h, fmt, sar in formats):
    errors.append("mixed or unexpected picture format")
if len(frames) != int(v["nb_frames"]) or abs(len(frames) / 25 - float(v["duration"])) > .001:
    errors.append("decoded frame count disagrees with header or 25 fps duration")
for i, f in enumerate(frames):
    if abs(float(f["pts_time"]) - i / 25) > .001:
        errors.append(f"picture PTS drift at frame {i}")
        break

for track, step in (("v:0", .04), ("a:0", 1024 / 48000)):
    packets = probe("packet=pts_time,dts_time", track)["packets"]
    for key in ("dts_time", "pts_time"):
        times = [float(p[key]) for p in packets]
        if key == "pts_time":
            times.sort()  # H.264 B frames arrive in decode order.
        gaps = [round(t, 3) for t, u in zip(times, times[1:]) if abs(u - t - step) > .0001]
        if gaps:
            errors.append(f"{track} {key}: {len(gaps)} uneven steps near {gaps[:6]} s")

raw = subprocess.check_output(["ffmpeg", "-v", "error", "-xerror", "-i", path,
    "-map", "0:v:0", "-vf", "scale=36:64:flags=area,format=gray", "-fps_mode", "passthrough",
    "-f", "rawvideo", "-", "-map", "0:a:0", "-f", "null", "-"])
size = 36 * 64
if len(raw) != size * len(frames):
    errors.append("second decode returned a different frame count")
light = [sum(raw[i:i+size]) / size for i in range(0, len(raw), size)]
dark = [i / 25 for i, x in enumerate(light) if x < 35 or x > 225]
flashes = [i / 25 for i in range(1, len(light)-1) if abs(light[i-1] - light[i+1]) < 8
           and abs(light[i] - (light[i-1] + light[i+1]) / 2) > 25]
print("REVIEW extreme brightness (s):", dark, "single-frame jumps (s):", flashes)
if errors:
    sys.exit("FAIL: " + " | ".join(errors))
print("PASS structural checks:", len(frames), "frames.", "Review flagged frames." if dark or flashes else "")
