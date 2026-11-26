import os
import io
import threading
from tkinter import filedialog
import customtkinter as ctk
from PIL import Image
import requests
import yt_dlp
from yt_dlp.utils import download_range_func
import imageio_ffmpeg

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")


class PlaylistManagerWindow(ctk.CTkToplevel):
    """Separat, skrollbart fönster för att välja videor och mappsortering i en spellista."""
    def __init__(self, parent, playlist_title, entries, on_confirm):
        super().__init__(parent)
        self.title(f"Spellista: {playlist_title}")
        self.geometry("620x580")
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()

        self.entries = entries
        self.on_confirm = on_confirm
        self.check_vars = []

        # --- HEADER ---
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=22, pady=(18, 8))

        ctk.CTkLabel(
            header,
            text=playlist_title,
            font=ctk.CTkFont(size=18, weight="bold"),
            anchor="w",
            wraplength=560
        ).pack(fill="x")

        ctk.CTkLabel(
            header,
            text=f"Totalt {len(entries)} videor • Välj vilka du vill ladda ner och hur de ska sorteras",
            font=ctk.CTkFont(size=12),
            text_color="#999999",
            anchor="w"
        ).pack(fill="x", pady=(2, 0))

        # --- MARKERA ALLA / INGA ---
        toolbar = ctk.CTkFrame(self, fg_color="transparent")
        toolbar.pack(fill="x", padx=22, pady=(4, 8))

        ctk.CTkButton(
            toolbar, text="Markera alla", width=110, height=30,
            fg_color="#2b2b2b", hover_color="#3a3a3a",
            command=lambda: self.toggle_all(True)
        ).pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            toolbar, text="Avmarkera alla", width=110, height=30,
            fg_color="#2b2b2b", hover_color="#3a3a3a",
            command=lambda: self.toggle_all(False)
        ).pack(side="left")

        self.count_label = ctk.CTkLabel(
            toolbar, text=f"{len(entries)} valda", font=ctk.CTkFont(size=12, weight="bold"), text_color="#51cf66"
        )
        self.count_label.pack(side="right")

        # --- SKROLLBAR VIDEOLISTA ---
        self.scroll_frame = ctk.CTkScrollableFrame(self, height=290, corner_radius=10, fg_color="#181818")
        self.scroll_frame.pack(fill="both", expand=True, padx=22, pady=(0, 12))

        for idx, entry in enumerate(entries, start=1):
            var = ctk.BooleanVar(value=True)
            self.check_vars.append(var)

            v_title = entry.get("title") or f"Video {idx}"
            dur = entry.get("duration")
            dur_str = f" ({int(dur)//60}:{int(dur)%60:02d})" if dur else ""

            row = ctk.CTkFrame(self.scroll_frame, fg_color="transparent")
            row.pack(fill="x", pady=3, padx=4)

            cb = ctk.CTkCheckBox(
                row,
                text=f"{idx:02d}. {v_title}{dur_str}",
                variable=var,
                font=ctk.CTkFont(size=12),
                command=self.update_selected_count
            )
            cb.pack(side="left", fill="x", expand=True)

        # --- AUTOMATISK MAPPSORTERING ---
        sort_card = ctk.CTkFrame(self, corner_radius=10, fg_color="#1d1d1d")
        sort_card.pack(fill="x", padx=22, pady=(0, 14))

        sort_row = ctk.CTkFrame(sort_card, fg_color="transparent")
        sort_row.pack(fill="x", padx=14, pady=12)

        ctk.CTkLabel(
            sort_row, text="Automatisk mappsortering:", font=ctk.CTkFont(size=13, weight="bold")
        ).pack(side="left")

        self.sort_var = ctk.StringVar(value="Spellistans namn (01 - Titel)")
        self.sort_menu = ctk.CTkOptionMenu(
            sort_row,
            variable=self.sort_var,
            values=[
                "Spellistans namn (01 - Titel)",
                "Sortera per Kanal / Skapare",
                "Sortera per Uppladdningsår",
                "Ingen undermapp (direkt i vald mapp)"
            ],
            width=260,
            height=32,
            fg_color="#2b2b2b",
            button_color="#383838"
        )
        self.sort_menu.pack(side="right")

        # --- BEKRÄFTA-KNAPP ---
        btn_row = ctk.CTkFrame(self, fg_color="transparent")
        btn_row.pack(fill="x", padx=22, pady=(0, 18))

        ctk.CTkButton(
            btn_row,
            text="Ladda ner valda videor",
            font=ctk.CTkFont(size=14, weight="bold"),
            height=42,
            command=self.confirm
        ).pack(side="left", fill="x", expand=True, padx=(0, 10))

        ctk.CTkButton(
            btn_row,
            text="Avbryt",
            width=100,
            height=42,
            fg_color="#2b2b2b",
            hover_color="#3a3a3a",
            command=self.destroy
        ).pack(side="right")

    def toggle_all(self, state):
        for v in self.check_vars:
            v.set(state)
        self.update_selected_count()

    def update_selected_count(self):
        selected = sum(1 for v in self.check_vars if v.get())
        self.count_label.configure(text=f"{selected} valda")

    def confirm(self):
        selected_indices = [i for i, v in enumerate(self.check_vars, start=1) if v.get()]
        sort_mode = self.sort_var.get()
        self.destroy()
        self.on_confirm(selected_indices, sort_mode)


class StudioMediaDownloader(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("Studio Media Downloader")
        self.geometry("600x570")
        self.resizable(False, False)

        self.save_folder = os.path.join(os.path.expanduser("~"), "Downloads")
        self.is_fetching = False
        self.is_downloading = False
        self._paste_after_id = None
        self._fetch_counter = 0

        self.playlist_entries = []
        self.playlist_title = ""

        # --- HEADER ---
        self.title_label = ctk.CTkLabel(
            self,
            text="Studio Media Downloader",
            font=ctk.CTkFont(size=22, weight="bold"),
            anchor="w"
        )
        self.title_label.pack(fill="x", padx=28, pady=(22, 12))

        # --- URL INPUT ---
        self.url_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.url_frame.pack(fill="x", padx=28, pady=(0, 12))

        self.url_var = ctk.StringVar()
        self.url_entry = ctk.CTkEntry(
            self.url_frame,
            textvariable=self.url_var,
            placeholder_text="Klistra in video- eller spellistelänk...",
            height=40
        )
        self.url_entry.pack(side="left", fill="x", expand=True, padx=(0, 10))
        self.url_var.trace_add("write", self._on_url_changed)

        self.fetch_btn = ctk.CTkButton(
            self.url_frame,
            text="Hämta info",
            width=110,
            height=40,
            fg_color="#2b2b2b",
            hover_color="#3a3a3a",
            command=self.fetch_preview_thread
        )
        self.fetch_btn.pack(side="right")

        # --- PREVIEW-KORT ---
        self.preview_card = ctk.CTkFrame(self, corner_radius=12, fg_color="#1d1d1d")
        self.preview_card.pack(fill="x", padx=28, pady=(0, 14))

        self.thumb_label = ctk.CTkLabel(
            self.preview_card,
            text="Ingen länk vald",
            width=176,
            height=99,
            fg_color="#141414",
            corner_radius=8,
            text_color="#666666",
            font=ctk.CTkFont(size=12)
        )
        self.thumb_label.pack(side="left", padx=14, pady=14)

        self.meta_frame = ctk.CTkFrame(self.preview_card, fg_color="transparent")
        self.meta_frame.pack(side="left", fill="both", expand=True, padx=(0, 14), pady=14)

        self.video_title_label = ctk.CTkLabel(
            self.meta_frame,
            text="Klistra in en länk för att se förhandsvisning",
            font=ctk.CTkFont(size=14, weight="bold"),
            anchor="w",
            justify="left",
            wraplength=320
        )
        self.video_title_label.pack(fill="x", pady=(2, 6))

        self.channel_label = ctk.CTkLabel(
            self.meta_frame,
            text="",
            font=ctk.CTkFont(size=12),
            text_color="#999999",
            anchor="w"
        )
        self.channel_label.pack(fill="x")

        self.duration_label = ctk.CTkLabel(
            self.meta_frame,
            text="",
            font=ctk.CTkFont(size=12),
            text_color="#999999",
            anchor="w"
        )
        self.duration_label.pack(fill="x", pady=(2, 0))

        # --- KVALITET & INSTÄLLNINGAR ---
        self.settings_card = ctk.CTkFrame(self, corner_radius=12, fg_color="#1d1d1d")
        self.settings_card.pack(fill="x", padx=28, pady=(0, 16))

        # Rad 1: Dropdown för kvalitet
        self.quality_frame = ctk.CTkFrame(self.settings_card, fg_color="transparent")
        self.quality_frame.pack(fill="x", padx=16, pady=(14, 10))

        self.quality_label = ctk.CTkLabel(
            self.quality_frame,
            text="Format & Kvalitet:",
            font=ctk.CTkFont(size=13, weight="bold")
        )
        self.quality_label.pack(side="left")

        default_options = [
            "Video: Högsta tillgängliga (Auto)",
            "Video: 1080p (Full HD)",
            "Video: 720p (HD)",
            "Ljud: WAV (Okomprimerat)",
            "Ljud: MP3 (320 kbps)"
        ]
        self.quality_var = ctk.StringVar(value=default_options[0])
        self.quality_menu = ctk.CTkOptionMenu(
            self.quality_frame,
            variable=self.quality_var,
            values=default_options,
            width=260,
            height=34,
            fg_color="#2b2b2b",
            button_color="#383838",
            button_hover_color="#484848"
        )
        self.quality_menu.pack(side="right")
        self.quality_menu.set(default_options[0])

        # Rad 2: Klipp-intervall (Start & Slut)
        self.trim_frame = ctk.CTkFrame(self.settings_card, fg_color="transparent")
        self.trim_frame.pack(fill="x", padx=16, pady=6)

        self.start_entry = ctk.CTkEntry(
            self.trim_frame, placeholder_text="Starttid (valfritt, t.ex. 00:15)", height=34
        )
        self.start_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))

        self.end_entry = ctk.CTkEntry(
            self.trim_frame, placeholder_text="Sluttid (valfritt, t.ex. 00:45)", height=34
        )
        self.end_entry.pack(side="left", fill="x", expand=True, padx=(8, 0))

        # Rad 3: Kryssrutor
        self.checks_frame = ctk.CTkFrame(self.settings_card, fg_color="transparent")
        self.checks_frame.pack(fill="x", padx=16, pady=(8, 8))

        self.playlist_var = ctk.BooleanVar(value=False)
        self.playlist_check = ctk.CTkCheckBox(
            self.checks_frame,
            text="Hela spellistan",
            variable=self.playlist_var,
            font=ctk.CTkFont(size=12),
            command=self.on_playlist_checkbox_toggle
        )
        self.playlist_check.pack(side="left", padx=(0, 24))

        self.sponsorblock_var = ctk.BooleanVar(value=False)
        self.sponsorblock_check = ctk.CTkCheckBox(
            self.checks_frame,
            text="Ta bort sponsorer (SponsorBlock)",
            variable=self.sponsorblock_var,
            font=ctk.CTkFont(size=12)
        )
        self.sponsorblock_check.pack(side="left")

        # Rad 4: Målmapp
        self.folder_frame = ctk.CTkFrame(self.settings_card, fg_color="transparent")
        self.folder_frame.pack(fill="x", padx=16, pady=(4, 14))

        self.folder_label = ctk.CTkLabel(
            self.folder_frame,
            text=f"Mapp: {os.path.basename(self.save_folder)}",
            font=ctk.CTkFont(size=12),
            text_color="#888888",
            anchor="w"
        )
        self.folder_label.pack(side="left", fill="x", expand=True)

        self.folder_btn = ctk.CTkButton(
            self.folder_frame,
            text="Ändra mapp",
            width=95,
            height=26,
            font=ctk.CTkFont(size=12),
            fg_color="#2b2b2b",
            hover_color="#3a3a3a",
            command=self.choose_folder
        )
        self.folder_btn.pack(side="right")

        # --- NEDLADDNINGSKNAPP & STATUS ---
        self.action_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.action_frame.pack(fill="x", padx=28, pady=(0, 8))

        self.download_btn = ctk.CTkButton(
            self.action_frame,
            text="Ladda ner",
            font=ctk.CTkFont(size=15, weight="bold"),
            height=44,
            command=self.handle_download_click
        )
        self.download_btn.pack(side="left", fill="x", expand=True, padx=(0, 10))

        self.open_folder_btn = ctk.CTkButton(
            self.action_frame,
            text="Öppna mapp",
            width=115,
            height=44,
            fg_color="#2b2b2b",
            hover_color="#3a3a3a",
            command=self.open_save_folder
        )
        self.open_folder_btn.pack(side="right")

        self.status_label = ctk.CTkLabel(self, text="Redo", text_color="#888888", font=ctk.CTkFont(size=12))
        self.status_label.pack(pady=(2, 4))

        self.progress_bar = ctk.CTkProgressBar(self, height=6)
        self.progress_bar.set(0)
        self.progress_bar.pack(fill="x", padx=28, pady=(0, 16))

    def on_playlist_checkbox_toggle(self):
        if self.playlist_var.get():
            self.download_btn.configure(text="Välj videor i spellista...")
        else:
            self.download_btn.configure(text="Ladda ner")

    def _on_url_changed(self, *args):
        if self._paste_after_id:
            self.after_cancel(self._paste_after_id)
        url = self.url_var.get().strip()
        if url.startswith(("http://", "https://")):
            self._paste_after_id = self.after(450, self.fetch_preview_thread)

    def open_save_folder(self):
        if os.path.exists(self.save_folder):
            os.startfile(self.save_folder)

    def choose_folder(self):
        folder = filedialog.askdirectory(initialdir=self.save_folder)
        if folder:
            self.save_folder = folder
            self.folder_label.configure(text=f"Mapp: {os.path.basename(self.save_folder) or self.save_folder}")

    def format_duration(self, seconds):
        if not seconds:
            return ""
        m, s = divmod(int(seconds), 60)
        h, m = divmod(m, 60)
        return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"

    # --- PREVIEW & AUTOMATISK KVALITETSANALYS ---
    def fetch_preview_thread(self):
        if self.is_downloading:
            return
        url = self.url_var.get().strip()
        if not url:
            return

        self._fetch_counter += 1
        req_id = self._fetch_counter
        self.is_fetching = True

        self.fetch_btn.configure(state="disabled", text="Hämtar...")
        self.thumb_label.configure(image="", text="Laddar...")
        self.status_label.configure(text="Läser av länk...", text_color="white")
        threading.Thread(target=self.fetch_preview, args=(url, req_id), daemon=True).start()

    def fetch_preview(self, url, req_id):
        is_pure_playlist_url = "youtube.com/playlist" in url or ("list=" in url and "watch?" not in url and "youtu.be/" not in url)
        ydl_opts = {
            "extract_flat": "in_playlist",
            "quiet": True,
            "no_warnings": True,
            "socket_timeout": 10,
            "noplaylist": not is_pure_playlist_url,
        }
        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=False)
                if req_id != self._fetch_counter:
                    return
                if not info:
                    raise ValueError("Ingen information hittades.")

                is_playlist = info.get("_type") == "playlist" or "entries" in info
                title = info.get("title", "Okänd titel")
                uploader = info.get("uploader") or info.get("channel") or "Okänd källa"

                if is_playlist:
                    entries = [e for e in info.get("entries", []) if e]
                    self.playlist_entries = entries
                    self.playlist_title = title
                    type_text = f"Spellista • {uploader}"
                    dur_text = f"{len(entries)} videor"
                    thumbs = info.get("thumbnails") or []
                    thumb_url = thumbs[-1].get("url") if thumbs else None
                    if not thumb_url and entries:
                        first_thumbs = entries[0].get("thumbnails") or []
                        thumb_url = first_thumbs[-1].get("url") if first_thumbs else entries[0].get("thumbnail")

                    options = [
                        "Video: Högsta tillgängliga (Auto)",
                        "Video: 1080p",
                        "Video: 720p",
                        "Ljud: WAV (Okomprimerat)",
                        "Ljud: MP3 (320 kbps)"
                    ]
                    best_choice = options[0]
                    self.after(0, lambda: self.playlist_var.set(True))
                    self.after(0, self.on_playlist_checkbox_toggle)
                else:
                    self.playlist_entries = []
                    self.playlist_title = ""
                    type_text = uploader
                    dur_str = self.format_duration(info.get("duration"))
                    dur_text = f"Längd: {dur_str}" if dur_str else ""
                    thumb_url = info.get("thumbnail")

                    formats = info.get("formats", [])
                    heights = sorted({f.get("height") for f in formats if f.get("height") and f.get("vcodec") != "none"}, reverse=True)
                    standard_heights = [h for h in heights if h in (2160, 1440, 1080, 720, 480)]
                    if not standard_heights and heights:
                        standard_heights = heights[:3]

                    options = []
                    for h in standard_heights:
                        label = f"Video: {h}p (4K)" if h == 2160 else (f"Video: {h}p (2K)" if h == 1440 else f"Video: {h}p")
                        options.append(label)
                    if not options:
                        options.append("Video: Högsta tillgängliga (Auto)")

                    options.extend(["Ljud: WAV (Okomprimerat)", "Ljud: MP3 (320 kbps)"])
                    best_choice = options[0]
                    self.after(0, lambda: self.playlist_var.set(False))
                    self.after(0, self.on_playlist_checkbox_toggle)

                self.after(0, lambda: self.update_preview_ui(title, type_text, dur_text, options, best_choice))
                self.after(0, lambda bc=best_choice: self.reset_fetch_ui(f"Redo • Vald kvalitet: {bc}", "#51cf66"))

            if thumb_url:
                try:
                    resp = requests.get(thumb_url, timeout=5)
                    resp.raise_for_status()
                    pil_img = Image.open(io.BytesIO(resp.content)).resize((176, 99), Image.Resampling.LANCZOS)
                    ctk_img = ctk.CTkImage(light_image=pil_img, dark_image=pil_img, size=(176, 99))
                    if req_id == self._fetch_counter:
                        self.after(0, lambda img=ctk_img: self.thumb_label.configure(image=img, text=""))
                except Exception:
                    if req_id == self._fetch_counter:
                        self.after(0, lambda: self.thumb_label.configure(text="Ingen bild"))
            else:
                self.after(0, lambda: self.thumb_label.configure(text="Ingen bild"))

        except Exception as e:
            if req_id == self._fetch_counter:
                err_msg = str(e)[:45]
                self.after(0, lambda: self.thumb_label.configure(text="Ingen bild"))
                self.after(0, lambda msg=err_msg: self.reset_fetch_ui(f"Kunde inte läsa länk: {msg}...", "#ff6b6b"))

    def reset_fetch_ui(self, status_text, color):
        self.is_fetching = False
        self.fetch_btn.configure(state="normal", text="Hämta info")
        if not self.is_downloading:
            self.download_btn.configure(state="normal")
        self.status_label.configure(text=status_text, text_color=color)

    def update_preview_ui(self, title, type_text, dur_text, options, best_choice):
        self.video_title_label.configure(text=title)
        self.channel_label.configure(text=type_text)
        self.duration_label.configure(text=dur_text)
        self.quality_menu.configure(values=options)
        self.quality_menu.set(best_choice)

    # --- HANTERA KLICK PÅ LADDA NER / SPELLISTEMENY ---
    def handle_download_click(self):
        if self.is_downloading:
            return
        url = self.url_var.get().strip()
        if not url:
            self.status_label.configure(text="Klistra in en giltig länk först!", text_color="#ff6b6b")
            return

        if self.playlist_var.get():
            if not self.playlist_entries:
                self.status_label.configure(text="Hämtar spellistans videor...", text_color="white")
                self.download_btn.configure(state="disabled")
                threading.Thread(target=self.load_playlist_and_open_menu, args=(url,), daemon=True).start()
            else:
                PlaylistManagerWindow(
                    self,
                    self.playlist_title or "Spellista",
                    self.playlist_entries,
                    self.start_playlist_download
                )
        else:
            self.start_download_thread(url, is_playlist=False)

    def load_playlist_and_open_menu(self, url):
        ydl_opts = {"extract_flat": "in_playlist", "quiet": True, "no_warnings": True, "noplaylist": False}
        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=False)
                entries = [e for e in info.get("entries", []) if e]
                if not entries:
                    raise ValueError("Hittade inga videor i spellistan.")
                self.playlist_entries = entries
                self.playlist_title = info.get("title", "Spellista")
                self.after(0, lambda: self.download_btn.configure(state="normal"))
                self.after(0, lambda: self.status_label.configure(text="Välj videor i spellistemenyn.", text_color="#51cf66"))
                self.after(0, lambda: PlaylistManagerWindow(
                    self, self.playlist_title, self.playlist_entries, self.start_playlist_download
                ))
        except Exception as e:
            err_msg = str(e)[:40]
            self.after(0, lambda: self.download_btn.configure(state="normal"))
            self.after(0, lambda msg=err_msg: self.status_label.configure(text=f"Kunde inte läsa spellista: {msg}", text_color="#ff6b6b"))

    def start_playlist_download(self, selected_indices, sort_mode):
        if not selected_indices:
            self.status_label.configure(text="Inga videor valda i spellistan.", text_color="#ff6b6b")
            return
        url = self.url_var.get().strip()
        self.start_download_thread(url, is_playlist=True, selected_indices=selected_indices, sort_mode=sort_mode)

    # --- NEDLADDNINGSLOGIK ---
    def parse_time(self, time_str):
        parts = [float(p) for p in time_str.strip().split(":")]
        if len(parts) == 1:
            return parts[0]
        elif len(parts) == 2:
            return parts[0] * 60 + parts[1]
        elif len(parts) == 3:
            return parts[0] * 3600 + parts[1] * 60 + parts[2]
        raise ValueError("Ogiltigt tidsformat")

    def progress_hook(self, d):
        if d["status"] == "downloading":
            total = d.get("total_bytes") or d.get("total_bytes_estimate")
            downloaded = d.get("downloaded_bytes", 0)
            info = d.get("info_dict", {})
            idx = info.get("playlist_index")
            count = info.get("n_entries")
            prefix = f"[{idx}/{count}] " if idx and count else ""

            if total:
                percent = min(downloaded / total, 1.0)
                pct_int = int(percent * 100)
                self.after(0, lambda p=percent: self.progress_bar.set(p))
                self.after(0, lambda t=f"{prefix}Laddar ner... {pct_int}%": self.status_label.configure(text=t, text_color="white"))
        elif d["status"] == "finished":
            self.after(0, lambda: self.progress_bar.set(1.0))
            self.after(0, lambda: self.status_label.configure(text="Bearbetar med FFmpeg...", text_color="white"))

    def postprocessor_hook(self, d):
        if d["status"] == "finished":
            self.after(0, lambda: self.progress_bar.set(1.0))
            self.after(0, lambda: self.status_label.configure(
                text="Klart! Filen är sparad i mappen.",
                text_color="#51cf66"
            ))

    def start_download_thread(self, url, is_playlist=False, selected_indices=None, sort_mode="Spellistans namn (01 - Titel)"):
        self.is_downloading = True
        self.download_btn.configure(state="disabled")
        self.fetch_btn.configure(state="disabled")
        self.progress_bar.set(0)
        self.status_label.configure(text="Startar nedladdning...", text_color="white")
        threading.Thread(
            target=self.download_media,
            args=(url, is_playlist, selected_indices, sort_mode),
            daemon=True
        ).start()

    def download_media(self, url, is_playlist, selected_indices, sort_mode):
        ffmpeg_path = imageio_ffmpeg.get_ffmpeg_exe()
        choice = self.quality_var.get()

        if is_playlist:
            if sort_mode == "Sortera per Kanal / Skapare":
                out_template = os.path.join(self.save_folder, "%(uploader|channel)s", "%(title)s.%(ext)s")
            elif sort_mode == "Sortera per Uppladdningsår":
                out_template = os.path.join(self.save_folder, "%(upload_date>%Y)s", "%(title)s.%(ext)s")
            elif sort_mode == "Ingen undermapp (direkt i vald mapp)":
                out_template = os.path.join(self.save_folder, "%(title)s.%(ext)s")
            else:
                out_template = os.path.join(self.save_folder, "%(playlist_title)s", "%(playlist_index)02d - %(title)s.%(ext)s")
        else:
            out_template = os.path.join(self.save_folder, "%(title)s.%(ext)s")

        ydl_opts = {
            "outtmpl": out_template,
            "ffmpeg_location": ffmpeg_path,
            "progress_hooks": [self.progress_hook],
            "postprocessor_hooks": [self.postprocessor_hook],
            "noplaylist": not is_playlist,
            "ignoreerrors": True,
            "windowsfilenames": True,
            "socket_timeout": 15,
        }

        if is_playlist and selected_indices:
            ydl_opts["playlist_items"] = ",".join(str(i) for i in selected_indices)

        start_txt = self.start_entry.get().strip()
        end_txt = self.end_entry.get().strip()
        if (start_txt or end_txt) and not is_playlist:
            if not (start_txt and end_txt):
                self.after(0, lambda: self.status_label.configure(text="Fyll i både starttid och sluttid!", text_color="#ff6b6b"))
                self.is_downloading = False
                self.after(0, lambda: self.download_btn.configure(state="normal"))
                self.after(0, lambda: self.fetch_btn.configure(state="normal"))
                return
            try:
                start_sec = self.parse_time(start_txt)
                end_sec = self.parse_time(end_txt)
                if end_sec <= start_sec:
                    raise ValueError("Sluttid måste vara efter starttid")
                ydl_opts["download_ranges"] = download_range_func(None, [(start_sec, end_sec)])
                ydl_opts["force_keyframes_at_cuts"] = True
            except Exception:
                self.after(0, lambda: self.status_label.configure(text="Fel tidsformat! Använd t.ex. 00:15 och 00:45", text_color="#ff6b6b"))
                self.is_downloading = False
                self.after(0, lambda: self.download_btn.configure(state="normal"))
                self.after(0, lambda: self.fetch_btn.configure(state="normal"))
                return

        postprocessors = []
        if self.sponsorblock_var.get():
            postprocessors.append({"key": "SponsorBlock", "categories": ["sponsor"]})
            postprocessors.append({"key": "ModifyChapters", "remove_sponsor_segments": ["sponsor"]})

        if "Ljud: WAV" in choice:
            ydl_opts["format"] = "bestaudio/best"
            postprocessors.append({"key": "FFmpegExtractAudio", "preferredcodec": "wav"})
        elif "Ljud: MP3" in choice:
            ydl_opts["format"] = "bestaudio/best"
            postprocessors.append({"key": "FFmpegExtractAudio", "preferredcodec": "mp3", "preferredquality": "320"})
        elif "Högsta tillgängliga" in choice:
            ydl_opts["format"] = "bestvideo+bestaudio/best"
            ydl_opts["merge_output_format"] = "mp4"
        else:
            height = "".join(filter(str.isdigit, choice.split("(")[0]))
            if height:
                ydl_opts["format"] = f"bestvideo[height<={height}]+bestaudio/best[height<={height}]"
            else:
                ydl_opts["format"] = "bestvideo+bestaudio/best"
            ydl_opts["merge_output_format"] = "mp4"

        if postprocessors:
            ydl_opts["postprocessors"] = postprocessors

        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                ydl.download([url])
            self.after(0, lambda: self.progress_bar.set(1.0))
            self.after(0, lambda: self.status_label.configure(
                text="Klart! Nedladdningen är färdig.",
                text_color="#51cf66"
            ))
        except Exception as e:
            err_msg = str(e)[:50]
            self.after(0, lambda msg=err_msg: self.status_label.configure(
                text=f"Fel: {msg}...",
                text_color="#ff6b6b"
            ))
        finally:
            self.is_downloading = False
            self.after(0, lambda: self.download_btn.configure(state="normal"))
            self.after(0, lambda: self.fetch_btn.configure(state="normal", text="Hämta info"))


if __name__ == "__main__":
    app = StudioMediaDownloader()
    app.mainloop()