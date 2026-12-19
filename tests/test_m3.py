"""Single entry, public package and the unmodified two-shot project."""
import json
import re
import shutil

from offline import LIB, ROOT, OfflineCase, clip, ffmpeg, voice


class SingleEntry(OfflineCase):
    def test_skill_tree(self):
        for old in ("libtv-cli", "short-video-planning-master"):
            self.assertFalse((ROOT / "skills" / old).exists())
        self.assertEqual(set((ROOT / "skills").iterdir()), {LIB})
        self.assertEqual({p.relative_to(LIB).as_posix() for p in LIB.rglob("*") if p.is_file()}, {
            "SKILL.md", "examples/cookie.json",
            "references/director.md", "references/libtv.md", "references/post.md",
            "scripts/render.py", "scripts/check_master.py", "scripts/check_dialogue.py",
            "scripts/ledger.py", "scripts/speak.ps1",
        })
        self.assertTrue((LIB / "SKILL.md").read_text(encoding="utf-8").startswith(
            "---\nname: lulu-video\ndescription: "))

    def test_distribution(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        section = readme.split("## 分发白名单", 1)[1]
        header, entries = section.strip().split("\n\n", 1)
        self.assertEqual(re.findall(r"`([^`]+)`", header),
                         ["README.md", "LICENSE", "skills/lulu-video/", "tests/"])
        self.assertIn("排除 `tests/`", header)
        self.assertIn("MIT License", (ROOT / "LICENSE").read_text(encoding="utf-8"))
        listed = re.findall(r"`([^`]+)`", entries)
        self.assertCountEqual(listed, [p.relative_to(LIB).as_posix()
                                       for p in LIB.rglob("*") if p.is_file()])

    def test_cookie(self):
        project = self.work / "cookie.json"
        shutil.copyfile(LIB / "examples/cookie.json", project)
        ffmpeg("-f", "lavfi", "-i", "color=gray:s=270x480", "-frames:v", "1", self.work / "pair.png")
        clip(self.work / "S01-01.mp4", "0x555555", 75, tone=True)
        clip(self.work / "S01-02.mp4", "0xaaaaaa", 80)
        voice(self.work / "S01-01-01.wav", 400, 48000)
        voice(self.work / "S01-02-01.wav", 800, 48000)
        out = self.work / "out"
        result = self.script("render.py", project, out)
        self.assertEqual(result.returncode, 0, result.stderr)
        plan = json.loads((out / "plan.json").read_text(encoding="utf-8"))
        self.assertEqual(plan["totalFrames"], 150)
        self.assertEqual([(s["shotId"], s["startF"], s["lines"][0]["lineId"])
                          for s in plan["shots"]], [("S01-01", 0, "L1"), ("S01-02", 75, "L2")])
        master = out / "master.mp4"
        checked = self.script("check_master.py", master)
        self.assertEqual(checked.returncode, 0, checked.stderr)
        self.assertIn("PASS structural checks: 150 frames.", checked.stdout)
        self.assertIn("PASS content checks:", checked.stdout)
        audio = self.script("check_dialogue.py", master, out / "dialogue.wav")
        self.assertEqual(audio.returncode, 0, audio.stderr)
        self.assertIn("PASS decoded dialogue including silence", audio.stdout)
