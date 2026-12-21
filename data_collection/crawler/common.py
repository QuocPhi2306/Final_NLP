"""Tiện ích dùng chung cho các crawler: HTTP có retry, nghỉ ngẫu nhiên, ghi JSONL, checkpoint."""
from __future__ import annotations

import json
import logging
import os
import random
import time
from pathlib import Path
from typing import Any, Iterable

import requests
import yaml

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/130.0 Safari/537.36"
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    datefmt="%H:%M:%S",
)


def load_config(path: str | Path = "config.yaml") -> dict:
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


class BlockedError(RuntimeError):
    """Server trả captcha / chặn bot."""


class Http:
    def __init__(self, cfg: dict, extra_headers: dict | None = None, name: str = "http"):
        self.log = logging.getLogger(name)
        self.delay = cfg.get("request_delay_sec", [1.0, 2.0])
        self.retries = cfg.get("max_retries", 4)
        self.timeout = cfg.get("timeout_sec", 20)
        self.s = requests.Session()
        self.s.headers.update({
            "User-Agent": USER_AGENT,
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "vi-VN,vi;q=0.9,en;q=0.8",
        })
        if extra_headers:
            self.s.headers.update(extra_headers)
        self.n_requests = 0

    def sleep(self):
        time.sleep(random.uniform(*self.delay))

    def get_json(self, url: str, params: dict | None = None, check_blocked=None) -> Any:
        last_err = None
        for attempt in range(1, self.retries + 1):
            self.sleep()
            try:
                r = self.s.get(url, params=params, timeout=self.timeout)
                self.n_requests += 1
                if r.status_code == 429 or r.status_code >= 500:
                    raise requests.HTTPError(f"HTTP {r.status_code}")
                if r.status_code == 404:
                    return None
                r.raise_for_status()
                if check_blocked and check_blocked(r):
                    raise BlockedError(f"Bị chặn/captcha tại {r.url[:120]}")
                return r.json()
            except BlockedError:
                raise
            except (requests.RequestException, ValueError) as e:
                last_err = e
                wait = min(60, 2 ** attempt + random.random() * 2)
                self.log.warning("Lỗi %s (lần %d/%d) – chờ %.1fs", e, attempt, self.retries, wait)
                time.sleep(wait)
        self.log.error("Bỏ qua %s sau %d lần thử: %s", url, self.retries, last_err)
        return None


class JsonlWriter:
    """Ghi nối (append) từng dòng JSON, bỏ qua bản ghi trùng id -> chạy lại không bị nhân đôi."""

    def __init__(self, path: str | Path, id_key: str = "review_id"):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.id_key = id_key
        self.seen: set[str] = set()
        if self.path.exists():
            with open(self.path, encoding="utf-8") as f:
                for line in f:
                    try:
                        self.seen.add(str(json.loads(line)[id_key]))
                    except Exception:
                        pass
        self.f = open(self.path, "a", encoding="utf-8")

    def write_many(self, rows: Iterable[dict]) -> int:
        n = 0
        for r in rows:
            k = str(r[self.id_key])
            if k in self.seen:
                continue
            self.seen.add(k)
            self.f.write(json.dumps(r, ensure_ascii=False) + "\n")
            n += 1
        self.f.flush()
        return n

    def __len__(self):
        return len(self.seen)

    def close(self):
        self.f.close()


class Checkpoint:
    """Lưu danh sách sản phẩm đã crawl xong để có thể dừng/chạy tiếp."""

    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.done: set[str] = set()
        if self.path.exists():
            self.done = set(self.path.read_text(encoding="utf-8").split())

    def __contains__(self, key) -> bool:
        return str(key) in self.done

    def add(self, key):
        self.done.add(str(key))
        with open(self.path, "a", encoding="utf-8") as f:
            f.write(f"{key}\n")


def env_or(name: str, default: str = "") -> str:
    return os.environ.get(name, default).strip()
