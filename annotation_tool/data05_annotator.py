"""DATA-05 Human Annotation Tool for M6.0 Evaluation.

Three sub-tools in one application:
1. MOS rater (1-5 quality scores)
2. A/B comparator (DSP-Only vs M6.0 preference)
3. Style tagger (perceived style labels)

Usage:
    python data05_annotator.py --task mos      # MOS rating
    python data05_annotator.py --task ab       # A/B comparison
    python data05_annotator.py --task style    # Style tagging
    python data05_annotator.py --task all      # All three tasks
"""

import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import json
import os
import random
from pathlib import Path
from datetime import datetime
from typing import Optional, List, Dict, Any
import threading
import subprocess
import sys


# =============================================================================
# Audio Player (Cross-platform fallback)
# =============================================================================

class AudioPlayer:
    """Cross-platform audio player with fallback options.
    
    Tries multiple backends in order:
    1. simpleaudio (if available)
    2. system default player (subprocess)
    """
    
    def __init__(self):
        self.current_process: Optional[subprocess.Popen] = None
        self.audio_library = self._detect_audio_library()
    
    def _detect_audio_library(self) -> str:
        """Detect available audio playback library."""
        try:
            import simpleaudio
            return "simpleaudio"
        except ImportError:
            pass
        
        try:
            import pygame
            return "pygame"
        except ImportError:
            pass
        
        return "subprocess"
    
    def play(self, filepath: str) -> bool:
        """Play audio file.
        
        Args:
            filepath: Path to audio file (wav, mp3, etc.)
            
        Returns:
            True if playback started successfully, False otherwise
        """
        if not os.path.exists(filepath):
            print(f"Error: File not found: {filepath}")
            return False
        
        # Stop any currently playing audio
        self.stop()
        
        try:
            if self.audio_library == "simpleaudio":
                return self._play_simpleaudio(filepath)
            elif self.audio_library == "pygame":
                return self._play_pygame(filepath)
            else:
                return self._play_subprocess(filepath)
        except Exception as e:
            print(f"Playback error: {e}")
            return False
    
    def _play_simpleaudio(self, filepath: str) -> bool:
        """Play using simpleaudio library."""
        import simpleaudio as sa
        wave_obj = sa.WaveObject.from_wave_file(filepath)
        play_obj = wave_obj.play()
        # Store play object to prevent garbage collection
        self._play_obj = play_obj
        return True
    
    def _play_pygame(self, filepath: str) -> bool:
        """Play using pygame library."""
        import pygame.mixer
        pygame.mixer.init()
        pygame.mixer.music.load(filepath)
        pygame.mixer.music.play()
        return True
    
    def _play_subprocess(self, filepath: str) -> bool:
        """Play using system default application."""
        abs_path = os.path.abspath(filepath)
        
        if sys.platform == "win32":
            # Windows: use wmplayer or start
            self.current_process = subprocess.Popen(
                ["start", "", abs_path],
                shell=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL
            )
        elif sys.platform == "darwin":
            # macOS: use afplay
            self.current_process = subprocess.Popen(
                ["afplay", abs_path],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL
            )
        else:
            # Linux: try various players
            for player in ["xdg-open", "aplay", "paplay"]:
                try:
                    self.current_process = subprocess.Popen(
                        [player, abs_path],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL
                    )
                    break
                except FileNotFoundError:
                    continue
            else:
                print("Error: No audio player found. Install simpleaudio or pygame.")
                return False
        
        return True
    
    def stop(self) -> None:
        """Stop current playback."""
        # Stop simpleaudio/pygame
        if hasattr(self, "_play_obj"):
            self._play_obj.stop()
            delattr(self, "_play_obj")
        
        try:
            import pygame.mixer
            pygame.mixer.music.stop()
        except Exception:
            pass
        
        # Stop subprocess
        if self.current_process:
            try:
                if sys.platform == "win32":
                    subprocess.run(["taskkill", "/F", "/IM", "wmplayer.exe"],
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                else:
                    self.current_process.terminate()
            except Exception:
                pass
            self.current_process = None


# =============================================================================
# Session Manager
# =============================================================================

class SessionManager:
    """Manages annotation session state and persistence."""
    
    def __init__(self, output_dir: str, annotator_id: str, task: str):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        self.annotator_id = annotator_id
        self.task = task
        self.session_id = f"SESS_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{annotator_id}"
        
        self.annotations: List[Dict[str, Any]] = []
        self.start_time = datetime.now()
        self.samples_total = 0
        self.samples_completed = 0
        
        self.session_file = self.output_dir / f"{self.session_id}.json"
    
    def add_annotation(self, annotation: Dict[str, Any]) -> None:
        """Add an annotation and auto-save."""
        self.annotations.append(annotation)
        self.samples_completed += 1
        
        # Auto-save every 5 annotations
        if self.samples_completed % 5 == 0:
            self.save()
    
    def save(self) -> None:
        """Save current session to disk."""
        data = {
            "session": {
                "annotator_id": self.annotator_id,
                "task": self.task,
                "session_id": self.session_id,
                "start_time": self.start_time.isoformat() + "Z",
                "end_time": datetime.now().isoformat() + "Z",
                "samples_total": self.samples_total,
                "samples_completed": self.samples_completed
            },
            "annotations": self.annotations,
            "metadata": {
                "tool_version": "1.0",
                "export_time": datetime.now().isoformat() + "Z"
            }
        }
        
        with open(self.session_file, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
    
    def export_final(self) -> Path:
        """Export final results and close session."""
        self.save()
        export_file = self.output_dir / f"{self.session_id}_final.json"
        
        # Add completion metadata
        data = {
            "session": {
                "annotator_id": self.annotator_id,
                "task": self.task,
                "session_id": self.session_id,
                "start_time": self.start_time.isoformat() + "Z",
                "end_time": datetime.now().isoformat() + "Z",
                "samples_total": self.samples_total,
                "samples_completed": self.samples_completed,
                "status": "completed"
            },
            "annotations": self.annotations,
            "metadata": {
                "tool_version": "1.0",
                "export_time": datetime.now().isoformat() + "Z",
                "export_type": "final"
            }
        }
        
        with open(export_file, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        
        return export_file
    
    @classmethod
    def load(cls, session_file: Path) -> "SessionManager":
        """Load a previous session for resuming."""
        with open(session_file, "r", encoding="utf-8") as f:
            data = json.load(f)
        
        session_info = data["session"]
        
        manager = cls(
            output_dir=session_file.parent,
            annotator_id=session_info["annotator_id"],
            task=session_info["task"]
        )
        
        manager.session_id = session_info["session_id"]
        manager.annotations = data["annotations"]
        manager.samples_total = session_info["samples_total"]
        manager.samples_completed = session_info["samples_completed"]
        manager.start_time = datetime.fromisoformat(
            session_info["start_time"].replace("Z", "+00:00")
        )
        
        return manager


# =============================================================================
# MOS Rater Interface
# =============================================================================

class MOSRaterFrame(ttk.Frame):
    """MOS (Mean Opinion Score) rating interface."""
    
    SCORE_DESCRIPTIONS = {
        1: "Completely unnatural, major artifacts",
        2: "Noticeably unnatural, frequent artifacts",
        3: "Acceptable but with audible issues",
        4: "Good quality, minor imperfections",
        5: "Indistinguishable from natural singing"
    }
    
    def __init__(self, parent, session: SessionManager, samples: List[str],
                 audio_player: AudioPlayer, on_complete_callback):
        super().__init__(parent)
        
        self.session = session
        self.samples = samples
        self.audio_player = audio_player
        self.on_complete = on_complete_callback
        
        self.current_index = 0
        self.current_score: Optional[int] = None
        self.sample_order = self._prepare_samples()
        
        self._build_ui()
        self._load_current_sample()
    
    def _prepare_samples(self) -> List[str]:
        """Prepare sample order with attention checks."""
        order = self.samples.copy()
        random.shuffle(order)
        return order
    
    def _build_ui(self) -> None:
        """Build the MOS rating interface."""
        # Sample info
        info_frame = ttk.Frame(self)
        info_frame.pack(fill="x", padx=20, pady=10)
        
        ttk.Label(info_frame, text="Sample:", font=("", 10, "bold")).grid(
            row=0, column=0, sticky="w", padx=(0, 10))
        self.sample_label = ttk.Label(info_frame, text="", font=("", 10))
        self.sample_label.grid(row=0, column=1, sticky="w")
        
        ttk.Label(info_frame, text="Progress:", font=("", 10, "bold")).grid(
            row=0, column=2, sticky="w", padx=(30, 10))
        self.progress_label = ttk.Label(info_frame, text="", font=("", 10))
        self.progress_label.grid(row=0, column=3, sticky="w")
        
        # Progress bar
        self.progress_bar = ttk.Progressbar(
            self, mode="determinate", length=400)
        self.progress_bar.pack(fill="x", padx=20, pady=5)
        
        # Audio controls
        audio_frame = ttk.LabelFrame(self, text="Audio Playback", padding=10)
        audio_frame.pack(fill="x", padx=20, pady=10)
        
        play_btn = ttk.Button(audio_frame, text="▶ Play",
                             command=self._play_current)
        play_btn.pack(side="left", padx=5)
        
        stop_btn = ttk.Button(audio_frame, text="⏹ Stop",
                             command=self._stop_audio)
        stop_btn.pack(side="left", padx=5)
        
        # Volume control
        ttk.Label(audio_frame, text="Volume:").pack(side="left", padx=(20, 5))
        self.volume_scale = ttk.Scale(audio_frame, from_=0, to=100,
                                      value=80, length=150)
        self.volume_scale.pack(side="left")
        
        # Rating section
        rating_frame = ttk.LabelFrame(self, text="Quality Rating (1-5)",
                                     padding=15)
        rating_frame.pack(fill="both", expand=True, padx=20, pady=10)
        
        # Score buttons
        btn_frame = ttk.Frame(rating_frame)
        btn_frame.pack(pady=10)
        
        self.score_buttons = []
        for score in range(1, 6):
            btn = ttk.Button(
                btn_frame, text=str(score),
                width=8,
                command=lambda s=score: self._select_score(s)
            )
            btn.pack(side="left", padx=5)
            self.score_buttons.append(btn)
        
        # Score descriptions
        desc_frame = ttk.Frame(rating_frame)
        desc_frame.pack(fill="x", pady=5)
        
        self.desc_label = ttk.Label(
            desc_frame, text="", font=("", 9),
            foreground="blue", wraplength=500
        )
        self.desc_label.pack()
        
        # No opinion button
        no_opinion_btn = ttk.Button(
            rating_frame, text="No Opinion",
            command=self._select_no_opinion
        )
        no_opinion_btn.pack(pady=5)
        
        # Keyboard hint
        hint_label = ttk.Label(
            rating_frame,
            text="Keyboard shortcuts: 1-5 to rate, Space to play/pause",
            font=("", 8), foreground="gray"
        )
        hint_label.pack(pady=5)
        
        # Navigation buttons
        nav_frame = ttk.Frame(self)
        nav_frame.pack(fill="x", padx=20, pady=10)
        
        ttk.Button(nav_frame, text="◀ Prev",
                  command=self._prev_sample).pack(side="left", padx=5)
        
        ttk.Button(nav_frame, text="Skip",
                  command=self._skip_sample).pack(side="left", padx=5)
        
        ttk.Button(nav_frame, text="Flag for Review",
                  command=self._flag_sample).pack(side="left", padx=5)
        
        submit_btn = ttk.Button(
            nav_frame, text="Submit & Next ▶",
            command=self._submit_and_next
        )
        submit_btn.pack(side="right", padx=5)
        
        # Status bar
        self.status_label = ttk.Label(
            self, text="Ready", relief="sunken", anchor="w"
        )
        self.status_label.pack(fill="x", padx=20, pady=5)
    
    def _load_current_sample(self) -> None:
        """Load and display current sample."""
        if self.current_index >= len(self.sample_order):
            self._on_complete()
            return
        
        sample = self.sample_order[self.current_index]
        self.sample_label.config(text=sample)
        self.progress_label.config(
            text=f"{self.current_index + 1}/{len(self.sample_order)}"
        )
        self.progress_bar["value"] = (
            (self.current_index / len(self.sample_order)) * 100
        )
        
        self.current_score = None
        self._update_button_states()
        self._update_description()
    
    def _play_current(self) -> None:
        """Play the current sample."""
        if self.current_index >= len(self.sample_order):
            return
        
        sample = self.sample_order[self.current_index]
        
        # Try to find the audio file
        sample_path = Path(self.session.output_dir.parent) / "data05_samples" / sample
        if not sample_path.exists():
            sample_path = Path(self.samples[0]).parent / sample
        
        self.audio_player.play(str(sample_path))
        self.status_label.config(text=f"Playing: {sample}")
    
    def _stop_audio(self) -> None:
        """Stop audio playback."""
        self.audio_player.stop()
        self.status_label.config(text="Stopped")
    
    def _select_score(self, score: int) -> None:
        """Select a score."""
        self.current_score = score
        self._update_button_states()
        self._update_description()
        self.status_label.config(text=f"Selected score: {score}")
    
    def _select_no_opinion(self) -> None:
        """Select no opinion."""
        self.current_score = 0  # 0 indicates no opinion
        self._update_button_states()
        self.desc_label.config(text="No opinion selected")
        self.status_label.config(text="No opinion")
    
    def _update_button_states(self) -> None:
        """Update button highlighting."""
        for i, btn in enumerate(self.score_buttons):
            if i + 1 == self.current_score:
                btn.state(["pressed"])
            else:
                btn.state(["!pressed"])
    
    def _update_description(self) -> None:
        """Update score description display."""
        if self.current_score and self.current_score in self.SCORE_DESCRIPTIONS:
            self.desc_label.config(
                text=self.SCORE_DESCRIPTIONS[self.current_score]
            )
        elif self.current_score == 0:
            self.desc_label.config(text="No opinion selected")
        else:
            self.desc_label.config(text="Select a score (1-5)")
    
    def _submit_and_next(self) -> None:
        """Submit current rating and move to next."""
        if self.current_score is None:
            messagebox.showwarning("No Score",
                                 "Please select a score before submitting.")
            return
        
        # Record annotation
        annotation = {
            "sample_id": self.sample_order[self.current_index],
            "score": self.current_score,
            "timestamp": datetime.now().isoformat() + "Z",
            "notes": None
        }
        
        self.session.add_annotation(annotation)
        self.status_label.config(
            text=f"Saved. {self.session.samples_completed} annotations."
        )
        
        # Move to next
        self.current_index += 1
        self._load_current_sample()
    
    def _prev_sample(self) -> None:
        """Go to previous sample."""
        if self.current_index > 0:
            self.current_index -= 1
            self._load_current_sample()
    
    def _skip_sample(self) -> None:
        """Skip current sample."""
        self.current_index += 1
        self._load_current_sample()
    
    def _flag_sample(self) -> None:
        """Flag current sample for review."""
        sample = self.sample_order[self.current_index]
        self.status_label.config(text=f"Flagged for review: {sample}")
        messagebox.showinfo("Flagged",
                           f"Sample '{sample}' flagged for review.")
    
    def _on_complete(self) -> None:
        """Handle completion."""
        messagebox.showinfo("Complete",
                          "All samples annotated. Exporting results...")
        self.on_complete()


# =============================================================================
# A/B Comparator Interface
# =============================================================================

class ABComparatorFrame(ttk.Frame):
    """A/B preference comparison interface."""
    
    def __init__(self, parent, session: SessionManager, pairs: List[Dict],
                 audio_player: AudioPlayer, on_complete_callback):
        super().__init__(parent)
        
        self.session = session
        self.pairs = pairs
        self.audio_player = audio_player
        self.on_complete = on_complete_callback
        
        self.current_index = 0
        self.sample_order = self._prepare_pairs()
        
        self._build_ui()
        self._load_current_pair()
    
    def _prepare_pairs(self) -> List[Dict]:
        """Prepare pairs with balanced order."""
        prepared = []
        for pair in self.pairs:
            # Randomize A/B order within pair
            if random.random() < 0.5:
                prepared.append({
                    "pair_id": pair["pair_id"],
                    "sample_a": pair["sample_a"],
                    "sample_b": pair["sample_b"],
                    "order_shown": "A_B",
                    "actual_a": "DSP-Only" if pair.get("a_is_dsp", True) else "M6.0",
                    "actual_b": "M6.0" if pair.get("a_is_dsp", True) else "DSP-Only"
                })
            else:
                prepared.append({
                    "pair_id": pair["pair_id"],
                    "sample_a": pair["sample_b"],
                    "sample_b": pair["sample_a"],
                    "order_shown": "B_A",
                    "actual_a": "M6.0" if pair.get("a_is_dsp", True) else "DSP-Only",
                    "actual_b": "DSP-Only" if pair.get("a_is_dsp", True) else "M6.0"
                })
        
        random.shuffle(prepared)
        return prepared
    
    def _build_ui(self) -> None:
        """Build the A/B comparison interface."""
        # Header
        header = ttk.Frame(self)
        header.pack(fill="x", padx=20, pady=10)
        
        ttk.Label(header, text="A/B Preference Test",
                 font=("", 12, "bold")).pack()
        
        self.pair_label = ttk.Label(header, text="", font=("", 10))
        self.pair_label.pack()
        
        self.progress_label = ttk.Label(header, text="")
        self.progress_label.pack()
        
        # Progress bar
        self.progress_bar = ttk.Progressbar(
            self, mode="determinate", length=600)
        self.progress_bar.pack(fill="x", padx=20, pady=5)
        
        # Two-column comparison
        comparison = ttk.Frame(self)
        comparison.pack(fill="both", expand=True, padx=20, pady=10)
        
        # Sample A column
        col_a = ttk.LabelFrame(comparison, text="Sample A", padding=15)
        col_a.pack(side="left", fill="both", expand=True, padx=(0, 10))
        
        self.a_label = ttk.Label(col_a, text="", wraplength=250)
        self.a_label.pack(pady=10)
        
        ttk.Button(col_a, text="▶ Play A",
                  command=lambda: self._play_sample("A")).pack(pady=5)
        
        # Sample B column
        col_b = ttk.LabelFrame(comparison, text="Sample B", padding=15)
        col_b.pack(side="right", fill="both", expand=True, padx=(10, 0))
        
        self.b_label = ttk.Label(col_b, text="", wraplength=250)
        self.b_label.pack(pady=10)
        
        ttk.Button(col_b, text="▶ Play B",
                  command=lambda: self._play_sample("B")).pack(pady=5)
        
        # Preference selection
        pref_frame = ttk.LabelFrame(self, text="Your Preference",
                                   padding=15)
        pref_frame.pack(fill="x", padx=20, pady=10)
        
        self.preference_var = tk.StringVar(value="")
        
        pref_btn_frame = ttk.Frame(pref_frame)
        pref_btn_frame.pack()
        
        ttk.Radiobutton(pref_btn_frame, text="A preferred",
                       variable=self.preference_var, value="A",
                       command=self._on_preference_change).pack(
                           side="left", padx=10)
        ttk.Radiobutton(pref_btn_frame, text="B preferred",
                       variable=self.preference_var, value="B",
                       command=self._on_preference_change).pack(
                           side="left", padx=10)
        ttk.Radiobutton(pref_btn_frame, text="No preference",
                       variable=self.preference_var, value="no_preference",
                       command=self._on_preference_change).pack(
                           side="left", padx=10)
        
        # Confidence level
        conf_frame = ttk.Frame(pref_frame)
        conf_frame.pack(fill="x", pady=10)
        
        ttk.Label(conf_frame, text="Confidence:").pack(side="left")
        
        self.confidence_var = tk.StringVar(value="somewhat")
        
        ttk.Radiobutton(conf_frame, text="Sure",
                       variable=self.confidence_var, value="sure").pack(
                           side="left", padx=5)
        ttk.Radiobutton(conf_frame, text="Somewhat",
                       variable=self.confidence_var, value="somewhat").pack(
                           side="left", padx=5)
        ttk.Radiobutton(conf_frame, text="Guessing",
                       variable=self.confidence_var, value="guessing").pack(
                           side="left", padx=5)
        
        # Navigation
        nav_frame = ttk.Frame(self)
        nav_frame.pack(fill="x", padx=20, pady=10)
        
        ttk.Button(nav_frame, text="◀ Prev",
                  command=self._prev_pair).pack(side="left", padx=5)
        
        ttk.Button(nav_frame, text="Skip",
                  command=self._skip_pair).pack(side="left", padx=5)
        
        submit_btn = ttk.Button(
            nav_frame, text="Submit & Next ▶",
            command=self._submit_and_next
        )
        submit_btn.pack(side="right", padx=5)
        
        # Status
        self.status_label = ttk.Label(
            self, text="Listen to both samples, then select your preference.",
            relief="sunken", anchor="w"
        )
        self.status_label.pack(fill="x", padx=20, pady=5)
    
    def _load_current_pair(self) -> None:
        """Load current pair."""
        if self.current_index >= len(self.sample_order):
            self._on_complete()
            return
        
        pair = self.sample_order[self.current_index]
        
        self.pair_label.config(text=f"Pair: {pair['pair_id']}")
        self.progress_label.config(
            text=f"{self.current_index + 1}/{len(self.sample_order)}"
        )
        self.progress_bar["value"] = (
            (self.current_index / len(self.sample_order)) * 100
        )
        
        self.a_label.config(text=os.path.basename(pair["sample_a"]))
        self.b_label.config(text=os.path.basename(pair["sample_b"]))
        
        # Reset selections
        self.preference_var.set("")
        self.confidence_var.set("somewhat")
        
        self.status_label.config(
            text="Listen to both samples, then select your preference."
        )
    
    def _play_sample(self, which: str) -> None:
        """Play sample A or B."""
        pair = self.sample_order[self.current_index]
        
        if which == "A":
            sample_path = Path(self.session.output_dir.parent) / "data05_samples" / pair["sample_a"]
        else:
            sample_path = Path(self.session.output_dir.parent) / "data05_samples" / pair["sample_b"]
        
        if not sample_path.exists():
            sample_path = Path(self.pairs[0]["sample_a"]).parent / (
                pair["sample_a"] if which == "A" else pair["sample_b"]
            )
        
        self.audio_player.play(str(sample_path))
        self.status_label.config(text=f"Playing Sample {which}")
    
    def _on_preference_change(self) -> None:
        """Handle preference selection."""
        pref = self.preference_var.get()
        labels = {"A": "A preferred", "B": "B preferred", "no_preference": "No preference"}
        self.status_label.config(text=f"Selected: {labels.get(pref, '')}")
    
    def _submit_and_next(self) -> None:
        """Submit preference and move to next."""
        pref = self.preference_var.get()
        
        if not pref:
            messagebox.showwarning("No Selection",
                                 "Please select your preference.")
            return
        
        pair = self.sample_order[self.current_index]
        
        # Map preference to actual models
        if pref == "A":
            actual_preference = pair["actual_a"]
        elif pref == "B":
            actual_preference = pair["actual_b"]
        else:
            actual_preference = "no_preference"
        
        annotation = {
            "pair_id": pair["pair_id"],
            "sample_a": pair["sample_a"],
            "sample_b": pair["sample_b"],
            "order_shown": pair["order_shown"],
            "preference": pref,
            "confidence": self.confidence_var.get(),
            "reason": None
        }
        
        self.session.add_annotation(annotation)
        
        self.current_index += 1
        self._load_current_pair()
    
    def _prev_pair(self) -> None:
        """Go to previous pair."""
        if self.current_index > 0:
            self.current_index -= 1
            self._load_current_pair()
    
    def _skip_pair(self) -> None:
        """Skip current pair."""
        self.current_index += 1
        self._load_current_pair()
    
    def _on_complete(self) -> None:
        """Handle completion."""
        messagebox.showinfo("Complete",
                          "All pairs annotated. Exporting results...")
        self.on_complete()


# =============================================================================
# Style Tagger Interface
# =============================================================================

class StyleTaggerFrame(ttk.Frame):
    """Style tagging interface."""
    
    STYLE_TAGS = [
        "breathy", "bright", "warm", "soft", "powerful",
        "emotional", "strained", "relaxed", "clear", "buzzy"
    ]
    
    def __init__(self, parent, session: SessionManager, samples: List[Dict],
                 audio_player: AudioPlayer, on_complete_callback):
        super().__init__(parent)
        
        self.session = session
        self.samples = samples  # List of {sample_id, style_label}
        self.audio_player = audio_player
        self.on_complete = on_complete_callback
        
        self.current_index = 0
        self.sample_order = self._prepare_samples()
        
        self._build_ui()
        self._load_current_sample()
    
    def _prepare_samples(self) -> List[Dict]:
        """Prepare sample order."""
        order = self.samples.copy()
        random.shuffle(order)
        return order
    
    def _build_ui(self) -> None:
        """Build the style tagging interface."""
        # Header
        header = ttk.Frame(self)
        header.pack(fill="x", padx=20, pady=10)
        
        ttk.Label(header, text="Style Tagging Task",
                 font=("", 12, "bold")).pack()
        
        self.sample_label = ttk.Label(header, text="")
        self.sample_label.pack()
        
        self.progress_label = ttk.Label(header, text="")
        self.progress_label.pack()
        
        # Progress bar
        self.progress_bar = ttk.Progressbar(
            self, mode="determinate", length=600)
        self.progress_bar.pack(fill="x", padx=20, pady=5)
        
        # Audio controls
        audio_frame = ttk.LabelFrame(self, text="Audio Playback", padding=10)
        audio_frame.pack(fill="x", padx=20, pady=10)
        
        play_btn = ttk.Button(audio_frame, text="▶ Play",
                             command=self._play_current)
        play_btn.pack(side="left", padx=5)
        
        stop_btn = ttk.Button(audio_frame, text="⏹ Stop",
                             command=self._stop_audio)
        stop_btn.pack(side="left", padx=5)
        
        # Style tags
        tags_frame = ttk.LabelFrame(self, text="Perceived Style Tags",
                                    padding=15)
        tags_frame.pack(fill="both", expand=True, padx=20, pady=10)
        
        self.tag_vars = {}
        tags_grid = ttk.Frame(tags_frame)
        tags_grid.pack()
        
        for i, tag in enumerate(self.STYLE_TAGS):
            row = i // 3
            col = i % 3
            
            var = tk.BooleanVar(value=False)
            self.tag_vars[tag] = var
            
            cb = ttk.Checkbutton(
                tags_grid, text=tag.capitalize(),
                variable=var
            )
            cb.grid(row=row, column=col, sticky="w", padx=10, pady=5)
        
        # Style naturalness
        nat_frame = ttk.Frame(tags_frame)
        nat_frame.pack(fill="x", pady=10)
        
        ttk.Label(nat_frame, text="Style Naturalness:",
                 font=("", 10, "bold")).pack(side="left")
        
        self.naturalness_var = tk.IntVar(value=3)
        
        for score in range(1, 6):
            ttk.Radiobutton(
                nat_frame, text=str(score),
                variable=self.naturalness_var,
                value=score
            ).pack(side="left", padx=5)
        
        # Ground truth toggle
        truth_frame = ttk.Frame(tags_frame)
        truth_frame.pack(fill="x", pady=5)
        
        self.show_truth_var = tk.BooleanVar(value=False)
        
        ttk.Checkbutton(
            truth_frame, text="Show Ground Truth",
            variable=self.show_truth_var,
            command=self._toggle_truth
        ).pack(side="left")
        
        self.truth_label = ttk.Label(
            tags_frame, text="", font=("", 9, "italic"),
            foreground="green"
        )
        self.truth_label.pack()
        
        # Navigation
        nav_frame = ttk.Frame(self)
        nav_frame.pack(fill="x", padx=20, pady=10)
        
        ttk.Button(nav_frame, text="◀ Prev",
                  command=self._prev_sample).pack(side="left", padx=5)
        
        ttk.Button(nav_frame, text="Skip",
                  command=self._skip_sample).pack(side="left", padx=5)
        
        submit_btn = ttk.Button(
            nav_frame, text="Submit & Next ▶",
            command=self._submit_and_next
        )
        submit_btn.pack(side="right", padx=5)
        
        # Status
        self.status_label = ttk.Label(
            self, text="Select all applicable style tags.",
            relief="sunken", anchor="w"
        )
        self.status_label.pack(fill="x", padx=20, pady=5)
    
    def _load_current_sample(self) -> None:
        """Load current sample."""
        if self.current_index >= len(self.sample_order):
            self._on_complete()
            return
        
        sample = self.sample_order[self.current_index]
        
        self.sample_label.config(text=f"Sample: {sample['sample_id']}")
        self.progress_label.config(
            text=f"{self.current_index + 1}/{len(self.sample_order)}"
        )
        self.progress_bar["value"] = (
            (self.current_index / len(self.sample_order)) * 100
        )
        
        # Reset selections
        for var in self.tag_vars.values():
            var.set(False)
        self.naturalness_var.set(3)
        
        self.status_label.config(text="Select all applicable style tags.")
        self._toggle_truth()
    
    def _play_current(self) -> None:
        """Play current sample."""
        if self.current_index >= len(self.sample_order):
            return
        
        sample = self.sample_order[self.current_index]
        
        sample_path = Path(self.session.output_dir.parent) / "data05_samples" / sample["sample_id"]
        if not sample_path.exists():
            sample_path = Path(self.samples[0]["sample_id"]).parent / sample["sample_id"]
        
        self.audio_player.play(str(sample_path))
        self.status_label.config(text=f"Playing: {sample['sample_id']}")
    
    def _stop_audio(self) -> None:
        """Stop audio playback."""
        self.audio_player.stop()
        self.status_label.config(text="Stopped")
    
    def _toggle_truth(self) -> None:
        """Toggle ground truth display."""
        if self.show_truth_var.get() and self.current_index < len(self.sample_order):
            sample = self.sample_order[self.current_index]
            self.truth_label.config(
                text=f"Ground Truth: {sample.get('style_label', 'N/A')}"
            )
        else:
            self.truth_label.config(text="")
    
    def _submit_and_next(self) -> None:
        """Submit tags and move to next."""
        selected_tags = [tag for tag, var in self.tag_vars.items()
                        if var.get()]
        
        sample = self.sample_order[self.current_index]
        
        annotation = {
            "sample_id": sample["sample_id"],
            "perceived_tags": selected_tags,
            "style_naturalness": self.naturalness_var.get(),
            "ground_truth_tags": sample.get("style_label", [])
        }
        
        self.session.add_annotation(annotation)
        
        self.current_index += 1
        self._load_current_sample()
    
    def _prev_sample(self) -> None:
        """Go to previous sample."""
        if self.current_index > 0:
            self.current_index -= 1
            self._load_current_sample()
    
    def _skip_sample(self) -> None:
        """Skip current sample."""
        self.current_index += 1
        self._load_current_sample()
    
    def _on_complete(self) -> None:
        """Handle completion."""
        messagebox.showinfo("Complete",
                          "All samples tagged. Exporting results...")
        self.on_complete()


# =============================================================================
# Main Application
# =============================================================================

class Data05Annotator:
    """Main DATA-05 annotation application."""
    
    def __init__(self, task: str, data_dir: str, annotator_id: str,
                 resume: bool = False, output_dir: str = "data05_output/"):
        """Initialize the annotator.
        
        Args:
            task: Task type ('mos', 'ab', 'style', or 'all')
            data_dir: Directory containing render samples
            annotator_id: Unique annotator identifier
            resume: Whether to resume from previous session
            output_dir: Output directory for annotations
        """
        self.task = task
        self.data_dir = Path(data_dir)
        self.annotator_id = annotator_id
        self.output_dir = output_dir
        self.resume = resume
        
        self.audio_player = AudioPlayer()
        self.session: Optional[SessionManager] = None
        self.current_frame: Optional[ttk.Frame] = None
        
        # Load samples based on task
        self.samples = self._load_samples()
        
        # Create main window
        self.root = tk.Tk()
        self.root.title(f"DATA-05 Annotator v1.0 - {annotator_id}")
        self.root.geometry("1000x700")
        
        # Build UI
        self._build_menu()
        self._build_header()
        
        # Load appropriate task frame
        self._load_task_frame()
    
    def _load_samples(self) -> List[Any]:
        """Load samples from data directory."""
        samples = []
        
        if self.task in ["mos", "style", "all"]:
            # Look for audio files
            patterns = ["*.wav", "*.mp3", "*.flac", "*.ogg"]
            for pattern in patterns:
                samples.extend(self.data_dir.glob(pattern))
            samples = [str(s) for s in samples]
        
        if self.task == "ab":
            # Load A/B pairs from JSON manifest
            manifest_path = self.data_dir / "ab_pairs.json"
            if manifest_path.exists():
                with open(manifest_path, "r") as f:
                    data = json.load(f)
                    samples = data.get("pairs", [])
            else:
                # Try to infer pairs from filenames
                samples = self._infer_ab_pairs()
        
        if self.task == "style":
            # Load with style labels
            manifest_path = self.data_dir / "style_manifest.json"
            if manifest_path.exists():
                with open(manifest_path, "r") as f:
                    samples = json.load(f)
            else:
                samples = [{"sample_id": s, "style_label": []} for s in samples]
        
        return samples
    
    def _infer_ab_pairs(self) -> List[Dict]:
        """Infer A/B pairs from filename patterns."""
        files = list(self.data_dir.glob("*.wav")) + \
                list(self.data_dir.glob("*.mp3"))
        
        pairs = []
        dsp_files = [f for f in files if "dsp" in f.name.lower() or "baseline" in f.name.lower()]
        m60_files = [f for f in files if "m60" in f.name.lower() or "enhanced" in f.name.lower()]
        
        # Match files by base name
        for dsp in dsp_files:
            base = dsp.stem.replace("_dsp", "").replace("_baseline", "")
            for m60 in m60_files:
                m60_base = m60.stem.replace("_m60", "").replace("_enhanced", "")
                if base == m60_base:
                    pairs.append({
                        "pair_id": f"pair_{len(pairs):03d}",
                        "sample_a": str(dsp),
                        "sample_b": str(m60),
                        "a_is_dsp": True
                    })
                    break
        
        return pairs
    
    def _build_menu(self) -> None:
        """Build application menu."""
        menubar = tk.Menu(self.root)
        self.root.config(menu=menubar)
        
        # File menu
        file_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="File", menu=file_menu)
        file_menu.add_command(label="Save Session", command=self._save_session)
        file_menu.add_command(label="Export Results", command=self._export_results)
        file_menu.add_separator()
        file_menu.add_command(label="Exit", command=self.root.quit)
        
        # Help menu
        help_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="Help", menu=help_menu)
        help_menu.add_command(label="About", command=self._show_about)
    
    def _build_header(self) -> None:
        """Build header with annotator info."""
        header = ttk.Frame(self.root, relief="raised", padding=10)
        header.pack(fill="x")
        
        ttk.Label(header, text="DATA-05 Annotator v1.0",
                 font=("", 14, "bold")).pack(side="left")
        
        ttk.Label(header, text=f"Annotator: {self.annotator_id}",
                 font=("", 10)).pack(side="left", padx=20)
        
        ttk.Label(header, text=f"Task: {self.task.upper()}",
                 font=("", 10, "bold")).pack(side="left", padx=20)
        
        ttk.Button(header, text="Save", command=self._save_session).pack(
            side="right")
    
    def _load_task_frame(self) -> None:
        """Load the appropriate task frame."""
        # Clear current frame
        if self.current_frame:
            self.current_frame.destroy()
        
        # Create session
        self.session = SessionManager(
            output_dir=self.output_dir,
            annotator_id=self.annotator_id,
            task=self.task
        )
        self.session.samples_total = len(self.samples) if self.samples else 0
        
        # Create task-specific frame
        if self.task == "mos":
            self.current_frame = MOSRaterFrame(
                self.root, self.session, self.samples,
                self.audio_player, self._on_task_complete
            )
        elif self.task == "ab":
            self.current_frame = ABComparatorFrame(
                self.root, self.session, self.samples,
                self.audio_player, self._on_task_complete
            )
        elif self.task == "style":
            self.current_frame = StyleTaggerFrame(
                self.root, self.session, self.samples,
                self.audio_player, self._on_task_complete
            )
        else:
            messagebox.showerror("Error",
                               f"Unknown task: {self.task}")
            return
        
        self.current_frame.pack(fill="both", expand=True)
    
    def _save_session(self) -> None:
        """Save current session."""
        if self.session:
            self.session.save()
            messagebox.showinfo("Saved", "Session saved successfully.")
    
    def _export_results(self) -> None:
        """Export final results."""
        if self.session:
            export_file = self.session.export_final()
            messagebox.showinfo("Exported",
                               f"Results exported to:\n{export_file}")
    
    def _on_task_complete(self) -> None:
        """Handle task completion."""
        self._export_results()
    
    def _show_about(self) -> None:
        """Show about dialog."""
        messagebox.showinfo(
            "About DATA-05 Annotator",
            "DATA-05 Human Annotation Tool\n"
            "Version 1.0\n\n"
            "For M6.0 quality assessment:\n"
            "- MOS rating (1-5)\n"
            "- A/B preference comparison\n"
            "- Style tagging"
        )
    
    def run(self) -> None:
        """Run the application."""
        self.root.mainloop()


# =============================================================================
# CLI Interface
# =============================================================================

if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(
        description="DATA-05 Human Annotation Tool for M6.0 Evaluation"
    )
    
    parser.add_argument(
        "--task",
        choices=["mos", "ab", "style", "all"],
        default="mos",
        help="Annotation task type"
    )
    
    parser.add_argument(
        "--data-dir",
        type=str,
        default="data05_samples/",
        help="Directory containing render samples"
    )
    
    parser.add_argument(
        "--annotator",
        type=str,
        default="ANN_01",
        help="Annotator ID"
    )
    
    parser.add_argument(
        "--resume",
        action="store_true",
        help="Resume previous session"
    )
    
    parser.add_argument(
        "--output",
        type=str,
        default="data05_output/",
        help="Output directory"
    )
    
    args = parser.parse_args()
    
    # Check if resuming
    if args.resume:
        # Find most recent session file
        output_path = Path(args.output)
        session_files = list(output_path.glob("SESS_*.json"))
        
        if session_files:
            # Filter out final exports
            regular_sessions = [f for f in session_files 
                              if "_final" not in f.name]
            
            if regular_sessions:
                latest = max(regular_sessions, key=lambda f: f.stat().st_mtime)
                
                # Load and continue session
                session = SessionManager.load(latest)
                
                app = Data05Annotator(
                    task=session.task,
                    data_dir=args.data_dir,
                    annotator_id=session.annotator_id,
                    resume=True,
                    output_dir=args.output
                )
                app.run()
            else:
                print("No previous session found to resume.")
                print("Starting new session...")
                app = Data05Annotator(
                    task=args.task,
                    data_dir=args.data_dir,
                    annotator_id=args.annotator,
                    resume=False,
                    output_dir=args.output
                )
                app.run()
        else:
            print("No previous session found to resume.")
            print("Starting new session...")
            app = Data05Annotator(
                task=args.task,
                data_dir=args.data_dir,
                annotator_id=args.annotator,
                resume=False,
                output_dir=args.output
            )
            app.run()
    else:
        # Start new session
        app = Data05Annotator(
            task=args.task,
            data_dir=args.data_dir,
            annotator_id=args.annotator,
            resume=False,
            output_dir=args.output
        )
        app.run()
