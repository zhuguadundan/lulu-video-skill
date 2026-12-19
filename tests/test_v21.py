"""v2.1 offline workflow, desktop speech and review copies."""
from array import array
import json
import os
import subprocess
import wave

from offline import LIB, ROOT, OfflineCase, clip, ffmpeg, voice


class Workflow(OfflineCase):
    def test_single_approval(self):
        for path in (ROOT / "README.md", LIB / "SKILL.md", LIB / "references/libtv.md"):
            text = path.read_text(encoding="utf-8")
            for term in ("自动查询账户余额", "项目", "模型规格", "CLI", "官网", "公开价",
                         "账户价", "硬限价", "来源与日期", "一屏", "只确认一次", "台词",
                         "上传", "复用", "单镜", "单次", "全程", "日限额", "请求", "重试",
                         "自动串行核价", "预留", "下载", "审片", "双验收", "交付", "权限变化",
                         "回执不明", "超预算", "下一笔付费前", "离线工作", "集中报告"):
                self.assertIn(term, text, path.name)
            self.assertNotIn("付费逐次确认", text)
            self.assertNotIn("脚本仅校验日限", text)

    def speak(self, data, *args):
        script = LIB / "scripts/speak.ps1"
        (self.work / "project.json").write_text(json.dumps(data), encoding="utf-8")
        result = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive",
                                 "-ExecutionPolicy", "Bypass", *(
                                     args or ("-File", script, "-Timeline", "project.json"))],
                                cwd=self.work, env=dict(os.environ, SPEAK_SCRIPT=str(script)),
                                capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def test_desktop_speech_fields_and_tail(self):
        project = json.loads((LIB / "examples/cookie.json").read_text(encoding="utf-8"))
        self.speak(project)
        lines = project["shots"][0]["lines"]
        self.speak([dict(shot="S02-01", lines=lines), dict(id="S02-02", lines=lines)])
        for name in ("S01-01", "S01-02", "S02-01", "S02-02"):
            with wave.open(str(self.work / f"{name}-01.wav"), "rb") as wav:
                self.assertEqual(wav.getparams()[:3], (1, 2, 48000))
                pcm = array("h", wav.readframes(wav.getnframes()))
            tail = next(i for i, value in enumerate(reversed(pcm)) if abs(value) > 32)
            self.assertTrue(40 * 48 <= tail <= 80 * 48, tail)

    def test_tail_keeps_pause_and_short_end(self):
        output = self.speak([dict(id="S01-01", lines=[])], "-Command", """
            . $env:SPEAK_SCRIPT -Timeline project.json
            foreach ($tail in 770, 120, 40) {
                $pcm = New-Object byte[] (2 * 48 * (500 + $tail))
                $pcm[0] = 100
                $pcm[2 * 48 * 500 - 2] = 100
                Get-DialogueEndSample $pcm
            }
        """)
        self.assertEqual(list(map(int, output.split())), [48 * ms for ms in (560, 620, 540)])

    def test_preview_pixels_and_modes(self):
        clip(self.work / "shot.mp4", "gray", 25)
        (self.work / "pair.ppm").write_bytes(b"P6\n1 1\n255\nabc")
        voice(self.work / "S01-01-01.wav", 400, 24000)
        shot = dict(shotId="S01-01", first=0, frames=25, reference="pair.ppm", video="shot.mp4",
                    lines=[dict(lineId="L1", role="噜噜", text="我没拿。", atF=5)])
        project = dict(shots=[shot])
        for mode in ("rehearsal", "production"):
            if mode == "production":
                project["mode"] = mode
            out = self.work / ("审片 " + mode)
            args = ("--preview-subtitled",) if mode == "rehearsal" else ()
            result = self.render(project, out, *args)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads((out / "plan.json").read_text(encoding="utf-8"))["mode"], mode)
            master, preview = out / "master.mp4", out / "preview-subtitled.mp4"
            self.assertEqual(preview.exists(), bool(args))
            for path in out.glob("*.mp4"):
                tags = subprocess.check_output(["ffprobe", "-v", "error", "-show_entries",
                                                "format_tags=mode", "-of", "json", path])
                self.assertEqual(json.loads(tags)["format"]["tags"]["mode"], mode)
            if args:
                for path in (master, preview):
                    pixels = ffmpeg("-i", path, "-vf", "crop=1080:480:0:1440,extractplanes=y",
                                    "-f", "rawvideo", "-")
                    size = 1080 * 480
                    self.assertEqual(len(pixels), size * 25)
                    for i in range(25):
                        frame = pixels[i*size:(i+1)*size]
                        self.assertEqual(max(frame) - min(frame) > 80, path == preview and 5 <= i < 18)
                for check, params in (("check_master.py", [master]),
                                      ("check_dialogue.py", [master, out / "dialogue.wav"])):
                    result = self.script(check, *params)
                    self.assertEqual(result.returncode, 0, result.stderr)
        result = self.render(dict(project, mode="invalid"), self.work / "bad")
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stderr.strip(), "INVALID_MODE")
