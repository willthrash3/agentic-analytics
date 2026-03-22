from __future__ import annotations

import subprocess
import sys
from pathlib import Path

try:
    import imageio_ffmpeg
except ImportError as exc:  # pragma: no cover - operator-facing failure path
    raise SystemExit("imageio-ffmpeg is required. Install it with `python -m pip install imageio-ffmpeg`.") from exc


def main() -> None:
    repo_root = Path(__file__).resolve().parents[2]
    artifacts_dir = repo_root / "artifacts" / "demo_video"
    raw_dir = artifacts_dir / "raw"
    output_path = artifacts_dir / "watchtower-demo.mp4"
    voice_path = artifacts_dir / "watchtower-voice.wav"
    segments = [raw_dir / "intro.webm", raw_dir / "outcomes.webm"]

    missing = [str(path) for path in [voice_path, *segments] if not path.exists()]
    if missing:
        raise SystemExit(f"Missing demo video inputs: {', '.join(missing)}")

    artifacts_dir.mkdir(parents=True, exist_ok=True)
    concat_list = artifacts_dir / "segments.txt"
    concat_list.write_text("".join(f"file '{segment.as_posix()}'\n" for segment in segments), encoding="utf-8")

    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    command = [
        ffmpeg,
        "-y",
        "-f",
        "concat",
        "-safe",
        "0",
        "-i",
        str(concat_list),
        "-i",
        str(voice_path),
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-shortest",
        str(output_path),
    ]
    subprocess.run(command, check=True)
    print(output_path)


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as exc:  # pragma: no cover - operator-facing failure path
        raise SystemExit(exc.returncode) from exc
