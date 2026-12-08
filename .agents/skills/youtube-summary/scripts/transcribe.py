import argparse
import platform
import re
import shutil
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile, TemporaryDirectory
from urllib.parse import parse_qs, urlsplit


def youtube_id(url: str) -> str:
    parsed = urlsplit(url)
    video_id = ""
    if parsed.scheme in {"http", "https"}:
        if parsed.hostname == "youtu.be":
            video_id = parsed.path.strip("/")
        elif parsed.hostname in {"youtube.com", "www.youtube.com", "m.youtube.com"}:
            if parsed.path == "/watch":
                video_id = parse_qs(parsed.query).get("v", [""])[0]
            else:
                parts = parsed.path.strip("/").split("/")
                if len(parts) == 2 and parts[0] in {"shorts", "live", "embed"}:
                    video_id = parts[1]
    if not re.fullmatch(r"[a-zA-Z0-9_-]{11}", video_id):
        raise ValueError("Provide a YouTube video URL.")
    return video_id


def detect_backend() -> str:
    if platform.system() == "Darwin" and platform.machine() == "arm64":
        import mlx.core as mx

        if mx.metal.is_available():
            if shutil.which("ffmpeg") is None:
                raise RuntimeError("FFmpeg is required for MLX audio decoding.")
            mx.set_default_device(mx.gpu)
            return "mlx"
    elif platform.system() in {"Linux", "Windows"}:
        import ctranslate2

        if ctranslate2.get_cuda_device_count() > 0:
            return "cuda"

    raise RuntimeError("No supported GPU detected. CPU transcription is disabled.")


def download_audio(video_id: str, temp_dir: Path) -> Path:
    from yt_dlp import YoutubeDL

    options = {
        "format": "bestaudio",
        "noplaylist": True,
        "outtmpl": str(temp_dir / "audio.%(ext)s"),
        "logtostderr": True,
        "noprogress": True,
        "socket_timeout": 20,
    }
    with YoutubeDL(options) as downloader:
        info = downloader.extract_info(
            f"https://www.youtube.com/watch?v={video_id}", download=True
        )
        return Path(info["requested_downloads"][0]["filepath"])


def transcribe(path: str, backend: str, language: str | None = None) -> str:
    match backend:
        case "mlx":
            import mlx_whisper

            result = mlx_whisper.transcribe(
                path,
                path_or_hf_repo="mlx-community/whisper-large-v3-turbo",
                language=language,
                task="transcribe",
                verbose=None,
            )
            return result["text"].strip()
        case "cuda":
            from faster_whisper import WhisperModel

            model = WhisperModel("large-v3-turbo", device="cuda", compute_type="float16")
            segments, _ = model.transcribe(path, language=language, task="transcribe")
            return " ".join(segment.text.strip() for segment in segments).strip()
        case _:
            raise ValueError(f"Unsupported GPU backend: {backend}")


def write_transcript(output: Path, text: str) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    file = NamedTemporaryFile(
        mode="w", encoding="utf-8", dir=output.parent, delete=False
    )
    temporary_path = Path(file.name)
    try:
        with file:
            file.write(text + "\n")
        temporary_path.replace(output)
    finally:
        temporary_path.unlink(missing_ok=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Transcribe a YouTube video on a GPU.")
    parser.add_argument("url", help="YouTube video URL")
    parser.add_argument("--language", choices=("pl", "en"), help="Spoken language override")
    parser.add_argument("--output", type=Path, help="Destination text file")
    args = parser.parse_args()

    try:
        video_id = youtube_id(args.url)
        backend = detect_backend()
        print(f"Downloading audio for {video_id}.", file=sys.stderr)
        with TemporaryDirectory(prefix="youtube-summary-") as directory:
            audio = download_audio(video_id, Path(directory))
            print(f"Transcribing with {backend}.", file=sys.stderr)
            text = transcribe(str(audio), backend, args.language)
        if not text:
            raise RuntimeError("Whisper returned an empty transcript.")
        output = (args.output or Path("transcripts") / f"{video_id}.txt").resolve()
        write_transcript(output, text)
    except Exception as error:
        parser.exit(1, f"Error: {error}\n")

    print(output)


if __name__ == "__main__":
    main()
