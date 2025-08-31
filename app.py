import os
import sys
import json
import threading
import subprocess
import time
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from tkinter.scrolledtext import ScrolledText

# External deps
import yt_dlp
import imageio_ffmpeg as ffmpeg

APP_NAME = "YouTube 4K Upscaler"

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(APP_NAME)
        self.geometry("900x660")
        self.minsize(800, 600)
        try:
            self.iconbitmap(default=None)
        except Exception:
            pass

        self.app_dir = os.path.dirname(os.path.abspath(__file__))
        self.config_path = os.path.join(self.app_dir, "config.json")
        self.output_dir = self._load_config().get("output_dir", os.path.join(self.app_dir, "output"))
        os.makedirs(self.output_dir, exist_ok=True)

        # State for UI progress and charts
        self._lock = threading.Lock()
        self.speed_history = []  # MiB/s
        self.max_speed_points = 120  # last N points

        self._build_ui()

    def _load_config(self):
        try:
            with open(self.config_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}

    def _save_config(self):
        try:
            with open(self.config_path, "w", encoding="utf-8") as f:
                json.dump({"output_dir": self.output_dir}, f, indent=2)
        except Exception:
            pass

    def _build_ui(self):
        container = ttk.Frame(self, padding=12)
        container.pack(fill=tk.BOTH, expand=True)

        # URL row
        url_row = ttk.Frame(container)
        url_row.pack(fill=tk.X, pady=(0, 8))
        ttk.Label(url_row, text="YouTube URL:").pack(side=tk.LEFT)
        self.url_var = tk.StringVar()
        self.url_entry = ttk.Entry(url_row, textvariable=self.url_var)
        self.url_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=8)
        self.start_btn = ttk.Button(url_row, text="Download & Upscale to 4K", command=self.on_start)
        self.start_btn.pack(side=tk.RIGHT)

        # Output folder row
        out_row = ttk.Frame(container)
        out_row.pack(fill=tk.X, pady=(0, 8))
        ttk.Label(out_row, text="Output folder:").pack(side=tk.LEFT)
        self.out_label_var = tk.StringVar(value=self.output_dir)
        out_label = ttk.Label(out_row, textvariable=self.out_label_var)
        out_label.pack(side=tk.LEFT, padx=8)
        ttk.Button(out_row, text="Browse...", command=self.choose_output_folder).pack(side=tk.RIGHT)
        ttk.Button(out_row, text="Open Folder", command=self.open_output_folder).pack(side=tk.RIGHT, padx=(0, 8))

        # Audio options
        audio_frame = ttk.LabelFrame(container, text="Audio enhancement")
        audio_frame.pack(fill=tk.X, pady=(0, 8))
        self.hifi_audio_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(audio_frame, text="Hi‑Fi audio (48 kHz resample, loudness normalize + light compression)",
                        variable=self.hifi_audio_var).pack(anchor=tk.W)
        bitrate_row = ttk.Frame(audio_frame)
        bitrate_row.pack(fill=tk.X, pady=(4, 0))
        ttk.Label(bitrate_row, text="Audio bitrate:").pack(side=tk.LEFT)
        self.bitrate_var = tk.StringVar(value="320k")
        bitrate_box = ttk.Combobox(bitrate_row, textvariable=self.bitrate_var, state="readonly",
                                   values=["192k", "256k", "320k"])
        bitrate_box.pack(side=tk.LEFT, padx=8)

        # Progress and charts
        prog_frame = ttk.LabelFrame(container, text="Progress")
        prog_frame.pack(fill=tk.BOTH, expand=False, pady=(0, 8))

        # Download progress
        dl_row = ttk.Frame(prog_frame)
        dl_row.pack(fill=tk.X, padx=8, pady=(6, 2))
        self.dl_label_var = tk.StringVar(value="Download: 0%")
        ttk.Label(dl_row, textvariable=self.dl_label_var).pack(side=tk.LEFT)
        self.dl_pct = tk.DoubleVar(value=0.0)
        self.dl_bar = ttk.Progressbar(prog_frame, maximum=100.0, variable=self.dl_pct)
        self.dl_bar.pack(fill=tk.X, padx=8)

        # Speed chart
        chart_row = ttk.Frame(prog_frame)
        chart_row.pack(fill=tk.BOTH, expand=False, padx=8, pady=(6, 8))
        ttk.Label(chart_row, text="Download speed (MiB/s)").pack(anchor=tk.W)
        self.chart_canvas = tk.Canvas(chart_row, height=100, background="#111", highlightthickness=1, highlightbackground="#444")
        self.chart_canvas.pack(fill=tk.X, expand=True)

        # Encode progress
        enc_row = ttk.Frame(prog_frame)
        enc_row.pack(fill=tk.X, padx=8, pady=(6, 2))
        self.enc_label_var = tk.StringVar(value="Encoding: 0%")
        ttk.Label(enc_row, textvariable=self.enc_label_var).pack(side=tk.LEFT)
        self.enc_pct = tk.DoubleVar(value=0.0)
        self.enc_bar = ttk.Progressbar(prog_frame, maximum=100.0, variable=self.enc_pct)
        self.enc_bar.pack(fill=tk.X, padx=8)

        # Log output
        self.log = ScrolledText(container, height=12, wrap=tk.WORD, state=tk.DISABLED)
        self.log.pack(fill=tk.BOTH, expand=True)

        tip = ttk.Label(container, foreground="#666",
                        text="Tip: This downloads best quality, upscales to 4K (libx264), and enhances audio. Choose your output folder above.")
        tip.pack(anchor=tk.W, pady=(6, 0))

    def choose_output_folder(self):
        try:
            selected = filedialog.askdirectory(initialdir=self.output_dir or self.app_dir, title="Choose output folder")
        except Exception:
            selected = None
        if selected:
            self.output_dir = selected
            os.makedirs(self.output_dir, exist_ok=True)
            self.out_label_var.set(self.output_dir)
            self._save_config()

    def open_output_folder(self):
        path = self.output_dir
        try:
            if sys.platform.startswith("win"):
                os.startfile(path)  # type: ignore[attr-defined]
            elif sys.platform == "darwin":
                subprocess.Popen(["open", path])
            else:
                subprocess.Popen(["xdg-open", path])
        except Exception as e:
            self._log(f"Could not open folder: {e}")

    def on_start(self):
        url = self.url_var.get().strip()
        if not url:
            messagebox.showwarning(APP_NAME, "Please paste a YouTube URL.")
            return
        self.start_btn.config(state=tk.DISABLED)
        # Reset progress UI
        self.dl_pct.set(0.0)
        self.dl_label_var.set("Download: 0%")
        self.enc_pct.set(0.0)
        self.enc_label_var.set("Encoding: 0%")
        self.speed_history = []
        self._draw_speed_chart()
        self._log("Starting... This may take a while depending on video length and your CPU speed.")
        t = threading.Thread(target=self._worker, args=(url,), daemon=True)
        t.start()

    def _worker(self, url: str):
        try:
            # Ensure FFmpeg is available (downloaded via imageio-ffmpeg on first use)
            self._log("Preparing FFmpeg binary (first run may download it)...")
            ffmpeg_exe = ffmpeg.get_ffmpeg_exe()
            ffmpeg_dir = os.path.dirname(ffmpeg_exe)
            # Ensure the ffmpeg dir is on PATH for any sub-tools and child processes
            try:
                os.environ["PATH"] = ffmpeg_dir + os.pathsep + os.environ.get("PATH", "")
            except Exception:
                pass
            self._log(f"FFmpeg ready: {ffmpeg_exe}")

            # Download with yt-dlp (merge to mp4 using the FFmpeg we located)
            temp_outtmpl = os.path.join(self.output_dir, "%(title).200B.%(ext)s")

            def ydl_hook(d):
                try:
                    status = d.get('status')
                    if status == 'downloading':
                        total = d.get('total_bytes') or d.get('total_bytes_estimate') or 0
                        downloaded = d.get('downloaded_bytes') or 0
                        pct = (downloaded / total * 100.0) if total else 0.0
                        speed_bps = d.get('speed') or 0
                        if not speed_bps:
                            speed_bps = self._parse_speed_str(d.get('_speed_str') or "0")
                        eta = d.get('eta')
                        self._update_download_progress(pct, speed_bps, eta)
                    elif status == 'finished':
                        fname = d.get('filename') or d.get('tmpfilename')
                        if fname:
                            self._log(f"Download finished: {fname}")
                        self._update_download_progress(100.0, 0, None)
                except Exception:
                    pass

            ydl_opts = {
                'format': 'bv*+ba/b',
                'outtmpl': temp_outtmpl,
                'noplaylist': True,
'merge_output_format': 'mkv',
'ffmpeg_location': ffmpeg_exe,
                'windowsfilenames': True,
                'progress_hooks': [ydl_hook],
'quiet': True,
                'paths': {'home': None, 'temp': None},
                'continuedl': True,
'no_warnings': True,
                'prefer_ffmpeg': True,
            }

            self._log("Fetching video info and downloading best streams...")
            # Make sure yt-dlp writes temp and final files to our chosen output folder
            ydl_opts['paths'] = {'home': self.output_dir, 'temp': self.output_dir}
            start_ts = time.time()
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=True)

            # Determine downloaded file path (prefer the merged MKV created for this run)
            final_in = None
            # First try yt-dlp provided paths
            if isinstance(info, dict):
                rd = info.get('requested_downloads')
                if rd and isinstance(rd, list):
                    # Some builds include a merged 'filepath' in the first item
                    for item in rd:
                        if isinstance(item, dict) and str(item.get('filepath', '')).lower().endswith('.mkv'):
                            final_in = item['filepath']
                            break
                if not final_in:
                    merged = info.get('filepath') or info.get('filename')
                    if merged and str(merged).lower().endswith('.mkv'):
                        final_in = merged

            # If still not found, find the newest MKV created during this download
            if not final_in or not os.path.exists(final_in):
                mkv_candidates = [
                    os.path.join(self.output_dir, f)
                    for f in os.listdir(self.output_dir)
                    if f.lower().endswith('.mkv') and os.path.getmtime(os.path.join(self.output_dir, f)) >= (start_ts - 5)
                ]
                if mkv_candidates:
                    final_in = max(mkv_candidates, key=lambda p: os.path.getmtime(p))

            if not final_in or not os.path.exists(final_in):
                raise RuntimeError("Could not locate the merged MKV file. Check the log for yt-dlp errors.")

            if not final_in or not os.path.exists(final_in):
                raise RuntimeError("Could not locate the downloaded file.")

            base_title = os.path.splitext(os.path.basename(final_in))[0]
            out_path = os.path.join(self.output_dir, f"{base_title} [4K Enhanced].mkv")

            # Audio settings
            hi_fi = bool(self.hifi_audio_var.get())
            abitrate = self.bitrate_var.get() if hi_fi else "192k"
            af_filter = "loudnorm=I=-16:TP=-1.5:LRA=11"
            if hi_fi:
                af_filter += ",acompressor=threshold=-18dB:ratio=2:attack=5:release=50:makeup=3,aresample=48000:resampler=soxr"

            # Determine duration for encoding progress
            duration = 0
            if isinstance(info, dict):
                duration = int(info.get('duration') or 0)

            self._log("Starting 4K upscale + audio enhancement (this re-encodes the video)...")
            # Build FFmpeg command with progress reporting
            cmd = [
                ffmpeg_exe,
                '-hide_banner',
                '-y',
                '-i', final_in,
                '-vf', 'scale=3840:2160:flags=lanczos',
                '-c:v', 'libx264',
                '-preset', 'slow',
                '-crf', '19',
                '-pix_fmt', 'yuv420p',
                '-c:a', 'aac',
                '-b:a', abitrate,
                '-af', af_filter,
                '-progress', 'pipe:1',
                '-nostats',
                out_path,
            ]

            self._log("Encoding in progress...")
            proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
            enc_percent = 0.0
            last_update = 0.0
            # Parse progress lines like key=value
            while True:
                line = proc.stdout.readline()
                if not line and proc.poll() is not None:
                    break
                if not line:
                    time.sleep(0.05)
                    continue
                line = line.strip()
                if '=' not in line:
                    continue
                key, val = line.split('=', 1)
                if key == 'out_time_ms':
                    try:
                        out_ms = int(val)
                        if duration > 0:
                            enc_percent = min(100.0, (out_ms / 1000000.0) / duration * 100.0)
                    except Exception:
                        pass
                elif key == 'speed':
                    speed = val
                    # Throttle UI updates a bit
                    now = time.time()
                    if now - last_update > 0.1:
                        self._update_encode_progress(enc_percent, speed)
                        last_update = now
                elif key == 'progress' and val == 'end':
                    self._update_encode_progress(100.0, None)

            rc = proc.wait()
            if rc != 0:
                err = proc.stderr.read() if proc.stderr else ''
                raise RuntimeError(f"FFmpeg failed with exit code {rc}. Details: {err[:500]}")

            self._log(f"Done! Output saved to: {out_path}")
            self._log("You can now play the file offline.")
        except Exception as e:
            self._log(f"Error: {e}")
            messagebox.showerror(APP_NAME, f"Something went wrong:\n{e}")
        finally:
            self.start_btn.config(state=tk.NORMAL)

    def _update_download_progress(self, pct: float, speed_bps: float, eta_seconds):
        def _do():
            self.dl_pct.set(max(0.0, min(100.0, pct)))
            speed_mib = (speed_bps or 0) / (1024.0 * 1024.0)
            if speed_mib:
                label = f"Download: {pct:.1f}% — {speed_mib:.2f} MiB/s"
            else:
                label = f"Download: {pct:.1f}%"
            if eta_seconds is not None:
                label += f" — ETA {self._fmt_eta(eta_seconds)}"
            self.dl_label_var.set(label)
            # Update chart history
            if speed_mib > 0:
                self.speed_history.append(speed_mib)
                if len(self.speed_history) > self.max_speed_points:
                    self.speed_history = self.speed_history[-self.max_speed_points:]
            self._draw_speed_chart()
        self.after(0, _do)

    def _update_encode_progress(self, pct: float, speed_str: str | None):
        def _do():
            pct_c = max(0.0, min(100.0, pct))
            self.enc_pct.set(pct_c)
            if speed_str:
                self.enc_label_var.set(f"Encoding: {pct_c:.1f}% — speed {speed_str}")
            else:
                self.enc_label_var.set(f"Encoding: {pct_c:.1f}%")
        self.after(0, _do)

    def _parse_speed_str(self, s: str) -> float:
        # Convert strings like "1.23MiB/s" or "512.0KiB/s" to bytes/sec
        try:
            s = s.strip()
            if not s:
                return 0.0
            if s.endswith("/s"):
                s = s[:-2]
            units = [("GiB", 1024**3), ("MiB", 1024**2), ("KiB", 1024), ("GB", 1000**3), ("MB", 1000**2), ("KB", 1000)]
            for u, mult in units:
                if s.endswith(u):
                    val = float(s[:-len(u)])
                    return val * mult
            # Fallback plain bytes
            return float(s)
        except Exception:
            return 0.0

    def _fmt_eta(self, seconds: int) -> str:
        try:
            seconds = int(seconds)
            m, s = divmod(seconds, 60)
            h, m = divmod(m, 60)
            if h:
                return f"{h}h {m}m {s}s"
            if m:
                return f"{m}m {s}s"
            return f"{s}s"
        except Exception:
            return "--"

    def _draw_speed_chart(self):
        c = self.chart_canvas
        if not c:
            return
        c.delete("all")
        w = c.winfo_width() or 400
        h = c.winfo_height() or 100
        # axes
        c.create_rectangle(0, 0, w, h, outline="#444", fill="#111")
        if not self.speed_history:
            c.create_text(6, h/2, anchor=tk.W, fill="#888", text="Waiting for download...")
            return
        maxv = max(self.speed_history) or 1.0
        # Draw grid lines
        for i in range(1, 4):
            y = h - (h * i / 4)
            c.create_line(0, y, w, y, fill="#222")
        # Map points across width
        n = len(self.speed_history)
        xs = [int(i * (w-10) / max(1, self.max_speed_points-1)) for i in range(max(self.max_speed_points - n, 0), self.max_speed_points)]
        ys = [int(h - (v / maxv) * (h-10) - 5) for v in ([0.0] * (self.max_speed_points - n) + self.speed_history)][-len(xs):]
        points = []
        for x, y in zip(xs, ys):
            points.extend([x+5, y])
        if len(points) >= 4:
            c.create_line(*points, fill="#33ccff", width=2)
        # Annotate max
        c.create_text(w-6, 6, anchor=tk.NE, fill="#aaa", text=f"max {maxv:.2f} MiB/s")

    def _log(self, msg: str, replace_line: bool = False):
        def _do():
            self.log.config(state=tk.NORMAL)
            if replace_line:
                # Replace the last line (used for progress updates)
                self.log.delete("end-2l", "end-1c")
                self.log.insert(tk.END, f"{msg}\n")
            else:
                self.log.insert(tk.END, f"{msg}\n")
            self.log.see(tk.END)
            self.log.config(state=tk.DISABLED)
        self.after(0, _do)


if __name__ == "__main__":
    app = App()
    app.mainloop()

