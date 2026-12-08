# YouTube Summary

A project-local Codex skill that turns a YouTube link into a detailed summary. The Python script downloads the audio and transcribes it locally with Whisper on a GPU. Codex reads the resulting transcript and writes the summary.

## How it works

```mermaid
flowchart LR
    URL["YouTube link"] --> Download["Download audio with yt-dlp"]
    Download --> Audio["Temporary audio file"]
    Audio --> Whisper["Transcribe with Whisper on MLX or CUDA"]
    Whisper --> Transcript["UTF-8 transcript (.txt)"]
    Transcript --> Codex["Summarize in Codex"]
```

## Requirements

- Python 3.11–3.13 and [uv](https://docs.astral.sh/uv/)
- [Deno](https://deno.com/) on PATH for YouTube extraction
- Apple Silicon with FFmpeg on PATH, or an NVIDIA GPU with CUDA libraries compatible with [CTranslate2](https://github.com/SYSTRAN/faster-whisper#gpu)

The first run downloads the Whisper model weights. If the script cannot find a supported GPU, it exits before downloading the video.

## Summarize a video in Codex

Open this repository in Codex and enter `$youtube-summary <YouTube URL>`. The summary covers the main topic and message, highlights and key facts, and the speaker's conclusion.

The summary language defaults to Polish. To change it, copy `.agents/skills/youtube-summary/.env.example` to `.agents/skills/youtube-summary/.env` and set `SUMMARY_LANGUAGE` to your preferred language, such as `en` for English.

## Generate a transcript from the terminal

Run this from the repository root with your video URL.

```bash
uv run --project .agents/skills/youtube-summary python .agents/skills/youtube-summary/scripts/transcribe.py "https://www.youtube.com/watch?v=VIDEO_ID"
```

The script saves the transcript to `transcripts/<video-id>.txt` and prints its absolute path. Whisper detects the spoken language by default and transcribes in that language. Use `--language pl` or `--language en` to override detection, and `--output PATH` to choose another destination.
