"""M2 contract. Inputs and expected positions come from workflow/multishot.md."""
import wave

from offline import OfflineCase, clip, ffmpeg, streams, voice


WORKER = "00:00:00,400 --> 00:00:02,400\n八块，还差四块。"
BOSS = ("00:00:05,440 --> 00:00:06,040\n八块，",
        "00:00:06,360 --> 00:00:08,240\n饭不够回来添。")


def picture(master):
    # Sample native limited-range Y on each solid frame without rescaling levels.
    return ffmpeg("-i", master, "-map", "0:v", "-vf", "crop=2:2,extractplanes=y",
                  "-fps_mode", "passthrough", "-f", "rawvideo", "-")[::4]


class ThreeShots(OfflineCase):
    def setUp(self):
        super().setUp()
        self.shots = []
        for name, frames, overlap, gray in (("S01-01", 75, 0, "555555"),
                                             ("S02-01", 60, 7, "aaaaaa"),
                                             ("S02-02", 90, 0, "777777")):
            clip(self.work / f"{name}.mp4", "0x" + gray, frames, tone=name == "S02-02")
            (self.work / f"{name}.ppm").write_bytes(b"P6\n1 1\n255\n" + bytes.fromhex(gray))
            self.shots.append(dict(id=name, video=f"{name}.mp4", reference=f"{name}.ppm",
                                   first=0, frames=frames, overlapFrames=overlap, lines=[]))
        self.shots[0]["lines"] = [dict(lineId="L7", role="工友", text="八块，还差四块。", at=0.40)]
        self.shots[2]["lines"] = [dict(lineId="L3", role="老板", text="八块，饭不够回来添。", at=0.32,
                                       captions=[[0, 600, "八块，"], [920, 2800, "饭不够回来添。"]])]
        self.first = voice(self.work / "S01-01-01.wav", 400, 96000)
        self.last = voice(self.work / "S02-02-01.wav", 800, 134400, range(28800, 44160))

    def export(self, name="base", *args):
        out = self.work / name
        result = self.render(self.shots, out, *args)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue((out / "master.mp4").is_file())
        return out

    def reject(self, code, *args):
        out = self.work / "bad"
        result = self.render(self.shots, out, *args)
        self.assertNotEqual(result.returncode, 0, f"应拒绝 {code}，实际接受")
        self.assertEqual(result.stderr.strip(), code)
        self.assertFalse((out / "master.mp4").exists())

    def check_pcm(self, out, first_start, last_start):
        with wave.open(str(out / "dialogue.wav"), "rb") as wav:
            self.assertEqual(wav.getparams()[:3], (2, 2, 48000))
            pcm = wav.readframes(wav.getnframes())
        self.assertEqual(len(pcm), 418560 * 4, f"每声道 {len(pcm)//4} 采样，应为 418560")
        for start, source in ((first_start, self.first), (last_start, self.last)):
            self.assertTrue(pcm[start*4:start*4+len(source)] == source, f"干声不符，采样 {start}")
        self.assertFalse(any(pcm[:first_start*4]))
        self.assertFalse(any(pcm[(first_start+96000)*4:last_start*4]))
        self.assertFalse(any(pcm[(last_start+134400)*4:]))

    def check_srt(self, out, first, second, third):
        text = (out / "dialogue.srt").read_text(encoding="utf-8-sig").strip()
        self.assertEqual(text, f"1\n{first}\n\n2\n{second}\n\n3\n{third}")

    def test_overlap_and_cut(self):
        master = self.export() / "master.mp4"
        video = next(s for s in streams(master) if s["codec_type"] == "video")
        self.assertEqual(video["avg_frame_rate"], "25/1")
        gray = picture(master)
        self.assertEqual(len(gray), 218)
        for block, level in ((gray[:68], 89), (gray[75:128], 162), (gray[128:], 118)):
            self.assertTrue(all(abs(x - level) <= 3 for x in block), (min(block), max(block)))
        steps = [b-a for a, b in zip(gray[67:75], gray[68:76])]
        self.assertTrue(all(0 <= d < 20 for d in steps) and min(steps[1:-1]) > 0, steps)
        checked = self.script("check_master.py", master)
        self.assertEqual(checked.returncode, 0, checked.stderr)

    def test_exact_dialogue(self):
        self.check_pcm(self.export(), 19200, 261120)  # frame 136, 5.44 s

    def test_three_cues_gap_at_6200ms(self):
        self.check_srt(self.export(), WORKER, *BOSS)

    def test_move_only_l3(self):
        base = self.export()
        moved = self.export("moved", "--shift-frames", "L3", "-3")
        self.check_pcm(base, 19200, 261120)
        self.check_srt(base, WORKER, *BOSS)
        self.check_pcm(moved, 19200, 255360)
        self.check_srt(moved, WORKER, "00:00:05,320 --> 00:00:05,920\n八块，",
                       "00:00:06,240 --> 00:00:08,120\n饭不够回来添。")
        self.assertEqual(picture(moved / "master.mp4"), picture(base / "master.mp4"))

    def test_l7_continues_over_reaction(self):
        self.shots[0]["lines"][0]["at"] = 2.0
        out = self.export()
        self.check_pcm(out, 96000, 261120)
        self.check_srt(out, "00:00:02,000 --> 00:00:04,000\n八块，还差四块。", *BOSS)
        moved = self.export("moved", "--shift-frames", "L7", "-3")
        self.check_pcm(moved, 90240, 261120)
        self.check_srt(moved, "00:00:01,880 --> 00:00:03,880\n八块，还差四块。", *BOSS)

    def test_move_hits_previous(self):
        # Ends at 5.36 s, before 5.44 but after 5.32.
        self.shots[1]["lines"] = [dict(lineId="L9", role="工友", text="好。", at=2.24)]
        short = voice(self.work / "S02-01-01.wav", 600, 19200)
        out = self.export()
        with wave.open(str(out / "dialogue.wav"), "rb") as wav:
            wav.setpos(238080)
            self.assertTrue(wav.readframes(19200) == short)
        self.reject("LINE_COLLISION", "--shift-frames", "L3", "-3")

    def test_duplicate_line_id(self):
        self.export()
        self.shots[2]["lines"][0]["lineId"] = "L7"
        self.reject("DUPLICATE_LINE_ID")

    def test_caption_order(self):
        self.export()
        self.shots[2]["lines"][0]["captions"].reverse()
        self.reject("CAPTION_ORDER")

    def test_caption_range(self):
        self.export()
        self.shots[2]["lines"][0]["captions"][1][1] = 2801
        self.reject("CAPTION_RANGE")

    def test_line_past_end(self):
        self.export()
        self.shots[2]["lines"][0]["at"] = 1.0
        self.reject("LINE_RANGE")

    def test_missing_reference(self):
        self.export()
        (self.work / "S02-01.ppm").unlink()
        self.reject("MISSING_REFERENCE")

    def test_source_audio_pollution(self):
        out = self.export()
        clean, dirty = out / "master.mp4", self.work / "dirty.mp4"
        # Same picture and dialogue, plus the original 3 kHz track at the third cut.
        ffmpeg("-i", clean, "-i", self.work / "S02-02.mp4", "-filter_complex",
               "[1:a]adelay=5120:all=1[t];[0:a][t]amix=inputs=2:duration=first:normalize=0[a]",
               "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", dirty)
        for master, polluted in ((clean, False), (dirty, True)):
            gap = ffmpeg("-i", master, "-ss", "8.56", "-t", "0.12", "-map", "0:a:0",
                         "-f", "s16le", "-")
            self.assertEqual(len(gap), 5760 * 4)
            self.assertEqual(any(gap), polluted)
        wav = out / "dialogue.wav"
        control = self.script("check_dialogue.py", clean, wav)
        self.assertEqual(control.returncode, 0, control.stderr)
        bad = self.script("check_dialogue.py", dirty, wav)
        self.assertNotEqual(bad.returncode, 0)
        self.assertEqual(bad.stderr.strip(), "SOURCE_AUDIO")
