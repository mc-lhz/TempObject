#!/usr/bin/env python3
from __future__ import annotations

import os
import queue
import sys
import threading
import time
import tkinter as tk
from dataclasses import dataclass, field
from tkinter import filedialog, messagebox, ttk
from typing import Dict, Optional

from flv_real import AUDIO_CODECS, VIDEO_CODECS, Fetcher, FlvReceiver, FlvTag, Output, TrafficStats, run_stream


@dataclass
class WorkerState:
    index: int
    status: str = "Idle"
    payload_bytes: int = 0
    tags: int = 0
    video_tags: int = 0
    audio_tags: int = 0
    errors: int = 0
    reconnects: int = 0
    timestamp_ms: int = 0
    width: Optional[int] = None
    height: Optional[int] = None
    video_codec: Optional[int] = None
    audio_codec: Optional[int] = None
    error: str = ""
    output: str = ""
    lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    def snapshot(self) -> Dict[str, object]:
        with self.lock:
            return {
                "index": self.index,
                "status": self.status,
                "payload_bytes": self.payload_bytes,
                "tags": self.tags,
                "video_tags": self.video_tags,
                "audio_tags": self.audio_tags,
                "errors": self.errors,
                "reconnects": self.reconnects,
                "timestamp_ms": self.timestamp_ms,
                "width": self.width,
                "height": self.height,
                "video_codec": self.video_codec,
                "audio_codec": self.audio_codec,
                "error": self.error,
                "output": self.output,
            }


class FlvWorker(threading.Thread):
    def __init__(
        self,
        index: int,
        config: Dict[str, object],
        state: WorkerState,
        stop_event: threading.Event,
        log_queue: "queue.Queue[tuple[int, str]]",
    ) -> None:
        super().__init__(daemon=True)
        self.index = index
        self.config = config
        self.state = state
        self.stop_event = stop_event
        self.log_queue = log_queue

    def log(self, message: str) -> None:
        self.log_queue.put((self.index, message))

    def update(self, stats: TrafficStats, status: Optional[str] = None) -> None:
        with self.state.lock:
            self.state.payload_bytes = stats.payload_bytes
            self.state.tags = stats.tags
            self.state.video_tags = stats.video_tags
            self.state.audio_tags = stats.audio_tags
            self.state.errors = max(self.state.errors, stats.errors)
            self.state.reconnects = stats.reconnects
            self.state.timestamp_ms = stats.timestamp_ms
            self.state.width = stats.width
            self.state.height = stats.height
            self.state.video_codec = stats.video_codec
            self.state.audio_codec = stats.audio_codec
            if status is not None:
                self.state.status = status

    def run(self) -> None:
        stats = TrafficStats()
        output: Optional[Output] = None
        delay = float(self.config.get("start_delay", 0.0))
        if delay:
            self.update(stats, "Waiting")
            if self.stop_event.wait(delay):
                self.update(stats, "Stopped")
                return
        self.update(stats, "Connecting")
        fetcher = Fetcher(
            headers=self.config["headers"],
            cookie=self.config.get("cookie"),
            user_agent=self.config.get("user_agent"),
            insecure=bool(self.config["insecure"]),
            timeout=float(self.config["timeout"]),
            retries=int(self.config["retries"]),
        )
        last_update = 0.0

        def on_connect(receiver: FlvReceiver) -> None:
            nonlocal output
            if bool(self.config["save"]) and output is None:
                stamp = time.strftime("%Y%m%d_%H%M%S")
                path = os.path.join(str(self.config["output_dir"]), f"T{self.index}_{stamp}.flv")
                output = Output(path)
                output.write(receiver.prefix)
                with self.state.lock:
                    self.state.output = path
            self.update(stats, "Running")
            self.log(
                f"connected FLV v{receiver.header[3]} flags=0x{receiver.header[4]:02x}"
            )

        def on_tag(tag: FlvTag) -> None:
            nonlocal last_update
            if output is not None:
                output.write(tag.raw)
            now = time.monotonic()
            if now - last_update >= 0.25:
                self.update(stats)
                last_update = now

        def on_reconnect(exc: Exception, count: int) -> None:
            self.log(f"reconnect #{count}: {exc}")

        try:
            result = run_stream(
                str(self.config["url"]),
                fetcher,
                stats,
                stop_event=self.stop_event,
                duration=float(self.config["duration"]),
                max_reconnects=int(self.config["max_reconnects"]),
                on_connect=on_connect,
                on_tag=on_tag,
                on_reconnect=on_reconnect,
            )
            if result == "stopped":
                self.update(stats, "Stopped")
            else:
                self.update(stats, "Finished")
        except Exception as exc:
            with self.state.lock:
                self.state.error = str(exc)
                self.state.status = "Error"
                self.state.errors += 1
            self.log(f"fatal: {exc}")
        finally:
            if output is not None:
                try:
                    output.close()
                except Exception:
                    pass
            fetcher.close()
            self.update(stats)


def parse_headers(text: str) -> Dict[str, str]:
    headers: Dict[str, str] = {}
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if ":" not in line:
            raise ValueError(f"invalid header line: {line}")
        name, value = line.split(":", 1)
        headers[name.strip()] = value.strip()
    return headers


class FlvGui:
    def __init__(self, root: tk.Tk, initial_url: str = "") -> None:
        self.root = root
        self.root.title("FLV 多线程接收器（Powered by23届玄学狗狗）")
        self.root.geometry("1180x820")
        self.root.minsize(980, 700)
        self.states: list[WorkerState] = []
        self.workers: list[FlvWorker] = []
        self.stop_event = threading.Event()
        self.log_queue: "queue.Queue[tuple[int, str]]" = queue.Queue()
        self.last_stats: Dict[int, tuple[int, float]] = {}
        self.start_time = 0.0
        self.last_elapsed = 0.0
        self.running = False
        self.initial_url = initial_url
        self.build()
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)
        self.root.after(500, self.refresh)

    def build(self) -> None:
        style = ttk.Style()
        try:
            style.theme_use("vista")
        except tk.TclError:
            pass

        main = ttk.Frame(self.root, padding=8)
        main.pack(fill="both", expand=True)

        settings = ttk.LabelFrame(main, text="任务设置", padding=8)
        settings.pack(fill="x")

        url_row = ttk.Frame(settings)
        url_row.pack(fill="x", pady=(0, 6))
        ttk.Label(url_row, text="FLV URL").pack(side="left")
        self.url_var = tk.StringVar(value=self.initial_url)
        ttk.Entry(url_row, textvariable=self.url_var).pack(side="left", fill="x", expand=True, padx=6)

        params = ttk.Frame(settings)
        params.pack(fill="x", pady=(0, 6))

        ttk.Label(params, text="线程数").pack(side="left")
        self.threads_var = tk.IntVar(value=2)
        ttk.Spinbox(params, from_=1, to=32, width=5, textvariable=self.threads_var).pack(
            side="left", padx=(4, 12)
        )

        ttk.Label(params, text="时长(s,0=不限)").pack(side="left")
        self.duration_var = tk.DoubleVar(value=60.0)
        ttk.Spinbox(params, from_=0, to=86400, increment=10, width=8, textvariable=self.duration_var).pack(
            side="left", padx=(4, 12)
        )

        ttk.Label(params, text="错开(s)").pack(side="left")
        self.stagger_var = tk.DoubleVar(value=1.0)
        ttk.Spinbox(params, from_=0, to=60, increment=0.5, width=6, textvariable=self.stagger_var).pack(
            side="left", padx=(4, 12)
        )

        ttk.Label(params, text="超时(s)").pack(side="left")
        self.timeout_var = tk.DoubleVar(value=8.0)
        ttk.Spinbox(params, from_=1, to=120, increment=1, width=5, textvariable=self.timeout_var).pack(
            side="left", padx=(4, 12)
        )

        ttk.Label(params, text="重连次数").pack(side="left")
        self.reconnect_var = tk.IntVar(value=5)
        ttk.Spinbox(params, from_=0, to=999, width=5, textvariable=self.reconnect_var).pack(
            side="left", padx=(4, 12)
        )

        self.save_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(params, text="保存 FLV", variable=self.save_var).pack(side="left", padx=(0, 6))
        self.output_var = tk.StringVar(value="")
        ttk.Entry(params, width=24, textvariable=self.output_var).pack(side="left")
        ttk.Button(params, text="浏览", command=self.browse_output).pack(side="left", padx=4)

        extra = ttk.Frame(settings)
        extra.pack(fill="x", pady=(0, 6))
        self.insecure_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(extra, text="忽略 TLS 证书", variable=self.insecure_var).pack(side="left", padx=(0, 12))
        ttk.Label(extra, text="支持 http(s)://host/live/xxx.flv，Cookie/Referer 写在下方请求头").pack(side="left")

        headers_row = ttk.Frame(settings)
        headers_row.pack(fill="x", pady=(0, 6))
        ttk.Label(headers_row, text="请求头\n每行 Name: Value").pack(side="left", anchor="n")
        self.headers_text = tk.Text(headers_row, height=4, width=100)
        self.headers_text.pack(side="left", fill="x", expand=True, padx=6)
        self.headers_text.insert("1.0", "")

        buttons = ttk.Frame(settings)
        buttons.pack(fill="x")
        self.start_btn = ttk.Button(buttons, text="开始接收", command=self.start)
        self.start_btn.pack(side="left")
        self.stop_btn = ttk.Button(buttons, text="停止", command=self.stop, state="disabled")
        self.stop_btn.pack(side="left", padx=6)
        ttk.Button(buttons, text="清空日志", command=self.clear_log).pack(side="left")
        self.status_var = tk.StringVar(value="就绪")
        ttk.Label(buttons, textvariable=self.status_var).pack(side="right")

        stats_frame = ttk.LabelFrame(main, text="接收线程", padding=6)
        stats_frame.pack(fill="both", expand=True, pady=(8, 0))
        columns = (
            "thread",
            "status",
            "speed",
            "total",
            "video",
            "audio",
            "tags",
            "reconnects",
            "errors",
            "timestamp",
            "resolution",
        )
        self.tree = ttk.Treeview(stats_frame, columns=columns, show="headings", height=9)
        headings = {
            "thread": "线程",
            "status": "状态",
            "speed": "速度 Mbps",
            "total": "总量 MB",
            "video": "视频标签",
            "audio": "音频标签",
            "tags": "总标签",
            "reconnects": "重连",
            "errors": "错误",
            "timestamp": "时间戳",
            "resolution": "分辨率/编码",
        }
        widths = {
            "thread": 60,
            "status": 90,
            "speed": 100,
            "total": 100,
            "video": 80,
            "audio": 80,
            "tags": 80,
            "reconnects": 60,
            "errors": 60,
            "timestamp": 90,
            "resolution": 200,
        }
        for column in columns:
            self.tree.heading(column, text=headings[column])
            self.tree.column(column, width=widths[column], anchor="center")
        tree_scroll = ttk.Scrollbar(stats_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=tree_scroll.set)
        self.tree.pack(side="left", fill="both", expand=True)
        tree_scroll.pack(side="right", fill="y")

        overall = ttk.Frame(main)
        overall.pack(fill="x", pady=(8, 0))
        self.total_speed_var = tk.StringVar(value="0.000 Mbps")
        self.total_bytes_var = tk.StringVar(value="0.00 MB")
        self.elapsed_var = tk.StringVar(value="0 s")
        ttk.Label(overall, text="总速度:").pack(side="left")
        ttk.Label(overall, textvariable=self.total_speed_var, width=16).pack(side="left", padx=(4, 18))
        ttk.Label(overall, text="总流量:").pack(side="left")
        ttk.Label(overall, textvariable=self.total_bytes_var, width=14).pack(side="left", padx=(4, 18))
        ttk.Label(overall, text="运行时间:").pack(side="left")
        ttk.Label(overall, textvariable=self.elapsed_var, width=12).pack(side="left", padx=(4, 18))

        log_frame = ttk.LabelFrame(main, text="日志", padding=6)
        log_frame.pack(fill="both", expand=True, pady=(8, 0))
        self.log_text = tk.Text(log_frame, height=7, state="disabled")
        log_scroll = ttk.Scrollbar(log_frame, orient="vertical", command=self.log_text.yview)
        self.log_text.configure(yscrollcommand=log_scroll.set)
        self.log_text.pack(side="left", fill="both", expand=True)
        log_scroll.pack(side="right", fill="y")

    def browse_output(self) -> None:
        path = filedialog.askdirectory()
        if path:
            self.output_var.set(path)

    def start(self) -> None:
        if self.running:
            return
        url = self.url_var.get().strip()
        if not url:
            messagebox.showerror("错误", "请填写 FLV URL")
            return
        try:
            headers = parse_headers(self.headers_text.get("1.0", "end"))
        except ValueError as exc:
            messagebox.showerror("请求头错误", str(exc))
            return
        try:
            threads = max(1, min(32, int(self.threads_var.get())))
            duration = max(0.0, float(self.duration_var.get()))
            stagger = max(0.0, float(self.stagger_var.get()))
            timeout = max(1.0, float(self.timeout_var.get()))
            max_reconnects = max(0, int(self.reconnect_var.get()))
        except Exception as exc:
            messagebox.showerror("参数错误", str(exc))
            return
        save = bool(self.save_var.get())
        output_dir = self.output_var.get().strip()
        if save:
            if not output_dir:
                output_dir = os.path.join(os.getcwd(), "captures_flv")
                self.output_var.set(output_dir)
            try:
                os.makedirs(output_dir, exist_ok=True)
            except Exception as exc:
                messagebox.showerror("输出目录错误", str(exc))
                return

        self.tree.delete(*self.tree.get_children())
        self.states = []
        self.workers = []
        self.last_stats = {}
        self.stop_event = threading.Event()
        self.start_time = time.monotonic()
        self.last_elapsed = 0.0
        self.running = True
        self.start_btn.configure(state="disabled")
        self.stop_btn.configure(state="normal")
        self.status_var.set("运行中")
        self.total_speed_var.set("0.000 Mbps")
        self.total_bytes_var.set("0.00 MB")
        self.elapsed_var.set("0 s")

        for index in range(threads):
            state = WorkerState(index=index + 1)
            config: Dict[str, object] = {
                "url": url,
                "headers": headers,
                "cookie": None,
                "user_agent": None,
                "insecure": bool(self.insecure_var.get()),
                "timeout": timeout,
                "retries": 2,
                "duration": duration,
                "max_reconnects": max_reconnects,
                "save": save,
                "output_dir": output_dir,
                "start_delay": index * stagger,
            }
            worker = FlvWorker(index + 1, config, state, self.stop_event, self.log_queue)
            self.states.append(state)
            self.workers.append(worker)
            self.tree.insert(
                "",
                "end",
                iid=f"t{index + 1}",
                values=(f"T{index + 1}", "等待", "0.000", "0.00", 0, 0, 0, 0, 0, "-", "-"),
            )
            worker.start()

    def stop(self) -> None:
        if not self.running:
            return
        self.stop_event.set()
        self.stop_btn.configure(state="disabled")
        self.status_var.set("正在停止...")

    def refresh(self) -> None:
        now = time.monotonic()
        total_bytes = 0
        total_speed = 0.0
        all_terminal = True
        any_error = False
        any_running = False
        for state in self.states:
            snapshot = state.snapshot()
            index = int(snapshot["index"])
            status = str(snapshot["status"])
            payload = int(snapshot["payload_bytes"])
            previous = self.last_stats.get(index)
            if previous is None:
                speed = 0.0
            else:
                elapsed = max(0.2, now - previous[1])
                speed = (payload - previous[0]) * 8 / elapsed / 1_000_000 if status == "Running" else 0.0
            self.last_stats[index] = (payload, now)
            width = snapshot["width"]
            height = snapshot["height"]
            resolution = "-" if not width or not height else f"{width}x{height}"
            codec = snapshot["video_codec"]
            codec_name = VIDEO_CODECS.get(codec, str(codec)) if codec is not None else "-"
            resolution = f"{resolution}/{codec_name}"
            values = (
                f"T{index}",
                status,
                f"{speed:.3f}",
                f"{payload / 1_000_000:.2f}",
                snapshot["video_tags"],
                snapshot["audio_tags"],
                snapshot["tags"],
                snapshot["reconnects"],
                snapshot["errors"],
                f"{int(snapshot['timestamp_ms']) / 1000:.1f}s",
                resolution,
            )
            if self.tree.exists(f"t{index}"):
                self.tree.item(f"t{index}", values=values)
            total_bytes += payload
            total_speed += speed
            if status not in ("Finished", "Stopped", "Error"):
                all_terminal = False
            if status == "Error":
                any_error = True
            if status in ("Connecting", "Running"):
                any_running = True
        if self.running:
            self.last_elapsed = now - self.start_time
        if self.running and self.states and all_terminal:
            self.running = False
            self.start_btn.configure(state="normal")
            self.stop_btn.configure(state="disabled")
            self.status_var.set("部分线程出错" if any_error else "已完成")
        elif self.running and self.stop_event.is_set() and not any_running:
            self.running = False
            self.start_btn.configure(state="normal")
            self.stop_btn.configure(state="disabled")
            self.status_var.set("已停止")
        self.total_speed_var.set(f"{total_speed:.3f} Mbps")
        self.total_bytes_var.set(f"{total_bytes / 1_000_000:.2f} MB")
        self.elapsed_var.set(f"{self.last_elapsed:.0f} s")
        self.drain_logs()
        self.root.after(500, self.refresh)

    def drain_logs(self) -> None:
        for _ in range(200):
            try:
                index, message = self.log_queue.get_nowait()
            except queue.Empty:
                break
            self.append_log(index, message)

    def append_log(self, index: int, message: str) -> None:
        self.log_text.configure(state="normal")
        self.log_text.insert(
            "end",
            f"[{time.strftime('%H:%M:%S')}] T{index} {message}\n",
        )
        self.log_text.see("end")
        self.log_text.configure(state="disabled")

    def clear_log(self) -> None:
        self.log_text.configure(state="normal")
        self.log_text.delete("1.0", "end")
        self.log_text.configure(state="disabled")

    def on_close(self) -> None:
        self.stop_event.set()
        self.root.destroy()


def main() -> int:
    initial_url = sys.argv[1] if len(sys.argv) > 1 else ""
    root = tk.Tk()
    FlvGui(root, initial_url)
    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
