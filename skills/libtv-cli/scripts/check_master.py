"""Read-only checks for Lulu's portrait 25 fps MP4 masters. Requires FFmpeg and FFprobe."""
import json
import subprocess
import sys
import wave
from pathlib import Path
from collections import Counter

from check_dialogue import check as check_dialogue

if len(sys.argv) != 2 or not Path(sys.argv[1]).is_file():
    sys.exit("Usage: python check_master.py MASTER.mp4")
path = str(Path(sys.argv[1]).resolve())
errors = []


def probe(fields, stream=None):
    cmd = ["ffprobe", "-v", "error", "-show_entries", fields, "-of", "json"]
    if stream:
        cmd += ["-select_streams", stream]
    return json.loads(subprocess.check_output(cmd + [path]))


def frame_hashes(start=None):
    cmd = ["ffmpeg", "-nostdin", "-v", "error", "-xerror"]
    if start is not None:
        cmd += ["-ss", str(start / 25)]
    cmd += ["-i", path, "-map", "0:v:0", "-fps_mode", "passthrough"]
    if start is not None:
        cmd += ["-frames:v", "3"]
    data = subprocess.check_output(cmd + ["-f", "framemd5", "-"])
    return [row.split(b",")[-1].strip() for row in data.splitlines() if row and not row.startswith(b"#")]


def timecode(ms):
    return f"{ms//3600000:02}:{ms//60000%60:02}:{ms//1000%60:02},{ms%1000:03}"


def check_plan(folder, count):
    plan = json.loads((folder / "plan.json").read_text(encoding="utf-8"))
    cuts = set()
    captions = []
    shot_ids = set()
    line_ids = set()
    end = 0
    previous_overlap = 0
    previous_length = 0
    with wave.open(str(folder / "dialogue.wav"), "rb") as wav:
        if wav.getparams()[:4] != (2, 2, 48000, count * 1920):
            sys.exit("FAIL: dialogue format or duration")
        for shot in plan["shots"]:
            overlap = shot["overlapPrevF"]
            start = end - overlap
            if (shot["shotId"] in shot_ids or start != shot["startF"] or start < 0
                    or (overlap and (overlap >= previous_length or overlap + previous_overlap > previous_length))
                    or not 0 <= overlap < shot["frames"]):
                sys.exit("FAIL: invalid shot plan")
            previous_overlap, previous_length = overlap, shot["frames"]
            shot_ids.add(shot["shotId"])
            cuts.update((start, end))
            end = start + shot["frames"]
            for line in shot["lines"]:
                at = start * 1920 + line["offsetSamples"]
                length = line["samples"]
                if (line["lineId"] in line_ids or at < wav.tell() or length <= 0
                        or not start * 1920 <= at < end * 1920
                        or at + length > wav.getnframes()):
                    sys.exit("FAIL: dialogue order or range")
                line_ids.add(line["lineId"])
                if any(wav.readframes(at - wav.tell())) or len(wav.readframes(length)) != length * 4:
                    sys.exit("FAIL: non-silent gap or truncated dialogue")
                previous = 0
                text = ""
                origin = round(at / 48)
                for left, right, phrase in line["captions"]:
                    if not previous <= left < right <= round((at + length) / 48) - origin or not phrase.strip():
                        sys.exit("FAIL: caption order or range")
                    previous = right
                    text += phrase
                    interval = f"{timecode(origin+left)} --> {timecode(origin+right)}"
                    captions.append(f"{len(captions)+1}\n{interval}\n{phrase}")
                if not text or text != line["text"]:
                    sys.exit("FAIL: caption text")
        tail = wav.getnframes() - wav.tell()
        silence = wav.readframes(tail)
        if len(silence) != tail * 4 or any(silence):
            sys.exit("FAIL: dialogue tail")
    if end != count or plan["totalFrames"] != count:
        sys.exit("FAIL: planned frame count")
    actual = (folder / "dialogue.srt").read_text(encoding="utf-8-sig")
    if actual.rstrip("\n") != "\n\n".join(captions):
        sys.exit("FAIL: caption mismatch")
    check_dialogue(path, folder / "dialogue.wav")
    print("PASS content checks: planned duration, subtitles, silent gaps and decoded dialogue")
    return cuts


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

folder = Path(path).parent
points = {0, len(frames) // 2, len(frames) - 1}
try:
    if (folder / "plan.json").is_file():
        points.update(check_plan(folder, len(frames)))
    else:
        print("UNCHECKED no plan.json: planned duration, cuts, captions and dialogue")
    sequential = frame_hashes()
    if len(sequential) != len(frames):
        sys.exit("FAIL: frame hash count")
    for index in sorted(points):
        start = max(0, index - 1)
        if frame_hashes(start) != sequential[start:start+3]:
            sys.exit(f"FAIL: seek mismatch near frame {index}")
    print("PASS sequential vs seek at frames:", sorted(points))
except (OSError, ValueError, KeyError, TypeError, AttributeError, EOFError, wave.Error, subprocess.CalledProcessError):
    sys.exit("FAIL: invalid plan, unreadable sidecar or decode failure")
print("UNCHECKED manual review: acting, continuity, speech, lip sync, subtitle display and REVIEW frames")
