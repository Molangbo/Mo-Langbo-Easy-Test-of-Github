import asyncio
import os
import queue
import re
import threading
from datetime import datetime
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from tts_edge import (
    PITCH,
    RATE,
    VOICE,
    VOLUME,
    generate_article_files,
)


BASE_DIR = Path(__file__).resolve().parent
ARTICLES_DIR = BASE_DIR / "articles"
OUTPUT_DIR = BASE_DIR / "output"

VOICE_OPTIONS = [
    "en-US-AndrewNeural",
    "en-US-GuyNeural",
    "en-US-JennyNeural",
    "en-US-AriaNeural",
    "en-US-AndrewMultilingualNeural",
]

RESERVED_WINDOWS_NAMES = {
    "CON",
    "PRN",
    "AUX",
    "NUL",
    "COM1",
    "COM2",
    "COM3",
    "COM4",
    "COM5",
    "COM6",
    "COM7",
    "COM8",
    "COM9",
    "LPT1",
    "LPT2",
    "LPT3",
    "LPT4",
    "LPT5",
    "LPT6",
    "LPT7",
    "LPT8",
    "LPT9",
}


def sanitize_filename(name: str) -> str:
    cleaned = re.sub(r'[<>:"/\\|?*\x00-\x1f]', " ", name.strip())
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" .")
    if not cleaned:
        cleaned = f"article_{datetime.now():%Y%m%d_%H%M%S}"
    if cleaned.upper() in RESERVED_WINDOWS_NAMES:
        cleaned = f"{cleaned}_article"
    return cleaned[:90].rstrip(" .")


def first_non_empty_line(text: str) -> str:
    for line in text.splitlines():
        if line.strip():
            return line.strip()
    return ""


def unique_paths(stem: str) -> tuple[Path, Path, Path]:
    ARTICLES_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    for index in range(1, 1000):
        suffix = "" if index == 1 else f"_{index:02}"
        candidate_stem = f"{stem}{suffix}"
        article_path = ARTICLES_DIR / f"{candidate_stem}.txt"
        mp3_path = OUTPUT_DIR / f"{candidate_stem}.mp3"
        srt_path = OUTPUT_DIR / f"{candidate_stem}.srt"
        if not article_path.exists() and not mp3_path.exists() and not srt_path.exists():
            return article_path, mp3_path, srt_path

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    article_path = ARTICLES_DIR / f"{stem}_{timestamp}.txt"
    mp3_path = OUTPUT_DIR / f"{stem}_{timestamp}.mp3"
    srt_path = OUTPUT_DIR / f"{stem}_{timestamp}.srt"
    return article_path, mp3_path, srt_path


def validate_rate(value: str) -> bool:
    return bool(re.fullmatch(r"[+-]\d+%", value.strip()))


def validate_pitch(value: str) -> bool:
    return bool(re.fullmatch(r"[+-]\d+Hz", value.strip()))


def validate_volume(value: str) -> bool:
    return bool(re.fullmatch(r"[+-]\d+%", value.strip()))


class TTSGui(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("Edge TTS 汽车质量英文跟读工具")
        self.geometry("1040x760")
        self.minsize(860, 620)

        self.message_queue: queue.Queue[tuple[str, object]] = queue.Queue()
        self.is_generating = False
        self.last_output_dir = OUTPUT_DIR

        self.title_var = tk.StringVar(value="")
        self.voice_var = tk.StringVar(value=VOICE)
        self.rate_var = tk.StringVar(value=RATE)
        self.pitch_var = tk.StringVar(value=PITCH)
        self.volume_var = tk.StringVar(value=VOLUME)
        self.status_var = tk.StringVar(value="准备就绪")

        self._build_ui()
        self._load_default_article()
        self.after(150, self._poll_messages)

    def _build_ui(self) -> None:
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)

        settings = ttk.LabelFrame(self, text="生成设置")
        settings.grid(row=0, column=0, sticky="ew", padx=12, pady=(12, 8))
        settings.columnconfigure(1, weight=1)
        settings.columnconfigure(3, weight=1)
        settings.columnconfigure(5, weight=1)

        ttk.Label(settings, text="文章标题 / 文件名").grid(row=0, column=0, padx=8, pady=8, sticky="w")
        ttk.Entry(settings, textvariable=self.title_var).grid(
            row=0, column=1, columnspan=5, padx=8, pady=8, sticky="ew"
        )

        ttk.Label(settings, text="人声").grid(row=1, column=0, padx=8, pady=8, sticky="w")
        ttk.Combobox(
            settings,
            textvariable=self.voice_var,
            values=VOICE_OPTIONS,
            state="normal",
        ).grid(row=1, column=1, padx=8, pady=8, sticky="ew")

        ttk.Label(settings, text="语速").grid(row=1, column=2, padx=8, pady=8, sticky="w")
        ttk.Entry(settings, textvariable=self.rate_var, width=10).grid(
            row=1, column=3, padx=8, pady=8, sticky="ew"
        )

        ttk.Label(settings, text="音高").grid(row=1, column=4, padx=8, pady=8, sticky="w")
        ttk.Entry(settings, textvariable=self.pitch_var, width=10).grid(
            row=1, column=5, padx=8, pady=8, sticky="ew"
        )

        ttk.Label(settings, text="音量").grid(row=2, column=0, padx=8, pady=8, sticky="w")
        ttk.Entry(settings, textvariable=self.volume_var, width=10).grid(
            row=2, column=1, padx=8, pady=8, sticky="w"
        )

        button_row = ttk.Frame(settings)
        button_row.grid(row=2, column=2, columnspan=4, sticky="e", padx=8, pady=8)
        ttk.Button(button_row, text="用首行做文件名", command=self.use_first_line_as_title).pack(
            side="left", padx=(0, 8)
        )
        ttk.Button(button_row, text="加载 TXT", command=self.load_text_file).pack(side="left", padx=(0, 8))
        ttk.Button(button_row, text="清空", command=self.clear_text).pack(side="left")

        text_frame = ttk.LabelFrame(self, text="英文文章内容")
        text_frame.grid(row=1, column=0, sticky="nsew", padx=12, pady=8)
        text_frame.columnconfigure(0, weight=1)
        text_frame.rowconfigure(0, weight=1)

        self.article_text = tk.Text(text_frame, wrap="word", undo=True, height=18)
        self.article_text.grid(row=0, column=0, sticky="nsew")
        article_scrollbar = ttk.Scrollbar(text_frame, orient="vertical", command=self.article_text.yview)
        article_scrollbar.grid(row=0, column=1, sticky="ns")
        self.article_text.configure(yscrollcommand=article_scrollbar.set)

        action_bar = ttk.Frame(self)
        action_bar.grid(row=2, column=0, sticky="ew", padx=12, pady=8)
        action_bar.columnconfigure(2, weight=1)

        self.generate_button = ttk.Button(
            action_bar,
            text="生成 MP3 + SRT",
            command=self.start_generation,
        )
        self.generate_button.grid(row=0, column=0, padx=(0, 8), sticky="w")
        ttk.Button(action_bar, text="打开输出文件夹", command=self.open_output_folder).grid(
            row=0, column=1, sticky="w"
        )
        ttk.Label(action_bar, textvariable=self.status_var).grid(row=0, column=2, sticky="e")

        log_frame = ttk.LabelFrame(self, text="运行日志")
        log_frame.grid(row=3, column=0, sticky="nsew", padx=12, pady=(8, 12))
        log_frame.columnconfigure(0, weight=1)

        self.log_text = tk.Text(log_frame, height=8, wrap="word", state="disabled")
        self.log_text.grid(row=0, column=0, sticky="ew")
        log_scrollbar = ttk.Scrollbar(log_frame, orient="vertical", command=self.log_text.yview)
        log_scrollbar.grid(row=0, column=1, sticky="ns")
        self.log_text.configure(yscrollcommand=log_scrollbar.set)

    def _load_default_article(self) -> None:
        default_path = BASE_DIR / "article.txt"
        if default_path.exists():
            text = default_path.read_text(encoding="utf-8").strip()
            if text:
                self.article_text.insert("1.0", text)
                self.use_first_line_as_title()

    def append_log(self, message: str) -> None:
        self.log_text.configure(state="normal")
        self.log_text.insert("end", f"{message}\n")
        self.log_text.see("end")
        self.log_text.configure(state="disabled")

    def use_first_line_as_title(self) -> None:
        text = self.article_text.get("1.0", "end").strip()
        title = first_non_empty_line(text)
        if title:
            self.title_var.set(sanitize_filename(title))

    def load_text_file(self) -> None:
        path = filedialog.askopenfilename(
            title="选择英文文章 TXT 文件",
            initialdir=str(BASE_DIR),
            filetypes=[("Text files", "*.txt"), ("All files", "*.*")],
        )
        if not path:
            return

        selected_path = Path(path)
        try:
            text = selected_path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            text = selected_path.read_text(encoding="gbk")

        self.article_text.delete("1.0", "end")
        self.article_text.insert("1.0", text.strip())
        self.title_var.set(sanitize_filename(selected_path.stem))
        self.append_log(f"Loaded article: {selected_path}")

    def clear_text(self) -> None:
        if self.is_generating:
            return
        self.article_text.delete("1.0", "end")
        self.title_var.set("")
        self.status_var.set("准备就绪")

    def validate_inputs(self) -> tuple[str, str, str, str, str] | None:
        text = self.article_text.get("1.0", "end").strip()
        if not text:
            messagebox.showwarning("缺少文章内容", "请先粘贴或加载一篇英文文章。")
            return None

        title = self.title_var.get().strip() or first_non_empty_line(text) or "automotive_article"
        stem = sanitize_filename(title)
        voice = self.voice_var.get().strip()
        rate = self.rate_var.get().strip()
        pitch = self.pitch_var.get().strip()
        volume = self.volume_var.get().strip()

        if not voice:
            messagebox.showwarning("缺少人声", "请填写或选择一个 Edge TTS 人声。")
            return None
        if not validate_rate(rate):
            messagebox.showwarning("语速格式错误", '语速格式应类似 "-13%"、"-20%" 或 "+0%"。')
            return None
        if not validate_pitch(pitch):
            messagebox.showwarning("音高格式错误", '音高格式应类似 "+1Hz"、"+0Hz" 或 "-2Hz"。')
            return None
        if not validate_volume(volume):
            messagebox.showwarning("音量格式错误", '音量格式应类似 "+0%"、"+10%" 或 "-10%"。')
            return None

        return text, stem, voice, rate, pitch, volume

    def start_generation(self) -> None:
        if self.is_generating:
            return

        values = self.validate_inputs()
        if values is None:
            return

        text, stem, voice, rate, pitch, volume = values
        article_path, mp3_path, srt_path = unique_paths(stem)
        article_path.write_text(text + "\n", encoding="utf-8")

        self.is_generating = True
        self.generate_button.configure(state="disabled")
        self.status_var.set("正在生成...")
        self.append_log("")
        self.append_log(f"Saved article: {article_path}")
        self.append_log(f"Output MP3: {mp3_path}")
        self.append_log(f"Output SRT: {srt_path}")
        self.append_log(f"Voice: {voice} | Rate: {rate} | Pitch: {pitch} | Volume: {volume}")

        worker = threading.Thread(
            target=self._generate_worker,
            args=(text, mp3_path, srt_path, voice, rate, pitch, volume),
            daemon=True,
        )
        worker.start()

    def _generate_worker(
        self,
        text: str,
        mp3_path: Path,
        srt_path: Path,
        voice: str,
        rate: str,
        pitch: str,
        volume: str,
    ) -> None:
        def logger(message: str) -> None:
            self.message_queue.put(("log", message))

        try:
            asyncio.run(
                generate_article_files(
                    text,
                    mp3_path,
                    srt_path,
                    voice=voice,
                    rate=rate,
                    pitch=pitch,
                    volume=volume,
                    logger=logger,
                )
            )
        except Exception as exc:
            self.message_queue.put(("error", str(exc)))
            return

        self.message_queue.put(("done", (mp3_path, srt_path)))

    def _poll_messages(self) -> None:
        while True:
            try:
                kind, payload = self.message_queue.get_nowait()
            except queue.Empty:
                break

            if kind == "log":
                self.append_log(str(payload))
            elif kind == "error":
                self.is_generating = False
                self.generate_button.configure(state="normal")
                self.status_var.set("生成失败")
                self.append_log(f"ERROR: {payload}")
                messagebox.showerror(
                    "生成失败",
                    "生成 MP3/SRT 失败。请检查网络、VPN/代理，以及 Edge TTS 服务是否可访问。\n\n"
                    f"错误信息：{payload}",
                )
            elif kind == "done":
                mp3_path, srt_path = payload
                self.is_generating = False
                self.generate_button.configure(state="normal")
                self.status_var.set("生成完成")
                self.last_output_dir = mp3_path.parent
                self.append_log("Generation finished.")
                self.append_log(f"MP3: {mp3_path}")
                self.append_log(f"SRT: {srt_path}")
                messagebox.showinfo("生成完成", f"MP3:\n{mp3_path}\n\nSRT:\n{srt_path}")

        self.after(150, self._poll_messages)

    def open_output_folder(self) -> None:
        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        os.startfile(str(OUTPUT_DIR))


if __name__ == "__main__":
    app = TTSGui()
    app.mainloop()
