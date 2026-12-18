"""Assemble a 25 fps timeline with dialogue only. Requires FFmpeg with libx264."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import wave

RATE = 48000
STEP = RATE // 25
FRAME_BYTES = 1080 * 1920 * 3 // 2
FF = ["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-n"]


def stamp(samples):
    seconds, ms = divmod(round(samples * 1000 / RATE), 1000)
    minutes, sec = divmod(seconds, 60)
    return f"{minutes // 60:02}:{minutes % 60:02}:{sec:02},{ms:03}"


def dialogue(shots, base, out):
    position = 0
    subtitles = []
    seen = set()
    with wave.open(str(out / "dialogue.wav"), "wb") as track:
        track.setparams((2, 2, RATE, 0, "NONE", "PCM"))
        for shot in shots:
            name = shot["id"]
            if not re.fullmatch(r"S[0-9]+-[0-9]+", name) or name in seen:
                raise SystemExit(f"镜号无效或重复 {name}")
            seen.add(name)
            if not all(type(shot[k]) is int for k in ("first", "frames")) or shot["first"] < 0 or shot["frames"] < 1:
                raise SystemExit(f"{name} 检查起始帧和帧数")
            if not (base / shot["video"]).is_file():
                raise SystemExit(f"{name} 缺少本地画面 {shot['video']}")
            end = position + shot["frames"] * STEP
            for i, line in enumerate(shot["lines"], 1):
                wav = base / f"{name}-{i:02}.wav"
                if not wav.is_file():
                    raise SystemExit(f"缺少独立对白 {wav.name}")
                start = position + round(line["at"] * RATE)
                audio = subprocess.check_output(FF + ["-i", str(wav), "-map", "0:a:0",
                    "-ar", str(RATE), "-ac", "2", "-f", "s16le", "-"])
                stop = start + len(audio) // 4
                print(wav.name, line["role"], stamp(start), stamp(stop))
                if not audio or start < track.tell() or stop > end:
                    raise SystemExit(f"{wav.name} 空音频、对白重叠或超出镜头，请核对实测时间")
                track.writeframesraw(bytes((start - track.tell()) * 4))
                track.writeframesraw(audio)
                subtitles.append(f"{len(subtitles)+1}\n{stamp(start)} --> {stamp(stop)}\n{line['text']}\n\n")
            track.writeframesraw(bytes((end - track.tell()) * 4))
            position = end
    (out / "dialogue.srt").write_text("".join(subtitles), encoding="utf-8")


def render(shots, base, out):
    # Stream each decoded shot into one continuous encoder. No source audio enters it.
    cmd = FF + ["-f", "rawvideo", "-pix_fmt", "yuv420p", "-s", "1080x1920", "-framerate", "25",
                "-i", "-", "-i", str(out / "dialogue.wav"), "-map", "0:v:0", "-map", "1:a:0",
                "-c:v", "libx264", "-pix_fmt", "yuv420p", "-vf",
                "setsar=1,setparams=range=tv:color_primaries=bt709:color_trc=bt709:colorspace=bt709",
                "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
                "-c:a", "aac", "-ar", "48000", "-ac", "2", "-movflags", "+faststart", str(out / "partial.mp4")]
    with subprocess.Popen(cmd, stdin=subprocess.PIPE) as encoder:
        for shot in shots:
            first, count = shot["first"], shot["frames"]
            filters = ("setpts=PTS-STARTPTS,fps=25,"
                       f"trim=start_frame={first}:end_frame={first+count},setpts=PTS-STARTPTS,"
                       "scale=1080:1920:force_original_aspect_ratio=decrease:force_divisible_by=2:"
                       "reset_sar=1:out_color_matrix=bt709:out_range=tv,pad=1080:1920:(ow-iw)/2:(oh-ih)/2")
            decode = FF + ["-i", str(base / shot["video"]), "-map", "0:v:0", "-an", "-vf", filters,
                           "-pix_fmt", "yuv420p", "-fps_mode", "passthrough", "-f", "rawvideo", "-"]
            with subprocess.Popen(decode, stdout=subprocess.PIPE) as source:
                for _ in range(count):
                    frame = source.stdout.read(FRAME_BYTES)
                    if len(frame) != FRAME_BYTES:
                        raise SystemExit(f"{shot['id']} 画面不足或解码失败，检查裁切范围")
                    encoder.stdin.write(frame)
                if source.wait():
                    raise SystemExit(f"{shot['id']} 解码失败")
    if encoder.returncode:
        raise SystemExit("编码失败")
    (out / "partial.mp4").rename(out / "master.mp4")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("timeline", type=Path)
    parser.add_argument("output", type=Path, help="new directory")
    args = parser.parse_args()
    shots = json.loads(args.timeline.read_text(encoding="utf-8-sig"))
    if not shots:
        parser.error("分镜为空")
    args.output.mkdir()
    base = args.timeline.resolve().parent
    dialogue(shots, base, args.output)
    render(shots, base, args.output)
