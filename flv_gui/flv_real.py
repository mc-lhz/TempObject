#!/usr/bin/env python3
from __future__ import annotations

import argparse
import os
import struct
import sys
import threading
import time
from dataclasses import dataclass, field
from typing import Callable, Dict, Iterator, Optional

import requests
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

VIDEO_CODECS = {
    2: "H.263",
    3: "ScreenVideo",
    4: "VP6",
    5: "VP6A",
    6: "ScreenVideo2",
    7: "H.264",
    12: "H.265",
    13: "AV1",
}

AUDIO_CODECS = {
    0: "PCM",
    1: "ADPCM",
    2: "MP3",
    3: "PCM-LE",
    4: "Nellymoser16",
    5: "Nellymoser8",
    6: "Nellymoser",
    7: "G711A",
    8: "G711U",
    9: "Reserved",
    10: "AAC",
    11: "Speex",
    14: "MP3-8k",
}


class FlvError(Exception):
    pass


class FlvEOF(FlvError):
    pass


@dataclass
class TrafficStats:
    payload_bytes: int = 0
    tags: int = 0
    audio_tags: int = 0
    video_tags: int = 0
    script_tags: int = 0
    errors: int = 0
    reconnects: int = 0
    timestamp_ms: int = 0
    width: Optional[int] = None
    height: Optional[int] = None
    frame_rate: Optional[float] = None
    video_codec: Optional[int] = None
    audio_codec: Optional[int] = None
    metadata: Dict[str, object] = field(default_factory=dict)


@dataclass
class FlvTag:
    kind: int
    timestamp: int
    data: bytes
    raw: bytes

    @property
    def name(self) -> str:
        return {8: "audio", 9: "video", 18: "script"}.get(self.kind, f"type{self.kind}")


def read_exact(stream: object, size: int) -> bytes:
    chunks: list[bytes] = []
    remaining = size
    while remaining > 0:
        chunk = stream.read(remaining)
        if not chunk:
            raise FlvEOF("connection closed")
        if isinstance(chunk, memoryview):
            chunk = chunk.tobytes()
        chunks.append(chunk)
        remaining -= len(chunk)
    return b"".join(chunks)


def _amf_utf8(data: bytes, pos: int, size: int) -> tuple[str, int]:
    if pos + size > len(data):
        raise FlvError("truncated amf0 string")
    return data[pos : pos + size].decode("utf-8", "replace"), pos + size


def _amf_value(data: bytes, pos: int) -> tuple[object, int]:
    if pos >= len(data):
        raise FlvError("truncated amf0")
    marker = data[pos]
    pos += 1
    if marker == 0x00:
        if pos + 8 > len(data):
            raise FlvError("truncated amf0 number")
        return struct.unpack(">d", data[pos : pos + 8])[0], pos + 8
    if marker == 0x01:
        return bool(data[pos]), pos + 1
    if marker == 0x02:
        if pos + 2 > len(data):
            raise FlvError("truncated amf0 string")
        size = int.from_bytes(data[pos : pos + 2], "big")
        return _amf_utf8(data, pos + 2, size)
    if marker == 0x03:
        obj: Dict[str, object] = {}
        while True:
            if pos + 2 > len(data):
                raise FlvError("truncated amf0 object")
            size = int.from_bytes(data[pos : pos + 2], "big")
            pos += 2
            if size == 0:
                if pos < len(data) and data[pos] == 0x09:
                    pos += 1
                break
            key, pos = _amf_utf8(data, pos, size)
            value, pos = _amf_value(data, pos)
            obj[key] = value
        return obj, pos
    if marker in (0x05, 0x06):
        return None, pos
    if marker == 0x07:
        return None, pos + 2
    if marker == 0x08:
        if pos + 4 > len(data):
            raise FlvError("truncated amf0 ecma array")
        count = int.from_bytes(data[pos : pos + 4], "big")
        pos += 4
        obj = {}
        for _ in range(count):
            if pos + 2 > len(data):
                raise FlvError("truncated amf0 ecma array")
            size = int.from_bytes(data[pos : pos + 2], "big")
            pos += 2
            if size == 0:
                break
            key, pos = _amf_utf8(data, pos, size)
            value, pos = _amf_value(data, pos)
            obj[key] = value
        return obj, pos
    if marker == 0x0A:
        if pos + 4 > len(data):
            raise FlvError("truncated amf0 strict array")
        count = int.from_bytes(data[pos : pos + 4], "big")
        pos += 4
        items = []
        for _ in range(count):
            value, pos = _amf_value(data, pos)
            items.append(value)
        return items, pos
    if marker == 0x0B:
        return None, pos + 10
    if marker == 0x0C:
        if pos + 4 > len(data):
            raise FlvError("truncated amf0 long string")
        size = int.from_bytes(data[pos : pos + 4], "big")
        return _amf_utf8(data, pos + 4, size)
    raise FlvError(f"unsupported amf0 marker 0x{marker:02x}")


def parse_metadata(data: bytes) -> Optional[Dict[str, object]]:
    try:
        name, pos = _amf_value(data, 0)
        if name != "onMetaData":
            return None
        value, _ = _amf_value(data, pos)
        if isinstance(value, dict):
            return value
    except Exception:
        return None
    return None


class Fetcher:
    def __init__(
        self,
        headers: Optional[Dict[str, str]] = None,
        cookie: Optional[str] = None,
        user_agent: Optional[str] = None,
        insecure: bool = False,
        timeout: float = 8.0,
        retries: int = 3,
    ) -> None:
        self.headers = {
            "User-Agent": user_agent
            or "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/124.0 Safari/537.36",
            "Accept": "*/*",
            "Accept-Encoding": "identity",
            "Connection": "keep-alive",
        }
        if headers:
            self.headers.update(headers)
        if cookie:
            self.headers["Cookie"] = cookie
        self.insecure = insecure
        self.timeout = timeout
        self.retries = max(1, retries)
        self.session = requests.Session()
        self.session.headers.update(self.headers)

    def open(self, url: str) -> requests.Response:
        last: Optional[Exception] = None
        for attempt in range(self.retries):
            try:
                response = self.session.get(
                    url,
                    stream=True,
                    timeout=(self.timeout, self.timeout),
                    verify=not self.insecure,
                    allow_redirects=True,
                )
                if response.status_code >= 400:
                    response.close()
                    raise FlvError(f"HTTP {response.status_code} {response.reason}")
                response.raw.decode_content = False
                return response
            except Exception as exc:
                last = exc
                if attempt + 1 < self.retries:
                    time.sleep(min(5.0, 0.5 + attempt))
        raise FlvError(f"connect failed: {last}")

    def close(self) -> None:
        try:
            self.session.close()
        except Exception:
            pass


class FlvReceiver:
    def __init__(self, url: str, fetcher: Fetcher, stats: TrafficStats) -> None:
        self.url = url
        self.fetcher = fetcher
        self.stats = stats
        self.response: Optional[requests.Response] = None
        self.raw: Optional[object] = None
        self.header = b""
        self.prefix = b""

    def open(self) -> bytes:
        self.close()
        self.response = self.fetcher.open(self.url)
        self.raw = self.response.raw
        header = read_exact(self.raw, 9)
        if header[:3] != b"FLV":
            raise FlvError(f"not an FLV stream: {header[:3]!r}")
        data_offset = int.from_bytes(header[5:9], "big")
        if data_offset < 9:
            raise FlvError(f"invalid FLV data offset {data_offset}")
        extra = read_exact(self.raw, data_offset - 9) if data_offset > 9 else b""
        previous = read_exact(self.raw, 4)
        self.header = header
        self.prefix = header + extra + previous
        return header

    def tags(self) -> Iterator[FlvTag]:
        if self.raw is None:
            raise FlvError("receiver is not connected")
        while True:
            head = read_exact(self.raw, 11)
            kind = head[0]
            size = int.from_bytes(head[1:4], "big")
            timestamp = int.from_bytes(head[4:7], "big") | (head[7] << 24)
            data = read_exact(self.raw, size)
            previous = read_exact(self.raw, 4)
            raw = head + data + previous
            self.stats.payload_bytes += len(raw)
            self.stats.tags += 1
            if kind == 8:
                self.stats.audio_tags += 1
                if self.stats.audio_codec is None and data:
                    self.stats.audio_codec = data[0] >> 4
            elif kind == 9:
                self.stats.video_tags += 1
                if self.stats.video_codec is None and data and not (data[0] & 0x80):
                    self.stats.video_codec = data[0] & 0x0F
            elif kind == 18:
                self.stats.script_tags += 1
                if len(self.stats.metadata) < 2:
                    metadata = parse_metadata(data)
                    if metadata:
                        self.apply_metadata(metadata)
            self.stats.timestamp_ms = timestamp
            yield FlvTag(kind, timestamp, data, raw)

    def apply_metadata(self, metadata: Dict[str, object]) -> None:
        self.stats.metadata.update(metadata)
        width = metadata.get("width")
        height = metadata.get("height")
        frame_rate = metadata.get("framerate")
        video_codec = metadata.get("videocodecid")
        audio_codec = metadata.get("audiocodecid")
        if isinstance(width, (int, float)) and width > 0:
            self.stats.width = int(width)
        if isinstance(height, (int, float)) and height > 0:
            self.stats.height = int(height)
        if isinstance(frame_rate, (int, float)) and frame_rate > 0:
            self.stats.frame_rate = float(frame_rate)
        if isinstance(video_codec, (int, float)):
            self.stats.video_codec = int(video_codec)
        if isinstance(audio_codec, (int, float)):
            self.stats.audio_codec = int(audio_codec)

    def close(self) -> None:
        if self.response is not None:
            try:
                self.response.close()
            except Exception:
                pass
        self.response = None
        self.raw = None


class Output:
    def __init__(self, path: str) -> None:
        self.path = path
        self.handle = open(path, "wb")

    def write(self, data: bytes) -> None:
        self.handle.write(data)

    def close(self) -> None:
        try:
            self.handle.close()
        except Exception:
            pass


def run_stream(
    url: str,
    fetcher: Fetcher,
    stats: TrafficStats,
    stop_event: Optional[threading.Event] = None,
    duration: float = 0.0,
    max_reconnects: Optional[int] = None,
    on_connect: Optional[Callable[[FlvReceiver], None]] = None,
    on_tag: Optional[Callable[[FlvTag], None]] = None,
    on_reconnect: Optional[Callable[[Exception, int], None]] = None,
) -> str:
    receiver = FlvReceiver(url, fetcher, stats)
    started = time.monotonic()
    reconnects = 0
    while True:
        if stop_event is not None and stop_event.is_set():
            return "stopped"
        if duration and time.monotonic() - started >= duration:
            return "finished"
        try:
            receiver.open()
            if on_connect is not None:
                on_connect(receiver)
            for tag in receiver.tags():
                if stop_event is not None and stop_event.is_set():
                    return "stopped"
                if duration and time.monotonic() - started >= duration:
                    return "finished"
                if on_tag is not None:
                    on_tag(tag)
        except FlvEOF:
            return "finished"
        except Exception as exc:
            stats.errors += 1
            if stop_event is not None and stop_event.is_set():
                return "stopped"
            if duration and time.monotonic() - started >= duration:
                return "finished"
            if max_reconnects is not None and reconnects >= max_reconnects:
                raise
            reconnects += 1
            stats.reconnects = reconnects
            if on_reconnect is not None:
                on_reconnect(exc, reconnects)
            delay = min(5.0, 1.0 + reconnects)
            if stop_event is not None:
                if stop_event.wait(delay):
                    return "stopped"
            else:
                time.sleep(delay)
        finally:
            receiver.close()


def format_codec(stats: TrafficStats) -> str:
    video = VIDEO_CODECS.get(stats.video_codec, str(stats.video_codec)) if stats.video_codec is not None else "-"
    audio = AUDIO_CODECS.get(stats.audio_codec, str(stats.audio_codec)) if stats.audio_codec is not None else "-"
    return f"{video}/{audio}"


def probe(args: argparse.Namespace) -> int:
    stats = TrafficStats()
    fetcher = Fetcher(
        headers=parse_headers(args.header),
        cookie=args.cookie,
        user_agent=args.user_agent,
        insecure=args.insecure,
        timeout=args.timeout,
        retries=args.retries,
    )
    state: Dict[str, object] = {}

    def on_connect(receiver: FlvReceiver) -> None:
        state["header"] = receiver.header
        print(f"FLV version={receiver.header[3]} flags=0x{receiver.header[4]:02x} offset={int.from_bytes(receiver.header[5:9], 'big')}")

    def on_tag(tag: FlvTag) -> None:
        if tag.kind == 9 and "video" not in state and tag.data:
            state["video"] = tag.data[0] & 0x0F
            print(f"first video ts={tag.timestamp} codec={VIDEO_CODECS.get(state['video'], state['video'])}")
        elif tag.kind == 8 and "audio" not in state and tag.data:
            codec = tag.data[0] >> 4
            state["audio"] = codec
            print(f"first audio ts={tag.timestamp} codec={AUDIO_CODECS.get(codec, codec)}")

    try:
        result = run_stream(
            args.url,
            fetcher,
            stats,
            duration=args.duration,
            max_reconnects=0,
            on_connect=on_connect,
            on_tag=on_tag,
        )
    except KeyboardInterrupt:
        result = "stopped"
    except Exception as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    finally:
        fetcher.close()
    if stats.metadata:
        keys = ("width", "height", "framerate", "videocodecid", "audiocodecid", "encoder")
        summary = {key: stats.metadata[key] for key in keys if key in stats.metadata}
        if summary:
            print(f"metadata: {summary}")
    print(
        f"{result} bytes={stats.payload_bytes} tags={stats.tags} "
        f"video={stats.video_tags} audio={stats.audio_tags} script={stats.script_tags} "
        f"ts={stats.timestamp_ms / 1000:.2f}s errors={stats.errors} reconnects={stats.reconnects}"
    )
    print(f"codec: {format_codec(stats)}")
    return 0


def client(args: argparse.Namespace) -> int:
    stats = TrafficStats()
    fetcher = Fetcher(
        headers=parse_headers(args.header),
        cookie=args.cookie,
        user_agent=args.user_agent,
        insecure=args.insecure,
        timeout=args.timeout,
        retries=args.retries,
    )
    output: Optional[Output] = None
    wrote_prefix = False
    if args.output:
        directory = os.path.abspath(args.output)
        os.makedirs(directory, exist_ok=True)
        name = args.name or time.strftime("flv_%Y%m%d_%H%M%S.flv")
        if not name.lower().endswith(".flv"):
            name += ".flv"
        output = Output(os.path.join(directory, name))
        print(f"saving: {output.path}")

    def on_connect(receiver: FlvReceiver) -> None:
        nonlocal wrote_prefix
        print(f"connected: FLV v{receiver.header[3]} flags=0x{receiver.header[4]:02x}")
        if output is not None and not wrote_prefix:
            output.write(receiver.prefix)
            wrote_prefix = True

    def on_tag(tag: FlvTag) -> None:
        if output is not None:
            output.write(tag.raw)

    def on_reconnect(exc: Exception, count: int) -> None:
        print(f"reconnect #{count}: {exc}", file=sys.stderr)

    stop_event = threading.Event()
    last_report = time.monotonic()
    started = time.monotonic()
    last_bytes = 0

    def on_tag_report(tag: FlvTag) -> None:
        nonlocal last_report, last_bytes
        on_tag(tag)
        now = time.monotonic()
        if now - last_report >= 1.0:
            elapsed = now - last_report
            speed = (stats.payload_bytes - last_bytes) * 8 / elapsed / 1_000_000
            print(
                f"\r{stats.timestamp_ms / 1000:8.2f}s {speed:6.3f} Mbps "
                f"{stats.payload_bytes / 1_000_000:8.2f} MB "
                f"v={stats.video_tags} a={stats.audio_tags} err={stats.errors}",
                end="",
                flush=True,
            )
            last_report = now
            last_bytes = stats.payload_bytes

    try:
        result = run_stream(
            args.url,
            fetcher,
            stats,
            stop_event=stop_event,
            duration=args.duration,
            max_reconnects=args.reconnect,
            on_connect=on_connect,
            on_tag=on_tag_report,
            on_reconnect=on_reconnect,
        )
    except KeyboardInterrupt:
        stop_event.set()
        result = "stopped"
    except Exception as exc:
        print(f"\nerror: {exc}", file=sys.stderr)
        result = "error"
    finally:
        if output is not None:
            output.close()
        fetcher.close()
    elapsed = max(0.001, time.monotonic() - started)
    print()
    print(
        f"{result} {elapsed:.1f}s bytes={stats.payload_bytes} tags={stats.tags} "
        f"video={stats.video_tags} audio={stats.audio_tags} "
        f"avg={stats.payload_bytes * 8 / elapsed / 1_000_000:.3f} Mbps"
    )
    return 0 if result != "error" else 1


def parse_headers(items: Optional[list[str]]) -> Dict[str, str]:
    headers: Dict[str, str] = {}
    for item in items or []:
        if ":" not in item:
            raise ValueError(f"invalid header: {item}")
        name, value = item.split(":", 1)
        headers[name.strip()] = value.strip()
    return headers


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="HTTP-FLV live stream client")
    sub = parser.add_subparsers(dest="command", required=True)

    for name in ("probe", "client"):
        item = sub.add_parser(name)
        item.add_argument("url")
        item.add_argument("--duration", type=float, default=5.0 if name == "probe" else 0.0)
        item.add_argument("--timeout", type=float, default=8.0)
        item.add_argument("--retries", type=int, default=3)
        item.add_argument("--header", action="append", default=[])
        item.add_argument("--cookie", default=None)
        item.add_argument("--user-agent", default=None)
        item.add_argument("--insecure", action="store_true")
        if name == "client":
            item.add_argument("--output", default=None)
            item.add_argument("--name", default=None)
            item.add_argument("--reconnect", type=int, default=-1)
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    if args.command == "probe":
        return probe(args)
    if args.command == "client":
        return client(args)
    parser.print_help()
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
