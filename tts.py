import argparse
import asyncio
from pathlib import Path
from typing import Iterable

import edge_tts


DEFAULT_VOICE = "zh-CN-XiaoxiaoNeural"
DEFAULT_OUTPUT = Path("outputs") / "speech.mp3"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Convert text to speech with Microsoft Edge TTS."
    )
    parser.add_argument(
        "text",
        nargs="*",
        help="Text to convert. Wrap long text in quotes.",
    )
    parser.add_argument(
        "-f",
        "--file",
        type=Path,
        help="Read input text from a UTF-8 text file.",
    )
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help=f"Output audio path. Default: {DEFAULT_OUTPUT}",
    )
    parser.add_argument(
        "-v",
        "--voice",
        default=DEFAULT_VOICE,
        help=f"Voice name. Default: {DEFAULT_VOICE}",
    )
    parser.add_argument(
        "--rate",
        default="+0%",
        help='Speech rate, for example "+10%%" or "-10%%". Default: +0%%',
    )
    parser.add_argument(
        "--volume",
        default="+0%",
        help='Speech volume, for example "+10%%" or "-10%%". Default: +0%%',
    )
    parser.add_argument(
        "--pitch",
        default="+0Hz",
        help='Speech pitch, for example "+10Hz" or "-10Hz". Default: +0Hz',
    )
    parser.add_argument(
        "--list-voices",
        action="store_true",
        help="List available voices and exit.",
    )
    parser.add_argument(
        "--language",
        default="",
        help='Filter --list-voices by locale prefix, for example "zh-CN" or "en-US".',
    )
    return parser


def read_text(args: argparse.Namespace) -> str:
    if args.file:
        return args.file.read_text(encoding="utf-8").strip()

    text = " ".join(args.text).strip()
    if text:
        return text

    raise SystemExit("Please provide text, use --file, or use --list-voices.")


def matches_language(voice: dict, language: str) -> bool:
    if not language:
        return True

    locale = str(voice.get("Locale", ""))
    short_name = str(voice.get("ShortName", ""))
    return locale.lower().startswith(language.lower()) or short_name.lower().startswith(
        language.lower()
    )


def format_voice_rows(voices: Iterable[dict]) -> list[str]:
    rows = []
    for voice in voices:
        rows.append(
            "{short:<32} {gender:<8} {locale:<8} {name}".format(
                short=voice.get("ShortName", ""),
                gender=voice.get("Gender", ""),
                locale=voice.get("Locale", ""),
                name=voice.get("FriendlyName", ""),
            )
        )
    return rows


async def list_voices(language: str) -> None:
    voices = await edge_tts.list_voices()
    filtered = [voice for voice in voices if matches_language(voice, language)]

    print(f"Found {len(filtered)} voices")
    print("ShortName                        Gender   Locale   FriendlyName")
    print("-" * 92)
    for row in format_voice_rows(filtered):
        print(row)


async def text_to_speech(args: argparse.Namespace) -> None:
    text = read_text(args)
    output = args.output
    output.parent.mkdir(parents=True, exist_ok=True)

    communicate = edge_tts.Communicate(
        text=text,
        voice=args.voice,
        rate=args.rate,
        volume=args.volume,
        pitch=args.pitch,
    )
    await communicate.save(str(output))

    print(f"Saved audio to: {output.resolve()}")


async def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    if args.list_voices:
        await list_voices(args.language)
        return

    await text_to_speech(args)


if __name__ == "__main__":
    asyncio.run(main())
