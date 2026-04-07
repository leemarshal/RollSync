#!/usr/bin/env python3
"""RollSync — Copy EXIF metadata (GPS, dates) between paired image folders."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import threading
from datetime import datetime
from pathlib import Path
from typing import Optional

import tkinter as tk
from tkinter import ttk, filedialog, messagebox

ALLOWED_EXTS = {
    ".jpg", ".jpeg", ".tif", ".tiff", ".png", ".heic",
    ".dng", ".nef", ".arw", ".cr2", ".rw2", ".orf", ".raf",
}

SORT_FILENAME = "filename"
SORT_EXIF_DATE = "exif_date"


# ---------------------------------------------------------------------------
# Utilities
# ---------------------------------------------------------------------------

def find_exiftool() -> str | None:
    """Return the first working exiftool path, or None."""
    candidates = [
        "exiftool",
        "/opt/homebrew/bin/exiftool",
        "/usr/local/bin/exiftool",
    ]
    for path in candidates:
        try:
            r = subprocess.run(
                [path, "-ver"], capture_output=True, text=True, timeout=5,
            )
            if r.returncode == 0:
                return path
        except (FileNotFoundError, subprocess.TimeoutExpired):
            continue
    return None


def natural_key(s: str):
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", s)]


def list_images(folder: Path) -> list[Path]:
    try:
        return [
            p for p in folder.iterdir()
            if p.is_file() and p.suffix.lower() in ALLOWED_EXTS
        ]
    except Exception:
        return []


def sort_by_filename(files: list[Path]) -> list[Path]:
    return sorted(files, key=lambda p: natural_key(p.name))


def sort_by_exif_date(
    files: list[Path],
    exiftool_path: str = "exiftool",
    log_fn=lambda *_: None,
) -> list[Path]:
    """Sort *files* by EXIF DateTimeOriginal (batch read via exiftool -json).

    Files without a valid date fall back to the end, sorted by filename.
    """
    if not files:
        return []

    folder = files[0].parent
    try:
        r = subprocess.run(
            [exiftool_path, "-json", "-DateTimeOriginal", "-FileName",
             str(folder)],
            capture_output=True, text=True, timeout=60,
        )
        if r.returncode != 0:
            log_fn("[WARN] exiftool -json failed — falling back to filename sort")
            return sort_by_filename(files)

        data = json.loads(r.stdout)
        date_map: dict[str, datetime] = {}
        for item in data:
            fname = item.get("FileName", "")
            dt_str = item.get("DateTimeOriginal", "")
            if dt_str and "0000" not in dt_str[:4]:
                try:
                    date_map[fname] = datetime.strptime(
                        dt_str, "%Y:%m:%d %H:%M:%S",
                    )
                except ValueError:
                    pass

        file_set = {p.name for p in files}
        dated = [(p, date_map[p.name]) for p in files if p.name in date_map]
        undated = [p for p in files if p.name not in date_map]

        dated.sort(key=lambda x: x[1])
        undated.sort(key=lambda p: natural_key(p.name))

        n_dated = len(dated)
        if undated:
            log_fn(
                f"[INFO] {n_dated} files sorted by EXIF date, "
                f"{len(undated)} without date appended by filename"
            )
        return [p for p, _ in dated] + undated

    except Exception as exc:
        log_fn(f"[WARN] EXIF date sort failed ({exc}) — falling back to filename")
        return sort_by_filename(files)


def copy_meta_exiftool(
    src: Path,
    dst: Path,
    exiftool_path: str = "exiftool",
    dry_run: bool = False,
    touch_fs_time: bool = False,
    log_fn=lambda *_: None,
) -> bool:
    base_cmd = [
        exiftool_path,
        "-overwrite_original", "-P",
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
            exiftool_path,
            "-overwrite_original", "-P",
            "-DateTimeOriginal>FileModifyDate",
            str(dst),
        ]
        r2 = subprocess.run(tcmd, capture_output=True, text=True)
        if r2.returncode != 0:
            log_fn(f"[WARN] set mtime failed on {dst.name}: {r2.stderr.strip()}")

    return True


# ---------------------------------------------------------------------------
# GUI
# ---------------------------------------------------------------------------

class RollSyncApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("RollSync")
        self.geometry("880x640")
        self.minsize(860, 580)

        self.exiftool_path = find_exiftool()

        self.src_dir = tk.StringVar()
        self.dst_dir = tk.StringVar()
        self.dry_run = tk.BooleanVar(value=True)
        self.touch_fs_time = tk.BooleanVar(value=False)
        self.sort_mode = tk.StringVar(value=SORT_FILENAME)

        self._running = False
        self._build_ui()

        if not self.exiftool_path:
            self.after(500, self._warn_no_exiftool)

    # ---- UI ----------------------------------------------------------------

    def _build_ui(self):
        style = ttk.Style()
        if sys.platform == "darwin":
            style.theme_use("aqua")
        style.configure("H.TLabel", font=("system", 13, "bold"))

        pad = dict(padx=16, pady=(0, 0))
        main = ttk.Frame(self, padding=16)
        main.pack(fill="both", expand=True)

        # Source
        ttk.Label(main, text="Source  (metadata donor — e.g. iPhone shots)",
                  style="H.TLabel").pack(anchor="w")
        frm_src = ttk.Frame(main)
        frm_src.pack(fill="x", pady=(4, 8))
        ttk.Entry(frm_src, textvariable=self.src_dir).pack(
            side="left", fill="x", expand=True, padx=(0, 8))
        ttk.Button(frm_src, text="Browse…",
                   command=self._choose_src).pack(side="right")

        # Source sort order
        frm_sort = ttk.Frame(main)
        frm_sort.pack(fill="x", pady=(0, 12))
        ttk.Label(frm_sort, text="Sort source by:").pack(side="left", padx=(0, 8))
        ttk.Radiobutton(
            frm_sort, text="Filename (natural order)",
            variable=self.sort_mode, value=SORT_FILENAME,
        ).pack(side="left", padx=(0, 14))
        ttk.Radiobutton(
            frm_sort, text="EXIF DateTaken (촬영 시간순)",
            variable=self.sort_mode, value=SORT_EXIF_DATE,
        ).pack(side="left")

        # Destination
        ttk.Label(main, text="Destination  (metadata receiver — e.g. film scans)",
                  style="H.TLabel").pack(anchor="w")
        frm_dst = ttk.Frame(main)
        frm_dst.pack(fill="x", pady=(4, 12))
        ttk.Entry(frm_dst, textvariable=self.dst_dir).pack(
            side="left", fill="x", expand=True, padx=(0, 8))
        ttk.Button(frm_dst, text="Browse…",
                   command=self._choose_dst).pack(side="right")

        # Options
        frm_opts = ttk.LabelFrame(main, text="Options", padding=8)
        frm_opts.pack(fill="x", pady=(0, 10))
        ttk.Checkbutton(
            frm_opts, text="Dry run (log only, no writes)",
            variable=self.dry_run,
        ).pack(anchor="w")
        ttk.Checkbutton(
            frm_opts, text="Set file modified time → shot time",
            variable=self.touch_fs_time,
        ).pack(anchor="w")

        # Actions
        frm_act = ttk.Frame(main)
        frm_act.pack(fill="x", pady=(0, 6))
        self.btn_preview = ttk.Button(
            frm_act, text="Preview Pairs", command=self._preview)
        self.btn_preview.pack(side="left", padx=(0, 8))
        self.btn_start = ttk.Button(
            frm_act, text="Start Copy", command=self._start)
        self.btn_start.pack(side="left")
        self.status_var = tk.StringVar(value="Ready")
        ttk.Label(frm_act, textvariable=self.status_var).pack(side="right")

        # Progress
        self.pbar = ttk.Progressbar(main, mode="determinate")
        self.pbar.pack(fill="x", pady=(0, 6))

        # Log
        frm_log = ttk.LabelFrame(main, text="Log", padding=4)
        frm_log.pack(fill="both", expand=True)
        self.log_text = tk.Text(frm_log, height=12, wrap="word",
                                font=("Menlo", 11))
        sb = ttk.Scrollbar(frm_log, orient="vertical",
                           command=self.log_text.yview)
        self.log_text.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.log_text.pack(fill="both", expand=True)
        self.log_text.config(state="disabled")

    # ---- Helpers -----------------------------------------------------------

    def _warn_no_exiftool(self):
        messagebox.showwarning(
            "ExifTool Not Found",
            "ExifTool is required but was not found.\n\n"
            "Install via Homebrew:\n"
            "  brew install exiftool\n\n"
            "Then restart RollSync.",
        )

    def _choose_src(self):
        d = filedialog.askdirectory(title="Select source folder")
        if d:
            self.src_dir.set(d)

    def _choose_dst(self):
        d = filedialog.askdirectory(title="Select destination folder")
        if d:
            self.dst_dir.set(d)

    def _log(self, msg: str):
        self.log_text.config(state="normal")
        self.log_text.insert("end", msg + "\n")
        self.log_text.see("end")
        self.log_text.config(state="disabled")
        self.update_idletasks()

    def _get_sorted_src(self, folder: Path) -> list[Path]:
        images = list_images(folder)
        if self.sort_mode.get() == SORT_EXIF_DATE:
            if self.exiftool_path:
                return sort_by_exif_date(
                    images, self.exiftool_path, log_fn=self._log)
            self._log("[WARN] ExifTool not found — falling back to filename sort")
        return sort_by_filename(images)

    @staticmethod
    def _get_sorted_dst(folder: Path) -> list[Path]:
        return sort_by_filename(list_images(folder))

    # ---- Actions -----------------------------------------------------------

    def _preview(self):
        src, dst = Path(self.src_dir.get()), Path(self.dst_dir.get())
        if not src.is_dir() or not dst.is_dir():
            messagebox.showwarning(
                "Notice", "Select both source and destination folders first.")
            return

        sort_label = ("EXIF DateTaken" if self.sort_mode.get() == SORT_EXIF_DATE
                      else "Filename")
        self._log(f"--- Preview (source sort: {sort_label}) ---")

        src_list = self._get_sorted_src(src)
        dst_list = self._get_sorted_dst(dst)
        n = min(len(src_list), len(dst_list))

        self._log(f"Source: {len(src_list)} files  |  "
                  f"Destination: {len(dst_list)} files  →  {n} pairs")
        if len(src_list) != len(dst_list):
            self._log(f"[WARN] Count mismatch — only {n} pairs will be processed")

        show_n = min(50, n)
        for i in range(show_n):
            self._log(f"  [{i+1:3d}] {src_list[i].name}  →  {dst_list[i].name}")
        if n > show_n:
            self._log(f"  … ({n - show_n} more pairs not shown)")
        self._log("")

    def _start(self):
        if self._running:
            messagebox.showinfo("Busy", "A copy operation is already running.")
            return
        if not self.exiftool_path:
            messagebox.showerror(
                "ExifTool Not Found",
                "ExifTool is required.\nInstall: brew install exiftool")
            return

        src, dst = Path(self.src_dir.get()), Path(self.dst_dir.get())
        if not src.is_dir() or not dst.is_dir():
            messagebox.showwarning(
                "Notice", "Select both source and destination folders first.")
            return

        self._running = True
        self.btn_start.config(state="disabled")
        self.btn_preview.config(state="disabled")
        self.pbar["value"] = 0
        self.status_var.set("Running…")

        t = threading.Thread(
            target=self._run_copy,
            args=(src, dst, self.dry_run.get(), self.touch_fs_time.get()),
            daemon=True,
        )
        t.start()

    def _run_copy(self, src_dir: Path, dst_dir: Path,
                  dry_run: bool, touch_fs_time: bool):
        try:
            self._log("--- Starting copy ---")
            src_list = self._get_sorted_src(src_dir)
            dst_list = self._get_sorted_dst(dst_dir)

            if not src_list or not dst_list:
                self._log("[ERROR] No images found — check extensions.")
                return

            if len(src_list) != len(dst_list):
                self._log(
                    f"[WARN] Count mismatch: src={len(src_list)}, "
                    f"dst={len(dst_list)}")

            n = min(len(src_list), len(dst_list))
            self._log(f"Processing {n} pairs  "
                      f"(dry_run={dry_run}, touch_mtime={touch_fs_time})")
            self.pbar["maximum"] = max(n, 1)

            ok = fail = 0
            for i in range(n):
                s, d = src_list[i], dst_list[i]
                self._log(f"[{i+1}/{n}] {s.name}  →  {d.name}")
                success = copy_meta_exiftool(
                    s, d,
                    exiftool_path=self.exiftool_path,
                    dry_run=dry_run,
                    touch_fs_time=touch_fs_time,
                    log_fn=self._log,
                )
                if success:
                    ok += 1
                else:
                    fail += 1
                self.pbar["value"] = i + 1
                self.update_idletasks()

            self._log(f"Done — {ok} succeeded, {fail} failed")
            if dry_run:
                self._log("(Dry run — no files were modified)")
            self._log("")

        except Exception as exc:
            self._log(f"[FATAL] {exc}")
        finally:
            self._running = False
            self.btn_start.config(state="normal")
            self.btn_preview.config(state="normal")
            self.status_var.set("Ready")


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main():
    app = RollSyncApp()
    app.mainloop()


if __name__ == "__main__":
    main()
