"""Render a local shot array or project.json with shots, shotId, overlapPrevF and line atF."""
import argparse
import json
import math
from pathlib import Path
import re
import subprocess
import wave

RATE = 48000
STEP = RATE // 25
FF = ["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-n"]


def stamp(ms):
    seconds, ms = divmod(ms, 1000)
    minutes, sec = divmod(seconds, 60)
    return f"{minutes // 60:02}:{minutes % 60:02}:{sec:02},{ms:03}"


def field(item, key, alias, default=None):
    if key in item and alias in item:
        raise SystemExit("AMBIGUOUS_FIELD")
    return item.get(key, item.get(alias, default))


def local_file(base, name, code):
    if not isinstance(name, str) or not (base / name).is_file():
        raise SystemExit(code)
    return base / name


def probe(path):
    data = subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0",
        "-show_entries", "stream=color_space,color_transfer,color_primaries,nb_frames",
        "-of", "json", path], stderr=subprocess.DEVNULL)
    streams = json.loads(data)["streams"]
    if not streams:
        raise SystemExit("MISSING_VIDEO")
    return streams[0]


def trim_filter(first, count):
    return f"setpts=PTS-STARTPTS,fps=25,trim=start_frame={first}:end_frame={first+count}"


def timeline(data, base):
    project = isinstance(data, dict)
    shots = data["shots"] if project else data
    if not isinstance(shots, list) or not shots:
        raise SystemExit("EMPTY_TIMELINE")
    if project and data.get("fps", 25) != 25:
        raise SystemExit("INVALID_FPS")
    legacy = not project and all(
        not {"shotId", "overlapFrames", "overlapPrevF", "reference"}.intersection(s)
        and all(not {"lineId", "captions", "atF"}.intersection(line) for line in s["lines"])
        for s in shots)
    plan = []
    seen = set()
    sources = set()
    references = set()
    total = 0
    for shot in shots:
        name = field(shot, "shotId", "id")
        if not isinstance(name, str) or not re.fullmatch(r"S[0-9]+-[0-9]+", name):
            raise SystemExit("INVALID_SHOT_ID")
        if name in seen:
            raise SystemExit("DUPLICATE_SHOT_ID")
        seen.add(name)
        first, count = shot["first"], shot["frames"]
        overlap = field(shot, "overlapPrevF", "overlapFrames", 0)
        if type(first) is not int or first < 0 or type(count) is not int or count < 1:
            raise SystemExit("SHOT_RANGE")
        if type(overlap) is not int or overlap < 0 or overlap >= count or (overlap and (
                not plan or overlap >= plan[-1]["frames"] or
                overlap + plan[-1]["overlapPrevF"] > plan[-1]["frames"])):
            raise SystemExit("OVERLAP_RANGE")
        if not legacy:
            reference = local_file(base, shot.get("reference"), "MISSING_REFERENCE")
            if reference not in references:
                image = subprocess.check_output(FF + ["-i", reference, "-map", "0:v:0", "-frames:v", "1",
                    "-vf", "scale=2:2,format=gray", "-f", "rawvideo", "-"], stderr=subprocess.DEVNULL)
                if not image:
                    raise SystemExit("MISSING_REFERENCE")
                references.add(reference)
        video = local_file(base, shot.get("video"), "MISSING_VIDEO")
        if video not in sources:
            stream = probe(video)
            if any(stream.get(k) != "bt709" for k in ("color_space", "color_transfer", "color_primaries")):
                raise SystemExit("SOURCE_COLOR")
            sources.add(video)
        start = total - overlap
        given = shot.get("startF", start)
        if type(given) is not int or given != start:
            raise SystemExit("SHOT_ORDER")
        if not isinstance(shot["lines"], list):
            raise SystemExit("INVALID_TIMELINE")
        # Verify the actual 25 fps range before allocating audio. A transition can hide
        # missing source frames even if the final MP4 has the expected duration.
        pixels = subprocess.check_output(FF + ["-i", video, "-map", "0:v:0", "-an",
            "-vf", trim_filter(first, count) + ",scale=2:2,format=gray", "-fps_mode", "passthrough",
            "-f", "rawvideo", "-"], stderr=subprocess.DEVNULL)
        if len(pixels) != count * 4:
            raise SystemExit("SHOT_RANGE")
        plan.append(dict(shotId=name, frames=count, first=first, startF=start,
                         overlapPrevF=overlap, lines=[]))
        total = start + count
    if project:
        given = data.get("totalFrames", total)
        if type(given) is not int or given != total:
            raise SystemExit("FRAME_COUNT")
    return shots, plan, total, legacy


def captions(line, start, stop):
    duration = round(stop / 48) - round(start / 48)
    cues = line.get("captions", [[0, duration, line["text"]]])
    if not isinstance(cues, list) or not cues:
        raise SystemExit("CAPTION_RANGE")
    previous = 0
    for begin, end, text in cues:
        if (type(begin) is not int or type(end) is not int or not 0 <= begin < end
                or end > duration or ("captions" in line and end * 48 > stop - start)):
            raise SystemExit("CAPTION_RANGE")
        if begin < previous:
            raise SystemExit("CAPTION_ORDER")
        if not isinstance(text, str) or not text.strip() or "\n\n" in text or "\r" in text:
            raise SystemExit("CAPTION_TEXT")
        previous = end
    if "".join(text for _, _, text in cues) != line["text"]:
        raise SystemExit("CAPTION_TEXT")
    return cues


def dialogue(shots, plan, total, legacy, base, out, shift):
    subtitles = []
    seen = set()
    with wave.open(str(out / "dialogue.wav"), "wb") as track:
        track.setparams((2, 2, RATE, 0, "NONE", "PCM"))
        for shot, segment in zip(shots, plan):
            name = segment["shotId"]
            for i, line in enumerate(shot["lines"], 1):
                identity = f"{name}-{i:02}" if legacy else line.get("lineId")
                if not isinstance(identity, str) or not identity.strip():
                    raise SystemExit("INVALID_LINE_ID")
                if identity in seen:
                    raise SystemExit("DUPLICATE_LINE_ID")
                seen.add(identity)
                wav = local_file(base, line.get("wav", f"{name}-{i:02}.wav"), "MISSING_WAV")
                if "atF" in line:
                    if type(line["atF"]) is not int or "at" in line:
                        raise SystemExit("LINE_RANGE")
                    offset = line["atF"] * STEP
                else:
                    at = line.get("at")
                    if type(at) not in (float, int) or not math.isfinite(at) or at < 0:
                        raise SystemExit("LINE_RANGE")
                    offset = round(at * RATE)
                if not 0 <= offset < segment["frames"] * STEP:
                    raise SystemExit("LINE_RANGE")
                if shift and identity == shift[0]:
                    offset += int(shift[1]) * STEP
                    if not 0 <= offset < segment["frames"] * STEP:
                        raise SystemExit("LINE_RANGE")
                start = segment["startF"] * STEP + offset
                audio = subprocess.check_output(FF + ["-i", wav, "-map", "0:a:0",
                    "-ar", str(RATE), "-ac", "2", "-f", "s16le", "-"], stderr=subprocess.DEVNULL)
                samples = len(audio) // 4
                stop = start + samples
                if legacy and (not samples or start < track.tell() or stop > (segment["startF"] + segment["frames"]) * STEP):
                    raise SystemExit(f"{wav.name} 空音频、对白重叠或超出镜头，请核对实测时间")
                if not samples or start < 0 or stop > total * STEP:
                    raise SystemExit("LINE_RANGE")
                if start < track.tell():
                    raise SystemExit("LINE_COLLISION")
                cues = captions(line, start, stop)
                print(wav.name, line["role"], stamp(round(start / 48)), stamp(round(stop / 48)))
                track.writeframesraw(bytes((start - track.tell()) * 4))
                track.writeframesraw(audio)
                segment["lines"].append(dict(lineId=identity, role=line["role"], offsetSamples=offset, samples=samples,
                                             text=line["text"], captions=cues))
                for begin, end, text in cues:
                    origin = round(start / 48)
                    subtitles.append(f"{len(subtitles)+1}\n{stamp(origin+begin)} --> {stamp(origin+end)}\n{text}\n\n")
        if shift and shift[0] not in seen:
            raise SystemExit("UNKNOWN_LINE_ID")
        track.writeframesraw(bytes((total * STEP - track.tell()) * 4))
    (out / "dialogue.srt").write_text("".join(subtitles), encoding="utf-8")


def render(shots, plan, total, base, out, mode):
    # Only video pads enter the picture graph. Reset the concat time base before each xfade.
    inputs = []
    graph = []
    for i, (shot, segment) in enumerate(zip(shots, plan)):
        video = base / shot["video"]
        inputs += ["-i", video]
        trim = trim_filter(segment["first"], segment["frames"])
        graph.append(f"[{i}:v:0]{trim},settb=1/25,setpts=N,"
                     "scale=1080:1920:force_original_aspect_ratio=decrease:force_divisible_by=2:"
                     "reset_sar=1:out_color_matrix=bt709:out_range=tv,pad=1080:1920:(ow-iw)/2:(oh-ih)/2,"
                     f"setsar=1[v{i}]")
        if i:
            overlap = segment["overlapPrevF"]
            join = (f"xfade=duration={overlap/25}:offset={segment['startF']/25}" if overlap
                    else "concat=n=2:v=1:a=0")
            graph.append(f"{last}[v{i}]{join},settb=1/25,setpts=N[j{i}]")
        last = f"[j{i}]" if i else "[v0]"
    graph.append(last + "format=yuv420p,setsar=1,"
                 "setparams=range=tv:color_primaries=bt709:color_trc=bt709:colorspace=bt709[picture]")
    partial = out / "partial.mp4"
    subprocess.run(FF + inputs + ["-i", out / "dialogue.wav", "-filter_complex", ";".join(graph),
        "-map", "[picture]", "-map", f"{len(shots)}:a:0", "-r", "25", "-fps_mode", "cfr",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-color_primaries", "bt709", "-color_trc", "bt709",
        "-colorspace", "bt709", "-c:a", "aac", "-ar", "48000", "-ac", "2",
        "-metadata", f"mode={mode}", "-movflags", "+faststart+use_metadata_tags",
        partial], check=True, stderr=subprocess.DEVNULL)
    if int(probe(partial)["nb_frames"]) != total:
        raise SystemExit("FRAME_COUNT")
    partial.rename(out / "master.mp4")


def preview(out, mode):
    if not (out / "dialogue.srt").stat().st_size:
        raise SystemExit("NO_CAPTIONS")
    # A fixed relative filename avoids filter escaping for Windows drives and spaces.
    subprocess.run(FF + ["-i", "master.mp4", "-vf", "subtitles=dialogue.srt",
        "-c:v", "libx264", "-c:a", "copy", "-metadata", f"mode={mode}",
        "-movflags", "+faststart+use_metadata_tags", "partial.mp4"], cwd=out, check=True)
    (out / "partial.mp4").rename(out / "preview-subtitled.mp4")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("timeline", type=Path)
    parser.add_argument("output", type=Path, help="new directory")
    parser.add_argument("--shift-frames", nargs=2, metavar=("LINE_ID", "FRAMES"))
    parser.add_argument("--preview-subtitled", action="store_true", help="also burn SRT into a review copy")
    args = parser.parse_args()
    try:
        base = args.timeline.resolve().parent
        data = json.loads(args.timeline.read_text(encoding="utf-8-sig"))
        mode = data.get("mode", "rehearsal") if isinstance(data, dict) else "rehearsal"
        if mode not in ("rehearsal", "production"):
            raise SystemExit("INVALID_MODE")
        shots, plan, total, legacy = timeline(data, base)
        args.output.mkdir()
        dialogue(shots, plan, total, legacy, base, args.output, args.shift_frames)
        (args.output / "plan.json").write_text(json.dumps({"mode": mode, "shots": plan, "totalFrames": total},
            ensure_ascii=False, indent=2), encoding="utf-8")
        print("mode", mode)
        render(shots, plan, total, base, args.output, mode)
        if args.preview_subtitled:
            preview(args.output, mode)
    except subprocess.CalledProcessError:
        raise SystemExit("MEDIA_ERROR")
    except (KeyError, TypeError, ValueError, AttributeError, OverflowError):
        raise SystemExit("INVALID_TIMELINE")
    except OSError as exc:
        raise SystemExit(str(exc))
