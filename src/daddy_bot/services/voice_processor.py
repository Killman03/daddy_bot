from __future__ import annotations

import asyncio
import shutil
from pathlib import Path

import imageio_ffmpeg


class VoiceProcessingError(RuntimeError):
    """Raised when a voice file cannot be processed."""


class VoiceProcessor:
    """Amplifies Telegram voice messages with ffmpeg."""

    def __init__(self, *, ffmpeg_binary: str, volume_gain: float) -> None:
        """Initialize voice processor.

        Args:
            ffmpeg_binary: Name or path of the ffmpeg executable.
            volume_gain: Audio volume multiplier passed to ffmpeg volume filter.
        """
        self._ffmpeg_binary = ffmpeg_binary
        self._volume_gain = volume_gain

    def ensure_available(self) -> None:
        """Validate that ffmpeg is available in PATH or by absolute path."""
        if self._resolve_ffmpeg_binary() is None:
            raise VoiceProcessingError(f"ffmpeg executable not found: {self._ffmpeg_binary}")

    async def amplify(self, *, source_path: Path, output_path: Path) -> Path:
        """Amplify a voice file and encode it back to OGG/Opus.

        Args:
            source_path: Input voice file path.
            output_path: Output voice file path.

        Returns:
            Path to processed audio.

        Raises:
            VoiceProcessingError: If ffmpeg exits with a non-zero status.
        """
        self.ensure_available()
        ffmpeg_binary = self._resolve_ffmpeg_binary()
        if ffmpeg_binary is None:
            raise VoiceProcessingError(f"ffmpeg executable not found: {self._ffmpeg_binary}")

        output_path.parent.mkdir(parents=True, exist_ok=True)
        process = await asyncio.create_subprocess_exec(
            ffmpeg_binary,
            "-y",
            "-i",
            str(source_path),
            "-filter:a",
            f"volume={self._volume_gain}",
            "-c:a",
            "libopus",
            "-b:a",
            "64k",
            str(output_path),
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        _, stderr = await process.communicate()
        if process.returncode != 0:
            error = stderr.decode("utf-8", errors="replace")[-1000:]
            raise VoiceProcessingError(f"ffmpeg failed with code {process.returncode}: {error}")
        return output_path

    def _resolve_ffmpeg_binary(self) -> str | None:
        """Resolve ffmpeg executable from PATH, explicit config or bundled wheel."""
        if self._ffmpeg_binary == "auto":
            return shutil.which("ffmpeg") or imageio_ffmpeg.get_ffmpeg_exe()
        resolved = shutil.which(self._ffmpeg_binary)
        if resolved is not None:
            return resolved
        configured_path = Path(self._ffmpeg_binary)
        if configured_path.exists():
            return str(configured_path)
        return None
