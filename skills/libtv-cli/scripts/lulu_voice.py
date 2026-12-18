"""Optional local Seed-VC inference.py adapter for one authorized dry line."""
import argparse
from pathlib import Path
import subprocess
import sys
import tempfile


def mono(path):
    return subprocess.check_output(["ffmpeg", "-nostdin", "-v", "error", "-i", str(path),
                                    "-ar", "48000", "-ac", "1", "-f", "s16le", "-"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--reference", required=True, type=Path)
    parser.add_argument("--engine", required=True, type=Path, help="trusted local inference.py")
    parser.add_argument("--python", default=sys.executable, help="Python in the engine environment")
    args = parser.parse_args()
    if args.output.exists() or args.output.suffix.lower() != ".wav":
        parser.error("请选择新的 WAV 输出路径")
    for path in (args.source, args.reference, args.engine):
        if not path.is_file():
            parser.error(f"缺少本地文件 {path.name}")
    dry = mono(args.source)
    if not 0 < len(dry) <= 18 * 96000:
        parser.error("请在对白间隙拆句，每次 0 到 18 秒")
    with tempfile.TemporaryDirectory() as folder:
        engine = args.engine.resolve()
        subprocess.run([args.python, str(engine), "--source", str(args.source.resolve()),
                        "--target", str(args.reference.resolve()), "--output", folder,
                        "--diffusion-steps", "25", "--length-adjust", "1.0",
                        "--inference-cfg-rate", "0.7"], cwd=engine.parent, check=True)
        files = list(Path(folder).glob("*.wav"))
        if len(files) != 1:
            parser.error("需由引擎输出一条 WAV，检查引擎版本与参数")
        converted = mono(files[0])
        if not converted or abs(len(converted) - len(dry)) > 3840:
            parser.error("换声时长偏差超过一帧或无输出，请重查气口，保留原干声")
        audio = converted[:len(dry)].ljust(len(dry), b"\0")
        subprocess.run(["ffmpeg", "-n", "-v", "error", "-ar", "48000", "-ac", "1",
                        "-f", "s16le", "-i", "-", "-c:a", "pcm_s16le", str(args.output.resolve())],
                       input=audio, check=True)
        print(len(audio) // 2, "samples at 48000 Hz")


if __name__ == "__main__":
    main()
