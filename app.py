"""Rosetta Spanish Practice Assistant - a local study companion.

This app does not control Rosetta Stone, read its private lesson content, or submit
answers. Enter the phrase you are practicing and your own response; the app checks
them locally and shows feedback in a small always-on-top LED panel.
"""
from __future__ import annotations

import difflib
import json
import queue
import re
import threading
import tkinter as tk
import tkinter.font as tkfont
import webbrowser
from pathlib import Path
from tkinter import messagebox, ttk
import unicodedata

APP_DIR = Path(__file__).resolve().parent
STATS_FILE = APP_DIR / "progress.json"


def normalize(text: str, ignore_accents: bool = False) -> str:
    """Normalize text for comparison without changing its meaning."""
    text = text.strip().lower()
    if ignore_accents:
        text = "".join(
            char for char in unicodedata.normalize("NFD", text)
            if unicodedata.category(char) != "Mn"
        )
    text = "".join(
        char if char.isalnum() or char.isspace() else " "
        for char in text
    )
    return " ".join(text.split())


def compare_answers(expected: str, actual: str, ignore_accents: bool = False) -> dict:
    """Return a transparent local text comparison, not an official Rosetta score."""
    target = normalize(expected, ignore_accents)
    answer = normalize(actual, ignore_accents)
    if not target:
        return {"status": "missing", "percent": 0, "message": "Enter the reference answer first."}
    if not answer:
        return {"status": "missing", "percent": 0, "message": "Type or speak your answer first."}

    ratio = difflib.SequenceMatcher(None, target, answer).ratio()
    percent = round(ratio * 100)
    if target == answer:
        return {"status": "correct", "percent": 100, "message": "CORRECT — ¡Muy bien!"}
    if ratio >= 0.86:
        return {"status": "close", "percent": percent, "message": "VERY CLOSE — check spelling or a small word."}
    return {"status": "incorrect", "percent": percent, "message": "NOT A MATCH — compare your answer and try again."}


def diagnose_answer(expected: str, actual: str, ignore_accents: bool = False) -> str:
    """Explain word-level differences between the reference and the learner's answer."""
    target = normalize(expected, ignore_accents).split()
    answer = normalize(actual, ignore_accents).split()
    if not target or not answer:
        return "Enter both the reference phrase and your answer."
    matcher = difflib.SequenceMatcher(None, target, answer)
    notes = []
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            continue
        if tag == "delete":
            notes.append("Missing word(s): " + " ".join(target[i1:i2]))
        elif tag == "insert":
            notes.append("Extra word(s): " + " ".join(answer[j1:j2]))
        elif tag == "replace":
            notes.append("Check " + " ".join(answer[j1:j2]) + " — reference has " + " ".join(target[i1:i2]))
    if not notes:
        return "No word differences found."
    return "What's different: " + "; ".join(notes) + "."


class PracticeApp:
    BG = "#0b1220"
    PANEL = "#111d2e"
    GREEN = "#51ff9a"
    RED = "#ff647c"
    YELLOW = "#ffd166"
    TEXT = "#e8f0ff"
    MUTED = "#93a4bd"
    THEMES = {"Midnight": ("#0b1220", "#111d2e", "#51ff9a", "#e8f0ff", "#93a4bd", "#17263a", "#06140d"), "Ocean": ("#071b2b", "#10334a", "#55d6ff", "#e8f7ff", "#9bbdce", "#16425c", "#06283a"), "Forest": ("#102018", "#1b3527", "#9be37a", "#eff8e9", "#b0c5a8", "#254633", "#0b2818"), "Sunset": ("#251522", "#40233b", "#ffb36b", "#fff0e8", "#d2aebc", "#583047", "#321627")}

    def __init__(self, root: tk.Tk):
        self.root = root
        self.settings = self.load_settings()
        self.theme_name = self.settings.get("theme", "Midnight")
        if self.theme_name not in self.THEMES:
            self.theme_name = "Midnight"
        self.font_family = self.settings.get("font_family", "Segoe UI")
        self.overlay_opacity = max(0.65, min(1.0, float(self.settings.get("overlay_opacity", 0.96))))
        self.apply_palette()
        self.root.title("Rosetta Spanish Practice Assistant")
        self.root.geometry("780x900")
        self.root.minsize(660, 580)
        self.root.configure(bg=self.BG)
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        self.result_queue: queue.Queue = queue.Queue()
        self.stats = self.load_stats()
        self.overlay_visible = True
        self.ignore_accents = tk.BooleanVar(value=False)

        self.configure_style()
        self.build_main()
        self.build_overlay()
        self.update_stats()
        self.root.after(100, self.poll_queue)

    def apply_palette(self):
        self.BG, self.PANEL, self.GREEN, self.TEXT, self.MUTED, self.FIELD, self.OVERLAY_BG = self.THEMES[self.theme_name]

    def load_settings(self):
        try:
            value = json.loads((APP_DIR / "settings.json").read_text(encoding="utf-8"))
            return value if isinstance(value, dict) else {}
        except (OSError, ValueError):
            return {}

    def save_settings(self):
        data = {"theme": self.theme_name, "font_family": self.font_family, "overlay_opacity": self.overlay_opacity}
        (APP_DIR / "settings.json").write_text(json.dumps(data, indent=2), encoding="utf-8")

    def configure_style(self):
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("TFrame", background=self.BG)
        style.configure("Panel.TFrame", background=self.PANEL)
        style.configure("TLabel", background=self.BG, foreground=self.TEXT, font=(self.font_family, 10))
        style.configure("Title.TLabel", background=self.BG, foreground=self.GREEN, font=(self.font_family, 20, "bold"))
        style.configure("Muted.TLabel", background=self.BG, foreground=self.MUTED)
        style.configure("TButton", font=(self.font_family, 10, "bold"), padding=8)
        style.configure("TCheckbutton", background=self.PANEL, foreground=self.TEXT)

    def load_stats(self):
        try:
            if STATS_FILE.exists():
                data = json.loads(STATS_FILE.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    return {
                        "checked": int(data.get("checked", 0)),
                        "correct": int(data.get("correct", 0)),
                        "streak": int(data.get("streak", 0)),
                        "best_streak": int(data.get("best_streak", 0)),
                    }
        except (OSError, ValueError, TypeError):
            pass
        return {"checked": 0, "correct": 0, "streak": 0, "best_streak": 0}

    def save_stats(self):
        try:
            STATS_FILE.write_text(json.dumps(self.stats, indent=2), encoding="utf-8")
        except OSError:
            self.set_status("Could not save progress file.", self.RED)

    def build_main(self):
        menu = tk.Menu(self.root)
        settings_menu = tk.Menu(menu, tearoff=0)
        settings_menu.add_command(label="Appearance settings...", command=self.open_settings)
        menu.add_cascade(label="Settings", menu=settings_menu)
        self.root.config(menu=menu)
        outer = ttk.Frame(self.root, padding=22)
        outer.pack(fill="both", expand=True)

        ttk.Label(outer, text="ROSETTA SPANISH", style="Title.TLabel").pack(anchor="w")
        ttk.Label(
            outer,
            text="A practice companion • local answer checking • floating LED feedback",
            style="Muted.TLabel",
        ).pack(anchor="w", pady=(2, 18))

        stats = ttk.Frame(outer, style="Panel.TFrame", padding=14)
        stats.pack(fill="x", pady=(0, 16))
        self.stats_label = tk.Label(
            stats, text="", bg=self.PANEL, fg=self.GREEN,
            font=("Consolas", 12, "bold"), anchor="w",
        )
        self.stats_label.pack(fill="x")

        ttk.Label(outer, text="REFERENCE ANSWER (what you're practicing)").pack(anchor="w")
        self.expected = tk.Text(
            outer, height=3, wrap="word", bg=self.FIELD, fg=self.TEXT,
            insertbackground=self.TEXT, relief="flat", font=("Segoe UI", 12),
            padx=10, pady=9,
        )
        self.expected.pack(fill="x", pady=(5, 13))

        ttk.Label(outer, text="YOUR ANSWER").pack(anchor="w")
        self.actual = tk.Text(
            outer, height=3, wrap="word", bg="#17263a", fg=self.TEXT,
            insertbackground=self.TEXT, relief="flat", font=("Segoe UI", 12),
            padx=10, pady=9,
        )
        self.actual.pack(fill="x", pady=(5, 10))

        options = ttk.Frame(outer, style="Panel.TFrame", padding=10)
        options.pack(fill="x", pady=(0, 12))
        ttk.Checkbutton(
            options, text="Ignore accent marks when comparing (á = a)",
            variable=self.ignore_accents,
        ).pack(side="left")
        ttk.Button(options, text="🎙  SPEAK ANSWER", command=self.start_microphone).pack(side="right")

        actions = ttk.Frame(outer)
        actions.pack(fill="x")
        ttk.Button(actions, text="CHECK MY ANSWER", command=self.check_answer).pack(side="left")
        ttk.Button(actions, text="CLEAR", command=self.clear_fields).pack(side="left", padx=8)
        ttk.Button(actions, text="SHOW / HIDE LED", command=self.toggle_overlay).pack(side="right")

        self.feedback = tk.Label(
            outer, text="Ready when you are.", bg=self.BG, fg=self.MUTED,
            font=("Segoe UI", 13, "bold"), anchor="w", justify="left",
        )
        self.feedback.pack(fill="x", pady=(18, 5))
        self.detail = tk.Label(
            outer, text="Enter a reference phrase and your attempt to compare them.",
            bg=self.BG, fg=self.MUTED, font=("Segoe UI", 10), anchor="w",
            justify="left", wraplength=700,
        )
        self.detail.pack(fill="x")
        self.diagnosis = tk.Label(
            outer, text="", bg=self.BG, fg=self.YELLOW, font=("Segoe UI", 10),
            anchor="w", justify="left", wraplength=700,
        )
        self.diagnosis.pack(fill="x", pady=(8, 0))


        choice_box = tk.LabelFrame(
            outer, text=" MULTIPLE-CHOICE AI HELPER ", bg=self.PANEL, fg=self.GREEN,
            font=("Segoe UI", 10, "bold"), padx=10, pady=8,
        )
        choice_box.pack(fill="both", expand=True, pady=(14, 0))
        tk.Label(choice_box, text="Paste the question and choices here:", bg=self.PANEL,
                 fg=self.TEXT, font=("Segoe UI", 9)).pack(anchor="w")
        self.choice_question = tk.Entry(
            choice_box, bg="#17263a", fg=self.TEXT, insertbackground=self.TEXT,
            relief="flat", font=("Segoe UI", 10),
        )
        self.choice_question.pack(fill="x", pady=(4, 6))
        self.choice_options = tk.Text(
            choice_box, height=4, wrap="word", bg="#17263a", fg=self.TEXT,
            insertbackground=self.TEXT, relief="flat", font=("Segoe UI", 10),
            padx=8, pady=6,
        )
        self.choice_options.pack(fill="x", pady=(0, 7))
        choice_actions = tk.Frame(choice_box, bg=self.PANEL)
        choice_actions.pack(fill="x")
        ttk.Button(choice_actions, text="COPY QUESTION + OPEN CHATGPT",
                   command=self.open_choice_helper).pack(side="left")
        tk.Label(choice_box, text="Paste ChatGPT's explanation below to show it in the LED:",
                 bg=self.PANEL, fg=self.MUTED, font=("Segoe UI", 9)).pack(anchor="w", pady=(8, 3))
        self.ai_explanation = tk.Text(
            choice_box, height=2, wrap="word", bg="#17263a", fg=self.TEXT,
            insertbackground=self.TEXT, relief="flat", font=("Segoe UI", 10),
            padx=8, pady=6,
        )
        self.ai_explanation.pack(fill="x")
        ttk.Button(choice_box, text="SHOW EXPLANATION IN FLOATING LED",
                   command=self.show_ai_explanation).pack(anchor="e", pady=(6, 0))

        note = (
            "Note: this is a study aid, not an official Rosetta Stone score. "
            "It only checks text you provide; it does not read, answer, or submit lessons."
        )
        tk.Label(outer, text=note, bg=self.BG, fg=self.MUTED, wraplength=700,
                 justify="left", font=("Segoe UI", 9)).pack(anchor="w", side="bottom", pady=(18, 0))

    def open_settings(self):
        dialog = tk.Toplevel(self.root)
        dialog.title("Appearance Settings")
        dialog.configure(bg=self.PANEL)
        dialog.transient(self.root)
        dialog.grab_set()
        body = tk.Frame(dialog, bg=self.PANEL, padx=18, pady=16)
        body.pack(fill="both", expand=True)
        tk.Label(body, text="COLOR THEME", bg=self.PANEL, fg=self.TEXT).pack(anchor="w")
        theme_var = tk.StringVar(value=self.theme_name)
        ttk.Combobox(body, textvariable=theme_var, values=list(self.THEMES), state="readonly").pack(fill="x", pady=(4, 12))
        tk.Label(body, text="FONT", bg=self.PANEL, fg=self.TEXT).pack(anchor="w")
        font_var = tk.StringVar(value=self.font_family)
        fonts = ["Segoe UI", "Arial", "Calibri", "Consolas", "Verdana", "Georgia", "Trebuchet MS"]
        ttk.Combobox(body, textvariable=font_var, values=fonts, state="readonly").pack(fill="x", pady=(4, 12))
        tk.Label(body, text="FLOATING PANEL OPACITY", bg=self.PANEL, fg=self.TEXT).pack(anchor="w")
        opacity_var = tk.DoubleVar(value=self.overlay_opacity)
        tk.Scale(body, variable=opacity_var, from_=0.65, to=1.0, resolution=0.05, orient="horizontal", bg=self.PANEL, fg=self.TEXT, troughcolor=self.FIELD, highlightthickness=0).pack(fill="x")
        def apply():
            old = {"#0b1220": self.BG, "#111d2e": self.PANEL, "#51ff9a": self.GREEN, "#e8f0ff": self.TEXT, "#93a4bd": self.MUTED, "#17263a": self.FIELD, "#06140d": self.OVERLAY_BG}
            self.theme_name = theme_var.get()
            self.font_family = font_var.get()
            self.overlay_opacity = float(opacity_var.get())
            self.apply_palette()
            self.root.configure(bg=self.BG)
            self.overlay.configure(bg=self.OVERLAY_BG)
            self.overlay.attributes("-alpha", self.overlay_opacity)
            self.refresh_widget_styles(self.root, old)
            self.refresh_widget_styles(self.overlay, old)
            self.configure_style()
            self.save_settings()
            dialog.destroy()
        buttons = tk.Frame(body, bg=self.PANEL)
        buttons.pack(fill="x", pady=(12, 0))
        ttk.Button(buttons, text="CANCEL", command=dialog.destroy).pack(side="right")
        ttk.Button(buttons, text="SAVE", command=apply).pack(side="right", padx=8)

    def refresh_widget_styles(self, parent, old):
        for widget in parent.winfo_children():
            for option in ("bg", "background", "fg", "foreground", "insertbackground"):
                try:
                    value = widget.cget(option)
                    if value in old:
                        new_value = {"#0b1220": self.BG, "#111d2e": self.PANEL, "#51ff9a": self.GREEN, "#e8f0ff": self.TEXT, "#93a4bd": self.MUTED, "#17263a": self.FIELD, "#06140d": self.OVERLAY_BG}[value]
                        widget.configure(**{option: new_value})
                except (tk.TclError, TypeError):
                    pass
            try:
                font_obj = tkfont.Font(root=self.root, font=widget.cget("font"))
                font_obj.configure(family=self.font_family)
                widget.configure(font=font_obj)
            except (tk.TclError, TypeError):
                pass
            self.refresh_widget_styles(widget, old)

    def build_overlay(self):
        self.overlay = tk.Toplevel(self.root)
        self.overlay.title("Spanish LED")
        self.overlay.configure(bg=self.OVERLAY_BG)
        self.overlay.attributes("-topmost", True)
        self.overlay.attributes("-alpha", self.overlay_opacity)
        self.overlay.resizable(False, False)
        self.overlay.geometry("340x190")
        self.position_overlay()
        self.overlay.protocol("WM_DELETE_WINDOW", self.toggle_overlay)

        border = tk.Frame(self.overlay, bg=self.GREEN, padx=2, pady=2)
        border.pack(fill="both", expand=True)
        inside = tk.Frame(border, bg=self.OVERLAY_BG, padx=13, pady=10)
        inside.pack(fill="both", expand=True)
        tk.Label(inside, text="ROSETTA • SPANISH", bg=self.OVERLAY_BG, fg=self.MUTED,
                 font=("Consolas", 9, "bold")).pack(anchor="w")
        self.led_status = tk.Label(
            inside, text="READY", bg=self.OVERLAY_BG, fg=self.GREEN,
            font=("Consolas", 22, "bold"),
        )
        self.led_status.pack(anchor="w", pady=(4, 0))
        self.led_detail = tk.Label(
            inside, text="Waiting for an answer", bg=self.OVERLAY_BG, fg=self.TEXT,
            font=("Consolas", 9), wraplength=300, justify="left",
        )
        self.led_detail.pack(anchor="w", pady=(1, 0))

    def position_overlay(self):
        self.root.update_idletasks()
        width = 340
        x = self.root.winfo_screenwidth() - width - 22
        y = 24
        self.overlay.geometry(f"{width}x190+{x}+{y}")

    def set_led(self, status: str, detail: str, color: str):
        if not self.overlay.winfo_exists():
            return
        labels = {"correct": "CORRECT ✓", "close": "ALMOST", "incorrect": "TRY AGAIN", "missing": "READY"}
        self.led_status.config(text=labels.get(status, "READY"), fg=color)
        self.led_detail.config(text=detail[:220])
        self.overlay.configure(bg=color)
        for child in self.overlay.winfo_children():
            child.configure(bg=color)

    def check_answer(self):
        expected = self.expected.get("1.0", "end").strip()
        actual = self.actual.get("1.0", "end").strip()
        result = compare_answers(expected, actual, self.ignore_accents.get())

        if result["status"] == "missing":
            self.set_status(result["message"], self.YELLOW)
            self.set_led("missing", result["message"], self.YELLOW)
            self.diagnosis.config(text=result["message"], fg=self.YELLOW)
            return

        self.stats["checked"] += 1
        if result["status"] == "correct":
            self.stats["correct"] += 1
            self.stats["streak"] += 1
            self.stats["best_streak"] = max(self.stats["best_streak"], self.stats["streak"])
            color = self.GREEN
        elif result["status"] == "close":
            self.stats["streak"] = 0
            color = self.YELLOW
        else:
            self.stats["streak"] = 0
            color = self.RED

        self.save_stats()
        self.update_stats()
        self.set_status(result["message"], color)
        self.detail.config(
            text=f"Text match: {result['percent']}% • Reference: {expected} • Your answer: {actual}"
        )
        explanation = diagnose_answer(expected, actual, self.ignore_accents.get())
        self.diagnosis.config(text=explanation, fg=color)
        self.set_led(result["status"], explanation, color)

    def set_status(self, message: str, color: str):
        self.feedback.config(text=message, fg=color)

    def update_stats(self):
        accuracy = round(self.stats["correct"] / self.stats["checked"] * 100) if self.stats["checked"] else 0
        self.stats_label.config(
            text=f"CHECKED  {self.stats['checked']}     CORRECT  {self.stats['correct']}     "
                 f"TEXT ACCURACY  {accuracy}%     STREAK  {self.stats['streak']}     "
                 f"BEST  {self.stats['best_streak']}"
        )

    def clear_fields(self):
        self.expected.delete("1.0", "end")
        self.actual.delete("1.0", "end")
        self.set_status("Ready when you are.", self.MUTED)
        self.detail.config(text="Enter a reference phrase and your attempt to compare them.")
        self.diagnosis.config(text="")
        self.set_led("missing", "Waiting for an answer", self.GREEN)

    def toggle_overlay(self):
        if self.overlay_visible:
            self.overlay.withdraw()
            self.overlay_visible = False
        else:
            self.overlay.deiconify()
            self.overlay.attributes("-topmost", True)
            self.position_overlay()
            self.overlay_visible = True


    def open_choice_helper(self):
        question = self.choice_question.get().strip()
        choices = self.choice_options.get("1.0", "end").strip()
        if not question or not choices:
            self.set_status("Enter the question and answer choices first.", self.YELLOW)
            return
        prompt = (
            "Help me learn this Spanish exercise. Identify the best answer, explain "
            "the grammar or vocabulary clue, and briefly explain why the other choices "
            "do not fit. If there is not enough context, say so instead of guessing.\n\n"
            f"Question: {question}\nChoices:\n{choices}"
        )
        prompt_window = tk.Toplevel(self.root)
        prompt_window.title("Spanish Study Prompt")
        prompt_window.configure(bg=self.PANEL)
        prompt_window.geometry("540x390")
        tk.Label(prompt_window, text="Clipboard-free prompt preview. If Rosetta Stone blocks copying, read this and type the question and choices into ChatGPT manually.", bg=self.PANEL, fg=self.TEXT, wraplength=500, justify="left").pack(anchor="w", padx=12, pady=10)
        prompt_box = tk.Text(prompt_window, wrap="word", bg=self.FIELD, fg=self.TEXT, insertbackground=self.TEXT, relief="flat", padx=10, pady=8)
        prompt_box.pack(fill="both", expand=True, padx=12, pady=(0, 10))
        prompt_box.insert("1.0", prompt)
        prompt_box.focus_set()
        ttk.Button(prompt_window, text="OPEN CHATGPT", command=lambda: webbrowser.open("https://chatgpt.com/")).pack(anchor="e", padx=12, pady=(0, 12))
        self.set_status("Study prompt opened in its own window.", self.GREEN)
        self.set_led("missing", "Study prompt is ready in its own window.", self.GREEN)

    def show_ai_explanation(self):
        explanation = self.ai_explanation.get("1.0", "end").strip()
        if not explanation:
            self.set_status("Paste an explanation first.", self.YELLOW)
            return
        self.set_led("close", explanation, self.YELLOW)
        self.set_status("Explanation displayed in the floating LED.", self.GREEN)

    def start_microphone(self):
        try:
            import speech_recognition as sr
        except ImportError:
            messagebox.showinfo(
                "Microphone setup",
                "Voice input is optional. Install it by opening Command Prompt in this "
                "folder and running:\n\npip install -r requirements.txt",
            )
            return

        self.set_status("Listening for Spanish… speak clearly.", self.YELLOW)
        self.set_led("missing", "Listening for your answer…", self.YELLOW)

        def listen():
            recognizer = sr.Recognizer()
            try:
                with sr.Microphone() as source:
                    recognizer.adjust_for_ambient_noise(source, duration=0.5)
                    audio = recognizer.listen(source, timeout=5, phrase_time_limit=12)
                spoken = recognizer.recognize_google(audio, language="es-ES")
                self.result_queue.put(("success", spoken))
            except sr.WaitTimeoutError:
                self.result_queue.put(("error", "No speech detected. Try again."))
            except sr.UnknownValueError:
                self.result_queue.put(("error", "I couldn't understand that. Try speaking again."))
            except sr.RequestError:
                self.result_queue.put(("error", "Speech service unavailable. Check your internet connection."))
            except Exception as exc:
                self.result_queue.put(("error", f"Microphone issue: {exc}"))

        threading.Thread(target=listen, daemon=True).start()

    def poll_queue(self):
        try:
            while True:
                kind, value = self.result_queue.get_nowait()
                if kind == "success":
                    self.actual.delete("1.0", "end")
                    self.actual.insert("1.0", value)
                    self.set_status("Speech recognized. Press CHECK MY ANSWER.", self.GREEN)
                    self.set_led("missing", "Speech captured — ready to check", self.GREEN)
                else:
                    self.set_status(value, self.RED)
                    self.set_led("missing", value, self.RED)
        except queue.Empty:
            pass
        if self.root.winfo_exists():
            self.root.after(100, self.poll_queue)

    def close(self):
        try:
            self.save_stats()
            self.overlay.destroy()
        except tk.TclError:
            pass
        self.root.destroy()


def main():
    root = tk.Tk()
    PracticeApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
