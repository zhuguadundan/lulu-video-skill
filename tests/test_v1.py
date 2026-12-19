"""Frozen v1: real local render, independent probe, release gate and privacy scan."""
import json
import re
import subprocess
import unittest

from offline import LIB, ROOT, OfflineCase, clip, streams, voice


class Baseline(OfflineCase):
    def two_shots(self):
        project = json.loads((LIB / "examples/cookie.json").read_text(encoding="utf-8"))
        # Project the new example onto the frozen v1 array interface.
        shots = [dict(id=s["shotId"], video=s["video"], first=s["first"], frames=s["frames"],
                      lines=[dict(at=line["atF"] / 25, role=line["role"], text=line["text"])
                             for line in s["lines"]]) for s in project["shots"]]
        for shot, gray, frames, hz in zip(shots, ("0x555555", "0xaaaaaa"), (75, 80), (400, 800)):
            clip(self.work / shot["video"], gray, frames)
            voice(self.work / f"{shot['id']}-01.wav", hz, 48000)
        return shots

    def test_release(self):
        out = self.work / "ok"
        result = self.render(self.two_shots(), out)
        self.assertEqual(result.returncode, 0, result.stderr)
        master = out / "master.mp4"
        video, audio = sorted(streams(master), key=lambda s: s["codec_type"], reverse=True)
        self.assertEqual([video[k] for k in (
            "codec_type", "codec_name", "width", "height", "pix_fmt", "sample_aspect_ratio",
            "color_space", "color_transfer", "color_primaries", "avg_frame_rate", "r_frame_rate",
            "nb_read_frames", "nb_frames", "duration")],
            ["video", "h264", 1080, 1920, "yuv420p", "1:1", "bt709", "bt709", "bt709",
             "25/1", "25/1", "150", "150", "6.000000"])
        self.assertEqual([audio[k] for k in ("codec_type", "codec_name", "sample_rate", "channels")],
                         ["audio", "aac", "48000", 2])
        checked = self.script("check_master.py", master)
        self.assertEqual(checked.returncode, 0, checked.stderr)
        self.assertIn("PASS structural checks: 150 frames.", checked.stdout)

    def reject_picture(self, size, tagged, reason):
        path = self.work / "reject.mp4"
        clip(path, "gray", 10, size=size, tagged=tagged)
        video = next(s for s in streams(path) if s["codec_type"] == "video")
        self.assertEqual(f"{video['width']}x{video['height']}", size)
        self.assertEqual(video.get("sample_aspect_ratio"), "1:1" if tagged else None)
        for key in ("color_space", "color_transfer", "color_primaries"):
            self.assertEqual(video.get(key), "bt709" if tagged else None)
        checked = self.script("check_master.py", path)
        self.assertEqual(checked.returncode, 1)
        self.assertEqual(checked.stderr.strip(), "FAIL: " + reason)

    def test_missing_bt709_and_sar(self):
        self.reject_picture("1080x1920", False,
                            "expected BT.709 matrix, transfer and primaries | mixed or unexpected picture format")

    def test_work_copy(self):
        self.reject_picture("540x960", True, "mixed or unexpected picture format")

    def test_overrun(self):
        shots = self.two_shots()
        shots[1]["lines"][0]["at"] = 2.04
        out = self.work / "overrun"
        result = self.render(shots, out)
        self.assertEqual(result.returncode, 1)
        self.assertIn("S01-02-01.wav 空音频、对白重叠或超出镜头", result.stderr)
        self.assertFalse((out / "master.mp4").exists())


class PublicFiles(unittest.TestCase):
    def test_no_private_material(self):
        # Git selects files without descending into ignored local media. Never echo matches.
        names = subprocess.check_output(["git", "ls-files", "-z", "--cached", "--others",
                                         "--exclude-standard"], cwd=ROOT).decode().split("\0")
        deleted = subprocess.check_output(["git", "ls-files", "-z", "--deleted"],
                                          cwd=ROOT).decode().split("\0")
        names = [name for name in names if name not in deleted]
        patterns = {
            "QQ 邮箱": r"[\w.+-]+@(?:vip\.)?qq\.com",
            "本机路径": r"(?<![a-z])[a-z]:[\\/]|/(?:Users|home|mnt)/|(?:音频|图片|视频)素材[\\/][\w.-]",
            "凭据": r"-----BEGIN [A-Z ]*PRIVATE KEY-----|\b(?:sk-|gh[pousr]_|github_pat_|AKIA)[\w-]{12,}"
                    r"""|(?:api[_-]?key|secret|password|token|密钥)["']?\s*[:=]\s*["']?[\w./+=-]{8,}"""
                    r"|\bBearer\s+[\w.-]{12,}",
            "非示例 WAV": r"(?<![\w.}-])(?!(?:S\d+-\d+-\d+|dialogue|原句|新版|镜号-两位句序)\.wav\b)[\w.-]+\.wav\b",
        }
        self.assertIn("README.md", names)
        for index, name in enumerate(filter(None, names), 1):
            path = ROOT / name
            self.assertFalse(path.is_symlink() or path.suffix.lower() in {".wav", ".pem", ".key"},
                             f"公开文件 #{index} 含私有文件或链接")
            content = name + "\n" + path.read_bytes().decode("utf-8", errors="replace")
            for label, pattern in patterns.items():
                if re.search(pattern, content, re.I):
                    self.fail(f"公开文件 #{index} 命中{label}，请在本地核查")
