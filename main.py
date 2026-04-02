import os
import math
import wave
import struct
import random
import tempfile
import statistics
import time
from dataclasses import dataclass

import tkinter as tk
from tkinter import ttk
import tkinter.font as tkFont

from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure

try:
    from pygame import mixer
    PYGAME_AVAILABLE = True
except Exception:
    PYGAME_AVAILABLE = False


BG = "pink1"
FG = "deeppink4"


@dataclass
class TrialRecord:
    test_id: str
    test_name: str
    trial_no: int
    stimulus: str
    expected: str
    response: str
    correct: bool
    rt_ms: float | None
    note: str = ""


class PsychomotorApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Tester sprawności psychomotorycznej")
        self.geometry("1280x860")
        self.configure(bg=BG)

        self.font_title = tkFont.Font(family="Helvetica", size=34, weight="bold")
        self.font_subtitle = tkFont.Font(family="Helvetica", size=22, weight="bold")
        self.font_text = tkFont.Font(family="Helvetica", size=16)
        self.font_button = tkFont.Font(family="Helvetica", size=18, weight="bold")
        self.font_small = tkFont.Font(family="Helvetica", size=12)

        self.main = tk.Frame(self, bg=BG)
        self.main.pack(fill="both", expand=True, padx=20, pady=20)

        self.tests = [
            {
                "id": "audio_simple",
                "name": "Test 1/5 – Prosty czas reakcji na bodziec akustyczny",
                "intro": (
                    "Po losowym czasie usłyszysz sygnał dźwiękowy.\n"
                    "Naciśnij SPACJĘ jak najszybciej po usłyszeniu dźwięku."
                ),
                "practice_trials": 2,
                "real_trials": 7,
            },
            {
                "id": "visual_simple",
                "name": "Test 2/5 – Prosty czas reakcji na bodziec optyczny",
                "intro": (
                    "Po losowym czasie na ekranie pojawi się zielone koło.\n"
                    "Naciśnij SPACJĘ jak najszybciej po pojawieniu się bodźca."
                ),
                "practice_trials": 2,
                "real_trials": 7,
            },
            {
                "id": "visual_choice",
                "name": "Test 3/5 – Złożony czas reakcji (wybór reakcji)",
                "intro": (
                    "Po losowym czasie pojawi się koło w jednym z dwóch kolorów.\n"
                    "Naciśnij A dla zielonego koła oraz L dla czerwonego koła."
                ),
                "practice_trials": 2,
                "real_trials": 8,
            },
            {
                "id": "visual_selective",
                "name": "Test 4/5 – Selekcja bodźca",
                "intro": (
                    "Na ekranie pojawi się jeden symbol.\n"
                    "Reaguj tylko wtedy, gdy pojawi się gwiazda ★ – naciśnij SPACJĘ.\n"
                    "Pozostałe symbole zignoruj."
                ),
                "practice_trials": 2,
                "real_trials": 8,
            },
            {
                "id": "mouse_symbols",
                "name": "Test 5/5 – Wybór symbolu myszką",
                "intro": (
                    "Na ekranie pojawi się polecenie oraz pięć symboli.\n"
                    "Kliknij myszką symbol wskazany w poleceniu tak szybko, jak potrafisz."
                ),
                "practice_trials": 2,
                "real_trials": 7,
            },
        ]

        self.results: list[TrialRecord] = []
        self.current_test_index = 0
        self.phase = None
        self.total_trials = 0
        self.trial_no = 0
        self.current_trial = None
        self.stimulus_presented = False
        self.response_registered = False
        self.trial_start_time = None
        self.phase_records: list[TrialRecord] = []
        self.mouse_buttons = []
        self.active_timeout_id = None
        self.active_present_id = None

        self.sound_ok = False
        self.beep_sound = None
        self.init_sound()

        self.bind("<Key>", self.on_key_press)
        self.protocol("WM_DELETE_WINDOW", self.on_close)

        self.show_home()

    def on_close(self):
        try:
            if PYGAME_AVAILABLE:
                mixer.quit()
        except Exception:
            pass
        self.destroy()

    def init_sound(self):
        if not PYGAME_AVAILABLE:
            return
        try:
            mixer.pre_init(44100, -16, 1, 512)
            mixer.init()
            beep_path = self.create_beep_file()
            self.beep_sound = mixer.Sound(beep_path)
            self.beep_sound.set_volume(0.7)
            self.sound_ok = True
        except Exception:
            self.sound_ok = False

    def create_beep_file(self):
        path = os.path.join(tempfile.gettempdir(), "psychomotor_beep.wav")
        if os.path.exists(path):
            return path

        sample_rate = 44100
        duration = 0.16
        frequency = 880
        amplitude = 16000
        n_samples = int(sample_rate * duration)

        with wave.open(path, "w") as wav_file:
            wav_file.setnchannels(1)
            wav_file.setsampwidth(2)
            wav_file.setframerate(sample_rate)
            frames = []
            for i in range(n_samples):
                value = int(amplitude * math.sin(2 * math.pi * frequency * i / sample_rate))
                frames.append(struct.pack("<h", value))
            wav_file.writeframes(b"".join(frames))

        return path

    def clear_main(self):
        for widget in self.main.winfo_children():
            widget.destroy()

    def cancel_scheduled(self):
        if self.active_timeout_id is not None:
            try:
                self.after_cancel(self.active_timeout_id)
            except Exception:
                pass
            self.active_timeout_id = None

        if self.active_present_id is not None:
            try:
                self.after_cancel(self.active_present_id)
            except Exception:
                pass
            self.active_present_id = None

    def show_home(self):
        self.cancel_scheduled()
        self.clear_main()

        tk.Label(
            self.main,
            text="Tester sprawności psychomotorycznej",
            font=self.font_title,
            bg=BG,
            fg=FG,
        ).pack(pady=(20, 30))

        start_info = (
            "Aplikacja wykonuje serię testów badających prosty i złożony czas reakcji\n"
            "na bodźce optyczne i akustyczne. Każdy test zawiera instrukcję, trening\n"
            "oraz test właściwy. Wyniki końcowe są prezentowane liczbowo i graficznie."
        )
        tk.Label(
            self.main,
            text=start_info,
            font=self.font_text,
            bg=BG,
            fg=FG,
            justify="center",
        ).pack(pady=10)

        sound_msg = "Dźwięk: aktywny" if self.sound_ok else "Dźwięk: niedostępny – aplikacja użyje sygnału systemowego"
        tk.Label(
            self.main,
            text=sound_msg,
            font=self.font_small,
            bg=BG,
            fg=FG,
        ).pack(pady=(0, 25))

        tk.Button(
            self.main,
            text="ROZPOCZNIJ BADANIE",
            command=self.start_battery,
            font=self.font_button,
            bg=FG,
            fg="white",
            width=22,
            height=2,
        ).pack(pady=10)

    def start_battery(self):
        self.results.clear()
        self.current_test_index = 0
        self.show_test_intro()

    def show_test_intro(self):
        self.cancel_scheduled()
        self.clear_main()
        test = self.tests[self.current_test_index]

        tk.Label(
            self.main,
            text=test["name"],
            font=self.font_subtitle,
            bg=BG,
            fg=FG,
            wraplength=1100,
            justify="center",
        ).pack(pady=(20, 20))

        tk.Label(
            self.main,
            text=test["intro"],
            font=self.font_text,
            bg=BG,
            fg=FG,
            wraplength=1050,
            justify="center",
        ).pack(pady=(0, 20))

        training_text = (
            f"Najpierw uruchomi się faza treningowa ({test['practice_trials']} próby),\n"
            f"a następnie test właściwy ({test['real_trials']} prób)."
        )
        tk.Label(
            self.main,
            text=training_text,
            font=self.font_text,
            bg=BG,
            fg=FG,
            justify="center",
        ).pack(pady=(0, 30))

        tk.Button(
            self.main,
            text="START TRENINGU",
            command=lambda: self.start_phase("practice"),
            font=self.font_button,
            bg=FG,
            fg="white",
            width=18,
            height=2,
        ).pack()

    def start_phase(self, phase: str):
        self.cancel_scheduled()
        self.clear_main()

        self.phase = phase
        self.phase_records = []
        self.trial_no = 0
        test = self.tests[self.current_test_index]
        self.total_trials = test["practice_trials"] if phase == "practice" else test["real_trials"]

        phase_label = "FAZA TRENINGOWA" if phase == "practice" else "TEST WŁAŚCIWY"
        note = (
            "Ćwiczenie bez oceny. Zapoznaj się z przebiegiem zadania."
            if phase == "practice"
            else "Wyniki z tej fazy zostaną zapisane do raportu końcowego."
        )

        tk.Label(
            self.main,
            text=test["name"],
            font=self.font_subtitle,
            bg=BG,
            fg=FG,
            wraplength=1100,
            justify="center",
        ).pack(pady=(10, 10))

        tk.Label(
            self.main,
            text=phase_label,
            font=self.font_subtitle,
            bg=BG,
            fg=FG,
        ).pack(pady=(0, 8))

        tk.Label(
            self.main,
            text=note,
            font=self.font_small,
            bg=BG,
            fg=FG,
            justify="center",
        ).pack(pady=(0, 20))

        self.status_label = tk.Label(
            self.main,
            text="Kliknij przycisk poniżej, aby rozpocząć.",
            font=self.font_text,
            bg=BG,
            fg=FG,
        )
        self.status_label.pack(pady=(0, 10))

        self.progress_label = tk.Label(
            self.main,
            text=f"Próba 0 / {self.total_trials}",
            font=self.font_text,
            bg=BG,
            fg=FG,
        )
        self.progress_label.pack(pady=(0, 20))

        self.instruction_label = tk.Label(
            self.main,
            text=self.get_runtime_instruction(test["id"]),
            font=self.font_text,
            bg=BG,
            fg=FG,
            justify="center",
            wraplength=1050,
        )
        self.instruction_label.pack(pady=(0, 10))

        self.trial_area = tk.Frame(self.main, bg=BG, height=420)
        self.trial_area.pack(fill="both", expand=True, pady=10)
        self.trial_area.pack_propagate(False)

        self.feedback_label = tk.Label(
            self.main,
            text="",
            font=self.font_text,
            bg=BG,
            fg=FG,
        )
        self.feedback_label.pack(pady=(10, 20))

        tk.Button(
            self.main,
            text="START",
            command=self.prepare_next_trial,
            font=self.font_button,
            bg=FG,
            fg="white",
            width=12,
            height=2,
        ).pack()

    def get_runtime_instruction(self, test_id: str):
        mapping = {
            "audio_simple": "Instrukcja: po sygnale dźwiękowym naciśnij SPACJĘ.",
            "visual_simple": "Instrukcja: gdy pojawi się zielone koło, naciśnij SPACJĘ.",
            "visual_choice": "Instrukcja: A dla zielonego, L dla czerwonego.",
            "visual_selective": "Instrukcja: reaguj tylko na ★. Inne symbole ignoruj.",
            "mouse_symbols": "Instrukcja: kliknij symbol wskazany w poleceniu.",
        }
        return mapping[test_id]

    def prepare_next_trial(self):
        self.cancel_scheduled()

        if self.trial_no >= self.total_trials:
            self.finish_phase()
            return

        self.trial_no += 1
        self.stimulus_presented = False
        self.response_registered = False
        self.trial_start_time = None
        self.current_trial = self.generate_trial(self.tests[self.current_test_index]["id"])
        self.clear_trial_area()

        self.progress_label.config(text=f"Próba {self.trial_no} / {self.total_trials}")
        self.feedback_label.config(text="")
        self.status_label.config(text="Przygotuj się...")
        self.instruction_label.config(text=self.get_runtime_instruction(self.current_trial["test_id"]))

        delay_ms = random.randint(1200, 2600)
        self.active_present_id = self.after(delay_ms, self.present_stimulus)

    def clear_trial_area(self):
        for widget in self.trial_area.winfo_children():
            widget.destroy()
        self.mouse_buttons = []

    def generate_trial(self, test_id: str):
        if test_id == "audio_simple":
            return {
                "test_id": test_id,
                "stimulus": "Sygnał dźwiękowy",
                "expected": "space",
                "timeout_ms": 2000,
            }

        if test_id == "visual_simple":
            return {
                "test_id": test_id,
                "stimulus": "Zielone koło",
                "expected": "space",
                "timeout_ms": 2000,
            }

        if test_id == "visual_choice":
            color_name, color_hex, expected = random.choice(
                [("zielone koło", "green3", "a"), ("czerwone koło", "red3", "l")]
            )
            return {
                "test_id": test_id,
                "stimulus": color_name,
                "color": color_hex,
                "expected": expected,
                "timeout_ms": 2200,
            }

        if test_id == "visual_selective":
            symbol = random.choice(["★", "▲", "●", "■"])
            expected = "space" if symbol == "★" else "brak reakcji"
            return {
                "test_id": test_id,
                "stimulus": f"Symbol {symbol}",
                "symbol": symbol,
                "expected": expected,
                "timeout_ms": 1500,
            }

        symbols = ["★", "▲", "●", "■", "◆"]
        target = random.choice(symbols)
        options = symbols.copy()
        random.shuffle(options)
        return {
            "test_id": test_id,
            "stimulus": f"Kliknij: {target}",
            "target": target,
            "options": options,
            "expected": target,
            "timeout_ms": 3500,
        }

    def present_stimulus(self):
        self.active_present_id = None
        self.stimulus_presented = True
        self.trial_start_time = time.perf_counter()
        self.status_label.config(text="Bodziec aktywny")
        self.clear_trial_area()

        test_id = self.current_trial["test_id"]

        if test_id == "audio_simple":
            self.play_beep()
            tk.Label(
                self.trial_area,
                text="● SYGNAŁ DŹWIĘKOWY ●",
                font=self.font_subtitle,
                bg=BG,
                fg=FG,
            ).pack(expand=True)

        elif test_id == "visual_simple":
            canvas = tk.Canvas(self.trial_area, width=320, height=320, bg=BG, highlightthickness=0)
            canvas.pack(expand=True)
            canvas.create_oval(60, 60, 260, 260, fill="green3", outline="green4", width=6)

        elif test_id == "visual_choice":
            canvas = tk.Canvas(self.trial_area, width=320, height=320, bg=BG, highlightthickness=0)
            canvas.pack(expand=True)
            canvas.create_oval(60, 60, 260, 260, fill=self.current_trial["color"], outline=self.current_trial["color"], width=6)

        elif test_id == "visual_selective":
            tk.Label(
                self.trial_area,
                text=self.current_trial["symbol"],
                font=tkFont.Font(family="Helvetica", size=100, weight="bold"),
                bg=BG,
                fg=FG,
            ).pack(expand=True)

        elif test_id == "mouse_symbols":
            tk.Label(
                self.trial_area,
                text=f"Kliknij symbol: {self.current_trial['target']}",
                font=self.font_subtitle,
                bg=BG,
                fg=FG,
            ).pack(pady=(10, 25))

            row = tk.Frame(self.trial_area, bg=BG)
            row.pack(expand=True)

            for symbol in self.current_trial["options"]:
                btn = tk.Button(
                    row,
                    text=symbol,
                    font=tkFont.Font(family="Helvetica", size=40, weight="bold"),
                    width=3,
                    command=lambda s=symbol: self.on_mouse_choice(s),
                    bg="white",
                    fg=FG,
                    activebackground="misty rose",
                )
                btn.pack(side="left", padx=10)
                self.mouse_buttons.append(btn)

        if test_id == "visual_selective" and self.current_trial["expected"] == "brak reakcji":
            self.active_timeout_id = self.after(
                self.current_trial["timeout_ms"],
                self.finish_ignore_trial_correctly,
            )
        else:
            self.active_timeout_id = self.after(
                self.current_trial["timeout_ms"],
                self.handle_timeout,
            )

    def play_beep(self):
        try:
            if self.sound_ok and self.beep_sound is not None:
                self.beep_sound.play()
            else:
                self.bell()
        except Exception:
            self.bell()

    def on_key_press(self, event):
        if self.phase not in {"practice", "real"}:
            return

        test_id = self.tests[self.current_test_index]["id"]
        key = event.keysym.lower()

        if test_id == "mouse_symbols":
            return

        if key not in {"space", "a", "l"}:
            return

        if not self.stimulus_presented:
            self.feedback_label.config(text="Za wcześnie.")
            return

        if self.response_registered:
            return

        self.response_registered = True
        self.cancel_timeout_only()

        rt_ms = (time.perf_counter() - self.trial_start_time) * 1000
        expected = self.current_trial["expected"]

        if expected == "brak reakcji":
            record = TrialRecord(
                test_id=test_id,
                test_name=self.tests[self.current_test_index]["name"],
                trial_no=self.trial_no,
                stimulus=self.current_trial["stimulus"],
                expected=expected,
                response=key,
                correct=False,
                rt_ms=rt_ms,
                note="Fałszywy alarm",
            )
            feedback = f"Fałszywy alarm: {rt_ms:.0f} ms"

        elif key == expected:
            record = TrialRecord(
                test_id=test_id,
                test_name=self.tests[self.current_test_index]["name"],
                trial_no=self.trial_no,
                stimulus=self.current_trial["stimulus"],
                expected=expected,
                response=key,
                correct=True,
                rt_ms=rt_ms,
                note="Poprawna reakcja",
            )
            feedback = f"Poprawnie: {rt_ms:.0f} ms"

        else:
            record = TrialRecord(
                test_id=test_id,
                test_name=self.tests[self.current_test_index]["name"],
                trial_no=self.trial_no,
                stimulus=self.current_trial["stimulus"],
                expected=expected,
                response=key,
                correct=False,
                rt_ms=rt_ms,
                note="Błędny klawisz",
            )
            feedback = f"Błędna odpowiedź: {rt_ms:.0f} ms"

        self.finish_trial(record, feedback)

    def on_mouse_choice(self, symbol: str):
        if self.phase not in {"practice", "real"}:
            return
        if not self.stimulus_presented or self.response_registered:
            return

        self.response_registered = True
        self.cancel_timeout_only()

        rt_ms = (time.perf_counter() - self.trial_start_time) * 1000
        expected = self.current_trial["expected"]
        correct = symbol == expected

        record = TrialRecord(
            test_id="mouse_symbols",
            test_name=self.tests[self.current_test_index]["name"],
            trial_no=self.trial_no,
            stimulus=self.current_trial["stimulus"],
            expected=expected,
            response=symbol,
            correct=correct,
            rt_ms=rt_ms,
            note="Poprawny klik" if correct else "Błędny klik",
        )
        feedback = ("Poprawnie" if correct else "Błąd") + f": {rt_ms:.0f} ms"
        self.finish_trial(record, feedback)

    def finish_ignore_trial_correctly(self):
        self.active_timeout_id = None
        if self.response_registered:
            return

        self.response_registered = True
        record = TrialRecord(
            test_id="visual_selective",
            test_name=self.tests[self.current_test_index]["name"],
            trial_no=self.trial_no,
            stimulus=self.current_trial["stimulus"],
            expected="brak reakcji",
            response="brak",
            correct=True,
            rt_ms=None,
            note="Prawidłowe zignorowanie bodźca",
        )
        self.finish_trial(record, "Prawidłowo zignorowano bodziec")

    def handle_timeout(self):
        self.active_timeout_id = None
        if self.response_registered:
            return

        self.response_registered = True
        test_id = self.current_trial["test_id"]
        record = TrialRecord(
            test_id=test_id,
            test_name=self.tests[self.current_test_index]["name"],
            trial_no=self.trial_no,
            stimulus=self.current_trial["stimulus"],
            expected=self.current_trial["expected"],
            response="brak",
            correct=False,
            rt_ms=None,
            note="Brak reakcji w limicie czasu",
        )
        self.finish_trial(record, "Brak reakcji")

    def cancel_timeout_only(self):
        if self.active_timeout_id is not None:
            try:
                self.after_cancel(self.active_timeout_id)
            except Exception:
                pass
            self.active_timeout_id = None

    def finish_trial(self, record: TrialRecord, feedback: str):
        self.phase_records.append(record)
        self.feedback_label.config(text=feedback)
        self.status_label.config(text="Zarejestrowano odpowiedź")
        self.stimulus_presented = False

        if self.phase == "real":
            self.results.append(record)

        self.after(850, self.prepare_next_trial)

    def finish_phase(self):
        self.cancel_scheduled()
        self.clear_main()

        test = self.tests[self.current_test_index]
        phase_title = "Trening zakończony" if self.phase == "practice" else "Test zakończony"

        tk.Label(
            self.main,
            text=test["name"],
            font=self.font_subtitle,
            bg=BG,
            fg=FG,
            wraplength=1100,
            justify="center",
        ).pack(pady=(10, 15))

        tk.Label(
            self.main,
            text=phase_title,
            font=self.font_subtitle,
            bg=BG,
            fg=FG,
        ).pack(pady=(0, 20))

        summary_text = self.build_phase_summary(self.phase_records, training=(self.phase == "practice"))
        tk.Label(
            self.main,
            text=summary_text,
            font=self.font_text,
            bg=BG,
            fg=FG,
            justify="left",
        ).pack(pady=(0, 25))

        if self.phase == "practice":
            btn_text = "PRZEJDŹ DO TESTU WŁAŚCIWEGO"
            btn_cmd = lambda: self.start_phase("real")
        else:
            last_test = self.current_test_index == len(self.tests) - 1
            btn_text = "POKAŻ RAPORT KOŃCOWY" if last_test else "NASTĘPNY TEST"
            btn_cmd = self.advance_to_next_step

        tk.Button(
            self.main,
            text=btn_text,
            command=btn_cmd,
            font=self.font_button,
            bg=FG,
            fg="white",
            width=24,
            height=2,
        ).pack()

    def build_phase_summary(self, records, training=False):
        if not records:
            return "Brak danych."

        correct_records = [r for r in records if r.correct]
        rt_values = [r.rt_ms for r in correct_records if r.rt_ms is not None]
        correct_count = sum(1 for r in records if r.correct)
        incorrect_count = len(records) - correct_count

        lines = [
            f"Liczba prób: {len(records)}",
            f"Odpowiedzi poprawne: {correct_count}",
            f"Odpowiedzi błędne / brak reakcji: {incorrect_count}",
        ]

        if rt_values:
            lines.extend(
                [
                    f"Średni czas reakcji: {statistics.mean(rt_values):.0f} ms",
                    f"Najlepszy wynik: {min(rt_values):.0f} ms",
                    f"Najgorszy wynik: {max(rt_values):.0f} ms",
                ]
            )

        if training:
            lines.append("\nWyniki treningu nie są zapisywane do raportu końcowego.")

        return "\n".join(lines)

    def advance_to_next_step(self):
        self.current_test_index += 1
        if self.current_test_index >= len(self.tests):
            self.show_final_report()
        else:
            self.show_test_intro()

    def show_final_report(self):
        self.cancel_scheduled()
        self.clear_main()

        tk.Label(
            self.main,
            text="Raport końcowy z badania",
            font=self.font_title,
            bg=BG,
            fg=FG,
        ).pack(pady=(10, 20))

        synthetic_text = self.build_final_synthetic_summary()
        tk.Label(
            self.main,
            text=synthetic_text,
            font=self.font_text,
            bg=BG,
            fg=FG,
            justify="left",
        ).pack(anchor="w", pady=(0, 15))

        chart_frame = tk.Frame(self.main, bg=BG)
        chart_frame.pack(fill="x", pady=(0, 15))
        self.build_charts(chart_frame)

        table_title = tk.Label(
            self.main,
            text="Wyniki analityczne – wszystkie próby testów właściwych",
            font=self.font_subtitle,
            bg=BG,
            fg=FG,
        )
        table_title.pack(pady=(5, 8))

        self.build_results_table()

        btn_row = tk.Frame(self.main, bg=BG)
        btn_row.pack(pady=15)

        tk.Button(
            btn_row,
            text="NOWE BADANIE",
            command=self.show_home,
            font=self.font_button,
            bg=FG,
            fg="white",
            width=14,
            height=2,
        ).pack(side="left", padx=10)

        tk.Button(
            btn_row,
            text="ZAKOŃCZ",
            command=self.on_close,
            font=self.font_button,
            bg=FG,
            fg="white",
            width=10,
            height=2,
        ).pack(side="left", padx=10)

    def build_final_synthetic_summary(self):
        if not self.results:
            return "Brak wyników do wyświetlenia."

        rt_values = [r.rt_ms for r in self.results if r.correct and r.rt_ms is not None]
        accuracy = sum(1 for r in self.results if r.correct) / len(self.results) * 100

        lines = [
            f"Liczba zapisanych prób: {len(self.results)}",
            f"Skuteczność ogólna: {accuracy:.1f}%",
        ]
        if rt_values:
            lines.extend(
                [
                    f"Średni czas reakcji dla poprawnych odpowiedzi: {statistics.mean(rt_values):.0f} ms",
                    f"Mediana czasu reakcji: {statistics.median(rt_values):.0f} ms",
                    f"Najlepszy wynik: {min(rt_values):.0f} ms",
                    f"Najgorszy wynik: {max(rt_values):.0f} ms",
                ]
            )

        lines.append("")
        for test in self.tests:
            subset = [r for r in self.results if r.test_id == test["id"]]
            if not subset:
                continue
            correct_rt = [r.rt_ms for r in subset if r.correct and r.rt_ms is not None]
            acc = sum(1 for r in subset if r.correct) / len(subset) * 100
            avg_txt = f"{statistics.mean(correct_rt):.0f} ms" if correct_rt else "brak"
            lines.append(f"• {test['name']}: skuteczność {acc:.1f}%, średni czas {avg_txt}")

        return "\n".join(lines)

    def build_charts(self, parent):
        test_names = []
        avg_rt = []
        accuracy = []

        for test in self.tests:
            subset = [r for r in self.results if r.test_id == test["id"]]
            if not subset:
                continue
            short_name = test["name"].split(" – ")[-1]
            test_names.append(short_name[:20] + ("…" if len(short_name) > 20 else ""))
            correct_rt = [r.rt_ms for r in subset if r.correct and r.rt_ms is not None]
            avg_rt.append(statistics.mean(correct_rt) if correct_rt else 0)
            accuracy.append(sum(1 for r in subset if r.correct) / len(subset) * 100)

        fig = Figure(figsize=(11, 4.2), dpi=100)
        ax1 = fig.add_subplot(121)
        ax2 = fig.add_subplot(122)

        ax1.bar(test_names, avg_rt)
        ax1.set_title("Średni czas reakcji [ms]")
        ax1.tick_params(axis="x", rotation=35)

        ax2.bar(test_names, accuracy)
        ax2.set_title("Skuteczność [%]")
        ax2.set_ylim(0, 100)
        ax2.tick_params(axis="x", rotation=35)

        fig.tight_layout()

        canvas = FigureCanvasTkAgg(fig, master=parent)
        canvas.draw()
        canvas.get_tk_widget().pack(fill="x", expand=True)

    def build_results_table(self):
        table_wrap = tk.Frame(self.main, bg=BG)
        table_wrap.pack(fill="both", expand=True)

        columns = ("test", "proba", "bodziec", "oczekiwano", "odpowiedz", "poprawnie", "rt", "uwagi")
        tree = ttk.Treeview(table_wrap, columns=columns, show="headings", height=10)

        headers = {
            "test": "Test",
            "proba": "Próba",
            "bodziec": "Bodziec",
            "oczekiwano": "Oczekiwana reakcja",
            "odpowiedz": "Odpowiedź",
            "poprawnie": "Poprawność",
            "rt": "Czas [ms]",
            "uwagi": "Uwagi",
        }

        widths = {
            "test": 220,
            "proba": 60,
            "bodziec": 160,
            "oczekiwano": 150,
            "odpowiedz": 120,
            "poprawnie": 90,
            "rt": 90,
            "uwagi": 170,
        }

        for col in columns:
            tree.heading(col, text=headers[col])
            tree.column(col, width=widths[col], anchor="center")

        for record in self.results:
            tree.insert(
                "",
                "end",
                values=(
                    record.test_name.split(" – ")[-1],
                    record.trial_no,
                    record.stimulus,
                    record.expected,
                    record.response,
                    "tak" if record.correct else "nie",
                    "" if record.rt_ms is None else f"{record.rt_ms:.0f}",
                    record.note,
                ),
            )

        scrollbar = ttk.Scrollbar(table_wrap, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=scrollbar.set)

        tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")


if __name__ == "__main__":
    app = PsychomotorApp()
    app.mainloop()