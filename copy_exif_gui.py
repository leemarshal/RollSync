import os
import re
import threading
import subprocess
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

# --------- Utils ---------
ALLOWED_EXTS = {'.jpg', '.jpeg', '.tif', '.tiff', '.png', '.heic', '.dng', '.nef', '.arw', '.cr2', '.rw2', '.orf', '.raf'}

def natural_key(s: str):
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r'(\d+)', s)]

def sorted_images(folder: Path):
    files = []
    try:
        for p in folder.iterdir():
            if p.is_file() and p.suffix.lower() in ALLOWED_EXTS:
                files.append(p)
    except Exception:
        pass
    return sorted(files, key=lambda p: natural_key(p.name))

def exiftool_available():
    try:
        r = subprocess.run(["exiftool", "-ver"], capture_output=True, text=True)
        return r.returncode == 0
    except FileNotFoundError:
        return False

# --------- EXIF copy ---------
def copy_meta_exiftool(src: Path, dst: Path, dry_run=False, touch_fs_time=False, log_fn=lambda *_: None):
    base_cmd = [
        "exiftool",
        "-overwrite_original",
        "-P",
        "-tagsFromFile", str(src),
        "-GPS:all",
        "-EXIF:DateTimeOriginal",
        "-EXIF:CreateDate",
        "-EXIF:ModifyDate",
        str(dst),
    ]
    if dry_run:
        log_fn(f"[DRY-RUN] {' '.join(base_cmd)}")
        return True

    r = subprocess.run(base_cmd, capture_output=True, text=True)
    if r.returncode != 0:
        log_fn(f"[ERROR] {dst.name}: {r.stderr.strip()}")
        return False

    if touch_fs_time:
        tcmd = [
            "exiftool",
            "-overwrite_original",
            "-P",
            "-DateTimeOriginal>FileModifyDate",
            str(dst),
        ]
        r2 = subprocess.run(tcmd, capture_output=True, text=True)
        if r2.returncode != 0:
            log_fn(f"[WARN] set mtime failed on {dst.name}: {r2.stderr.strip()}")
    return True

# --------- GUI ---------
class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Copy GPS & DateTime (index-wise) — exiftool")
        self.geometry("820x560")
        self.minsize(820, 560)

        self.src_dir = tk.StringVar()
        self.dst_dir = tk.StringVar()
        self.dry_run = tk.BooleanVar(value=True)
        self.touch_fs_time = tk.BooleanVar(value=False)

        self._build_ui()

    def _build_ui(self):
        frm_top = ttk.Frame(self, padding=12)
        frm_top.pack(fill="x")

        # Source
        ttk.Label(frm_top, text="Source (folder to copy metadata from)").grid(row=0, column=0, sticky="w")
        ttk.Entry(frm_top, textvariable=self.src_dir, width=70).grid(row=1, column=0, padx=(0,8), pady=4, sticky="we", columnspan=2)
        ttk.Button(frm_top, text="Choose Folder", command=self.choose_src).grid(row=1, column=2, pady=4, sticky="e")

        # Dest
        ttk.Label(frm_top, text="Destination (folder to receive metadata)").grid(row=2, column=0, sticky="w")
        ttk.Entry(frm_top, textvariable=self.dst_dir, width=70).grid(row=3, column=0, padx=(0,8), pady=4, sticky="we", columnspan=2)
        ttk.Button(frm_top, text="Choose Folder", command=self.choose_dst).grid(row=3, column=2, pady=4, sticky="e")

        # Options
        frm_opts = ttk.Frame(self, padding=(12,0,12,8))
        frm_opts.pack(fill="x")
        ttk.Checkbutton(frm_opts, text="Dry run (log commands, no writes)", variable=self.dry_run).pack(side="left", padx=(0,14))
        ttk.Checkbutton(frm_opts, text="Align file modified time to shot time", variable=self.touch_fs_time).pack(side="left")

        # Actions
        frm_actions = ttk.Frame(self, padding=(12,0,12,8))
        frm_actions.pack(fill="x")
        ttk.Button(frm_actions, text="Preview pairs", command=self.preview_pairs).pack(side="left")
        ttk.Button(frm_actions, text="Start", command=self.start).pack(side="left", padx=8)

        # Progress
        frm_prog = ttk.Frame(self, padding=(12,0,12,0))
        frm_prog.pack(fill="x")
        self.pbar = ttk.Progressbar(frm_prog, mode="determinate")
        self.pbar.pack(fill="x")

        # Log
        frm_log = ttk.Frame(self, padding=12)
        frm_log.pack(fill="both", expand=True)
        self.log = tk.Text(frm_log, height=16, wrap="word")
        self.log.pack(fill="both", expand=True)
        self.log.config(state="disabled")

        # Footer
        frm_ft = ttk.Frame(self, padding=(12,0,12,12))
        frm_ft.pack(fill="x")
        ttk.Label(frm_ft, text="Warning: Do not edit files directly inside the Apple Photos library. Work in folders and re-import. Back up first.").pack(side="left")

    # ---------- Handlers ----------
    def choose_src(self):
        d = filedialog.askdirectory(title="Select source folder")
        if d:
            self.src_dir.set(d)

    def choose_dst(self):
        d = filedialog.askdirectory(title="Select destination folder")
        if d:
            self.dst_dir.set(d)

    def log_write(self, msg: str):
        self.log.config(state="normal")
        self.log.insert("end", msg + "\n")
        self.log.see("end")
        self.log.config(state="disabled")
        self.update_idletasks()

    def preview_pairs(self):
        src, dst = Path(self.src_dir.get()), Path(self.dst_dir.get())
        if not src.is_dir() or not dst.is_dir():
            messagebox.showwarning("Notice", "Select source and destination folders first.")
            return
        src_list = sorted_images(src)
        dst_list = sorted_images(dst)
        n = min(len(src_list), len(dst_list))
        self.log_write(f"Source files: {len(src_list)}, destination files: {len(dst_list)}. Pairs to process: {n}.")
        preview_n = min(36, n)
        for i in range(preview_n):
            self.log_write(f"[{i+1}] {src_list[i].name}  ->  {dst_list[i].name}")
        if n > preview_n:
            self.log_write(f"... (previewing the first {preview_n} of {n} total pairs)")

    def start(self):
        if not exiftool_available():
            messagebox.showerror("ExifTool missing", "ExifTool is not installed.\nInstall it via Homebrew: 'brew install exiftool' and try again.")
            return

        src, dst = Path(self.src_dir.get()), Path(self.dst_dir.get())
        if not src.is_dir() or not dst.is_dir():
            messagebox.showwarning("Notice", "Select source and destination folders first.")
            return

        self.log_write("Preparing job...")
        self.pbar["value"] = 0

        t = threading.Thread(target=self._run_copy, args=(src, dst, self.dry_run.get(), self.touch_fs_time.get()))
        t.daemon = True
        t.start()

    def _run_copy(self, src_dir: Path, dst_dir: Path, dry_run: bool, touch_fs_time: bool):
        try:
            src_list = sorted_images(src_dir)
            dst_list = sorted_images(dst_dir)

            if len(src_list) == 0 or len(dst_list) == 0:
                self.log_write("[ERROR] No images found. Check the extension filters.")
                return

            if len(src_list) != len(dst_list):
                self.log_write(f"[WARN] File counts differ. src={len(src_list)} dst={len(dst_list)}")
                self.log_write("Index-based matching works best when counts are equal. Unpaired items will be skipped.")

            n = min(len(src_list), len(dst_list))
            self.log_write(f"Pairs to process: {n} (dry_run={dry_run}, touch_mtime={touch_fs_time})")
            self._set_progress(0, n)

            ok, fail = 0, 0
            for i in range(n):
                s, d = src_list[i], dst_list[i]
                self.log_write(f"[{i+1}/{n}] {s.name}  ->  {d.name}")
                success = copy_meta_exiftool(s, d, dry_run=dry_run, touch_fs_time=touch_fs_time, log_fn=self.log_write)
                if success:
                    ok += 1
                else:
                    fail += 1
                self._set_progress(i+1, n)

            self.log_write(f"Finished: success {ok} / failure {fail}")
            if dry_run:
                self.log_write("Dry run made no changes. Disable it and run again.")
        except Exception as e:
            self.log_write(f"[FATAL] {e}")

    def _set_progress(self, cur, total):
        self.pbar["maximum"] = max(total, 1)
        self.pbar["value"] = cur
        self.update_idletasks()

if __name__ == "__main__":
    app = App()
    app.mainloop()
