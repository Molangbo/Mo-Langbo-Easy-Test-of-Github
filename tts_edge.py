import asyncio
import re
from pathlib import Path
from typing import Callable

import edge_tts


# You can change these values for daily use.
VOICE = "en-US-AndrewNeural"
RATE = "-13%"
PITCH = "+1Hz"
VOLUME = "+0%"
INPUT_FILE = "article.txt"
OUTPUT_DIR = "output"
OUTPUT_MP3 = "automotive_article.mp3"
OUTPUT_SRT = "automotive_article.srt"
CONNECT_TIMEOUT_SECONDS = 15
RECEIVE_TIMEOUT_SECONDS = 45
TOTAL_TIMEOUT_SECONDS = 120
LONG_SENTENCE_WORD_LIMIT = 18
SUBTITLE_MAX_WORDS = 7
SUBTITLE_MAX_CHARS = 52


ACRONYM_REPLACEMENTS = [
    (r"SOP", "S-O-P"),
    (r"APQP", "A-P-Q-P"),
    (r"PPAP", "P-P-A-P"),
    (r"PFMEA", "P-F-M-E-A"),
    (r"DFMEA", "D-F-M-E-A"),
    (r"FMEA", "F-M-E-A"),
    (r"MSA", "M-S-A"),
    (r"SPC", "S-P-C"),
    (r"Cpk", "C-P-K"),
    (r"Ppk", "P-P-K"),
    (r"FPY", "F-P-Y"),
    (r"FTQ", "F-T-Q"),
    (r"OEM", "O-E-M"),
    (r"SQE", "S-Q-E"),
    (r"AQE", "A-Q-E"),
    (r"PQE", "P-Q-E"),
    (r"EOL", "E-O-L"),
    (r"DV", "D-V"),
    (r"PV", "P-V"),
]

LONG_SENTENCE_PAUSE_WORDS = [
    "although",
    "because",
    "but",
    "while",
    "when",
    "before",
    "after",
    "if",
    "which",
    "including",
]

LONG_SENTENCE_PAUSE_PHRASES = [
    "as a result",
    "for example",
    "in addition",
    "in reality",
    "on the other hand",
    "therefore",
    "however",
    "meanwhile",
    "ultimately",
    "most importantly",
    "in other words",
    "not only",
    "but also",
]

OPENING_PAUSE_PHRASES = [
    "as a result",
    "for example",
    "in addition",
    "in reality",
    "on the shop floor",
    "on the other hand",
    "therefore",
    "however",
    "meanwhile",
    "ultimately",
    "most importantly",
    "in other words",
]


Logger = Callable[[str], None]


def log(message: str = "") -> None:
    print(message, flush=True)


def replace_acronym(text: str, acronym: str, spoken_form: str) -> str:
    """Replace standalone quality acronyms without changing normal words."""
    pattern = re.compile(
        rf"(?<![A-Za-z0-9-]){re.escape(acronym)}(?![A-Za-z0-9-])",
        flags=re.IGNORECASE,
    )
    return pattern.sub(spoken_form, text)


def split_into_sentences(paragraph: str) -> list[str]:
    """Split English prose at sentence endings while keeping punctuation."""
    return [
        sentence.strip()
        for sentence in re.split(r"(?<=[.!?])\s+", paragraph)
        if sentence.strip()
    ]


def word_count(text: str) -> int:
    return len(re.findall(r"\b[\w'-]+\b", text))


def add_training_delivery_punctuation(sentence: str) -> str:
    """
    Add conservative punctuation cues for a training-teacher delivery.

    These cues help Edge TTS lift or settle the voice around examples,
    contrasts, and conclusions without changing the article's meaning.
    """
    adjusted = sentence

    for phrase in OPENING_PAUSE_PHRASES:
        adjusted = re.sub(
            rf"^({re.escape(phrase)})\b(?![,;:])",
            r"\1,",
            adjusted,
            flags=re.IGNORECASE,
        )

    adjusted = re.sub(
        r"\b(the lesson was clear|the lesson is clear)\b(?![,;:])",
        r"\1:",
        adjusted,
        flags=re.IGNORECASE,
    )
    adjusted = re.sub(
        r"\b(the key point is|the purpose is)\b(?![,;:])",
        r"\1:",
        adjusted,
        flags=re.IGNORECASE,
    )

    return adjusted


def insert_long_sentence_pauses(sentence: str) -> str:
    """
    Add line breaks at natural clause boundaries in long training text.

    Edge TTS does not need complex local models for this use case. A line break
    after common connector words is a simple, predictable way to encourage a
    short pause without changing the core wording.
    """
    if word_count(sentence) < LONG_SENTENCE_WORD_LIMIT:
        return sentence

    adjusted = sentence

    for phrase in LONG_SENTENCE_PAUSE_PHRASES:
        adjusted = re.sub(
            rf"(?<![\n,;:])\s+({re.escape(phrase)})\b",
            r"\n\1",
            adjusted,
            flags=re.IGNORECASE,
        )

    for word in LONG_SENTENCE_PAUSE_WORDS:
        adjusted = re.sub(
            rf"(?<![\n,;:])\s+({re.escape(word)})\b",
            r"\n\1",
            adjusted,
            flags=re.IGNORECASE,
        )

    # Add a light break before the final item in long lists.
    adjusted = re.sub(
        r"(?<![\n,;:])\s+(and)\s+([A-Za-z][^.!?]{10,})$",
        r"\n\1 \2",
        adjusted,
        flags=re.IGNORECASE,
    )

    return adjusted


def preprocess_text(text: str) -> str:
    """
    Make automotive quality English easier for TTS to pronounce.

    The function keeps paragraph structure, normalizes extra spaces, spells
    common project quality acronyms letter by letter, and adds simple line
    breaks that make the voice more suitable for read-aloud shadowing.
    """
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    paragraphs = []

    for paragraph in re.split(r"\n\s*\n", text):
        lines = [re.sub(r"[ \t]+", " ", line).strip() for line in paragraph.split("\n")]
        clean_paragraph = " ".join(line for line in lines if line)
        if clean_paragraph:
            paragraphs.append(clean_paragraph)

    processed_paragraphs = []
    for paragraph in paragraphs:
        sentences = [
            insert_long_sentence_pauses(add_training_delivery_punctuation(sentence))
            for sentence in split_into_sentences(paragraph)
        ]
        processed_paragraphs.append("\n".join(sentences))

    processed = "\n\n".join(processed_paragraphs)
    for acronym, spoken_form in ACRONYM_REPLACEMENTS:
        processed = replace_acronym(processed, acronym, spoken_form)

    return processed.strip()


def ticks_to_seconds(ticks: int | float) -> float:
    """Edge TTS offsets and durations are reported in 100-nanosecond ticks."""
    return float(ticks) / 10_000_000


def format_srt_timestamp(seconds: float) -> str:
    if seconds < 0:
        seconds = 0

    total_ms = int(round(seconds * 1000))
    hours, remainder = divmod(total_ms, 3_600_000)
    minutes, remainder = divmod(remainder, 60_000)
    secs, millis = divmod(remainder, 1000)
    return f"{hours:02}:{minutes:02}:{secs:02},{millis:03}"


def tokenize_for_subtitles(text: str) -> list[str]:
    """Keep display punctuation for SRT while Edge provides word timing."""
    return re.findall(r"\S+", text)


def normalize_subtitle_token(token: str) -> str:
    return token.strip(".,!?;:\"'()[]{}<>").lower()


def build_srt_from_word_boundaries(
    word_boundaries: list[dict],
    subtitle_tokens: list[str] | None = None,
    max_words: int = SUBTITLE_MAX_WORDS,
    max_chars: int = SUBTITLE_MAX_CHARS,
) -> str:
    """
    Convert word-level Edge TTS timing into readable phrase-level SRT subtitles.

    This is intentionally simple: it groups several word boundaries into one
    cue, then starts a new cue at sentence punctuation or when the line is long.
    """
    if not word_boundaries:
        return ""

    cues = []
    current_words = []
    start_time = None
    end_time = None
    token_index = 0

    def flush() -> None:
        nonlocal current_words, start_time, end_time
        if not current_words or start_time is None or end_time is None:
            return
        cues.append((start_time, end_time, " ".join(current_words).strip()))
        current_words = []
        start_time = None
        end_time = None

    def display_word(raw_word: str) -> str:
        nonlocal token_index
        if not subtitle_tokens:
            return raw_word

        raw_normalized = normalize_subtitle_token(raw_word)
        while token_index < len(subtitle_tokens):
            token = subtitle_tokens[token_index]
            token_index += 1
            if normalize_subtitle_token(token) == raw_normalized:
                return token

        return raw_word

    for item in word_boundaries:
        raw_word = str(item.get("text", "")).strip()
        if not raw_word:
            continue
        word = display_word(raw_word)
        if not word:
            continue

        word_start = ticks_to_seconds(item.get("offset", 0))
        word_end = ticks_to_seconds(item.get("offset", 0) + item.get("duration", 0))

        if start_time is None:
            start_time = word_start

        current_words.append(word)
        end_time = max(word_end, word_start + 0.25)

        current_text = " ".join(current_words)
        ends_sentence = bool(re.search(r"[.!?;:]$", word))
        line_is_full = len(current_words) >= max_words or len(current_text) >= max_chars

        if ends_sentence or line_is_full:
            flush()

    flush()

    blocks = []
    previous_end = 0.0
    for index, (start, end, content) in enumerate(cues, start=1):
        if start <= previous_end and previous_end > 0:
            start = previous_end + 0.001
        if end <= start:
            end = start + 0.5
        previous_end = end
        blocks.append(
            f"{index}\n"
            f"{format_srt_timestamp(start)} --> {format_srt_timestamp(end)}\n"
            f"{content}"
        )

    return "\n\n".join(blocks) + "\n"


def read_article(input_path: Path) -> str:
    if not input_path.exists():
        raise FileNotFoundError(
            f"Input file not found: {input_path}\n"
            "Please create article.txt in this folder and paste your English article into it."
        )

    text = input_path.read_text(encoding="utf-8").strip()
    if not text:
        raise ValueError(
            f"Input file is empty: {input_path}\n"
            "Please paste your English article into article.txt and run again."
        )

    return text


async def generate_tts(
    text: str,
    mp3_path: Path,
    srt_path: Path,
    *,
    voice: str = VOICE,
    rate: str = RATE,
    pitch: str = PITCH,
    volume: str = VOLUME,
    logger: Logger = log,
) -> None:
    logger("Connecting to Microsoft Edge TTS service...")
    logger("Generating audio and subtitle timing. This may take 10-60 seconds.")

    communicate = edge_tts.Communicate(
        text=text,
        voice=voice,
        rate=rate,
        volume=volume,
        pitch=pitch,
        boundary="WordBoundary",
        connect_timeout=CONNECT_TIMEOUT_SECONDS,
        receive_timeout=RECEIVE_TIMEOUT_SECONDS,
    )
    word_boundaries = []
    audio_chunks = 0

    with mp3_path.open("wb") as audio_file:
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                audio_file.write(chunk["data"])
                audio_chunks += 1
                if audio_chunks == 1:
                    logger("Audio data received. Writing MP3...")
                elif audio_chunks % 100 == 0:
                    logger(f"Audio chunks written: {audio_chunks}")
            elif chunk["type"] == "WordBoundary":
                word_boundaries.append(chunk)

    logger("Building SRT subtitle file...")
    srt_text = build_srt_from_word_boundaries(
        word_boundaries,
        subtitle_tokens=tokenize_for_subtitles(text),
    )
    if srt_text:
        srt_path.write_text(srt_text, encoding="utf-8")
    else:
        srt_path.write_text(
            "1\n00:00:00,000 --> 00:00:05,000\n"
            "[Subtitle timing was not returned by edge-tts.]\n",
            encoding="utf-8",
        )


async def generate_article_files(
    original_text: str,
    mp3_path: Path,
    srt_path: Path,
    *,
    voice: str = VOICE,
    rate: str = RATE,
    pitch: str = PITCH,
    volume: str = VOLUME,
    logger: Logger = log,
    timeout: int = TOTAL_TIMEOUT_SECONDS,
) -> str:
    processed_text = preprocess_text(original_text)
    mp3_path.parent.mkdir(parents=True, exist_ok=True)
    srt_path.parent.mkdir(parents=True, exist_ok=True)

    await asyncio.wait_for(
        generate_tts(
            processed_text,
            mp3_path,
            srt_path,
            voice=voice,
            rate=rate,
            pitch=pitch,
            volume=volume,
            logger=logger,
        ),
        timeout=timeout,
    )
    return processed_text


async def main() -> None:
    base_dir = Path(__file__).resolve().parent
    input_path = base_dir / INPUT_FILE
    output_dir = base_dir / OUTPUT_DIR
    mp3_path = output_dir / OUTPUT_MP3
    srt_path = output_dir / OUTPUT_SRT

    try:
        log("Starting Edge TTS...")
        log(f"Input file : {input_path}")
        log(f"Voice      : {VOICE}")
        log(f"Rate       : {RATE}")
        log(f"Pitch      : {PITCH}")
        log(f"Volume     : {VOLUME}")
        log()

        original_text = read_article(input_path)
        output_dir.mkdir(parents=True, exist_ok=True)
        await generate_article_files(
            original_text,
            mp3_path,
            srt_path,
            voice=VOICE,
            rate=RATE,
            pitch=PITCH,
            volume=VOLUME,
            logger=log,
            timeout=TOTAL_TIMEOUT_SECONDS,
        )
    except FileNotFoundError as exc:
        log("\nERROR: article.txt was not found.")
        log(str(exc))
        raise SystemExit(1) from exc
    except ValueError as exc:
        log("\nERROR: article.txt is empty.")
        log(str(exc))
        raise SystemExit(1) from exc
    except asyncio.TimeoutError as exc:
        log("\nERROR: TTS generation timed out.")
        log("Most likely causes: network is blocked, VPN/proxy is required, or Microsoft Edge TTS is not reachable.")
        log("Please check the internet connection, then run run_tts.bat again.")
        raise SystemExit(1) from exc
    except Exception as exc:
        log("\nERROR: TTS generation failed.")
        log("Please check your internet connection and make sure edge-tts is installed.")
        log(f"Details: {exc}")
        raise SystemExit(1) from exc

    log("\nTTS generation finished.")
    log(f"Input file : {input_path}")
    log(f"Output MP3 : {mp3_path}")
    log(f"Output SRT : {srt_path}")
    log(f"Voice      : {VOICE}")
    log(f"Rate       : {RATE}")
    log(f"Pitch      : {PITCH}")
    log(f"Volume     : {VOLUME}")


if __name__ == "__main__":
    asyncio.run(main())
