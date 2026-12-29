"""Local library, import decisions, and a persistent single-worker render queue."""

from contextlib import contextmanager
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import shutil
import sqlite3
from threading import Event, Thread

from . import extract, material, mix, tts


class Conflict(ValueError):
    pass


class Missing(LookupError):
    pass


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def encode(data):
    return json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(",", ":"))


def number(n, low, high, label):
    if type(n) is not int or not low <= n <= high:
        raise ValueError(f"{label}应为 {low} 到 {high} 的整数。")
    return n


def routing(lines, voices, previous=None):
    result = {}
    speakers = list(dict.fromkeys(i["speaker"] for i in lines))
    existing = previous or {}
    for n, name in enumerate(speakers):
        old = existing.get(name, {})
        voice = next((v for v in voices if v["id"] == old.get("voice")), None)
        if not voice and voices:
            voice = voices[n % len(voices)]
        result[name] = {
            "voice": voice["id"] if voice else "",
            "name": voice["name"] if voice else "未安装",
            "lang": voice["lang"] if voice else "",
            "wpm": old.get("wpm", 140 if name == "Narrator" else 150),
        }
    return result


def check_routes(lines, cfg, voices):
    if not isinstance(cfg, dict) or set(cfg) != {i["speaker"] for i in lines}:
        raise ValueError("请给每位角色配置声线。")
    available = {v["id"] for v in voices} or {""}
    for item in cfg.values():
        if (
            not isinstance(item, dict)
            or not isinstance(item.get("voice"), str)
            or item["voice"] not in available
        ):
            raise ValueError("声线不可用，请重新选取。")
        number(item.get("wpm"), 100, 210, "语速")
    return routing(lines, voices, cfg)


def current(db, key):
    if not isinstance(key, str):
        raise ValueError("课时编号无效。")
    found = db.execute("SELECT data FROM library WHERE id=?", (key,)).fetchone()
    if not found:
        raise Missing("课时不存在。")
    return json.loads(found[0])


def check_rev(lesson, item):
    if type(item.get("rev")) is not int or lesson["rev"] != item["rev"]:
        raise Conflict("文稿已更新，请刷新后再试。")


def all_items(db):
    return [json.loads(r[0]) for r in db.execute("SELECT data FROM library ORDER BY rowid")]


def job_id(key):
    if isinstance(key, str) and re.fullmatch("[1-9][0-9]{0,11}", key):
        return int(key)
    return number(key, 1, 10**12, "任务编号")


def public_job(row):
    return {k: row[k] for k in row.keys() if k != "snapshot"}


def public_lesson(lesson):
    return {k: v for k, v in lesson.items() if k != "initial"}


class Store:
    def __init__(self, directory, empty=False, *, background=True):
        self.folder = Path(directory).resolve()
        self.folder.mkdir(parents=True, exist_ok=True)
        self.path = self.folder / "listening.sqlite3"
        self.media = self.folder / "renders"
        self.media.mkdir(exist_ok=True)
        self.audio = tts.discover()
        self.voices = self.audio["voices"]
        self.signal = Event()
        self.stopping = Event()
        # A separate SQLite lease prevents two processes recovering one queue.
        self.lease = sqlite3.connect(
            self.folder / "worker.sqlite3", timeout=0.2, check_same_thread=False
        )
        try:
            self.lease.execute("BEGIN EXCLUSIVE")
        except sqlite3.OperationalError:
            self.lease.close()
            raise OSError("此工作区已在运行，请改用其他 --data 目录。") from None
        try:
            with self.connect(True) as db:
                db.execute(
                    "CREATE TABLE IF NOT EXISTS library(id TEXT PRIMARY KEY,data TEXT NOT NULL)"
                )
                db.execute(
                    "CREATE TABLE IF NOT EXISTS batches(id INTEGER PRIMARY KEY,data TEXT NOT NULL)"
                )
                db.execute("""CREATE TABLE IF NOT EXISTS jobs(id INTEGER PRIMARY KEY AUTOINCREMENT,
                   lesson TEXT,rev INTEGER,edition TEXT,title TEXT,unit TEXT,status TEXT,
                   done INTEGER,total INTEGER,at TEXT,finished TEXT,error TEXT,duration INTEGER,snapshot TEXT)""")
                if db.execute("PRAGMA user_version").fetchone()[0] == 0:
                    if not empty:
                        for sample in extract.examples():
                            self._add(db, material.parse(sample), demo=True)
                    db.execute("PRAGMA user_version=1")
                elif self.voices:
                    # Keep older rendered snapshots intact if voices have changed between runs.
                    for item in all_items(db):
                        routes = routing(item["lines"], self.voices, item["routes"])
                        if item["routes"] != routes:
                            item.update(routes=routes, rev=item["rev"] + 1, at=now())
                            db.execute(
                                "UPDATE library SET data=? WHERE id=?", (encode(item), item["id"])
                            )
                db.execute(
                    "UPDATE jobs SET status='failed',finished=?,error='上次运行中断，请重新生成。' WHERE status IN ('working','queued','stopping')",
                    (now(),),
                )
            self.thread = None
            if background:
                self.thread = Thread(target=self._leased_worker, name="listening-render", daemon=True)
                self.thread.start()
        except BaseException:
            self.lease.close()
            raise

    def close(self):
        self.stopping.set()
        self.signal.set()
        if self.thread is None:
            self.lease.close()
        else:
            self.thread.join(2)

    def _leased_worker(self):
        try:
            self._worker()
        finally:
            self.lease.close()

    @contextmanager
    def connect(self, write=False):
        db = sqlite3.connect(self.path, timeout=12)
        db.row_factory = sqlite3.Row
        try:
            with db:
                db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
                yield db
        finally:
            db.close()

    def _add(self, db, parts, demo=False):
        existing = all_items(db)
        results = material.dedup(existing, parts)
        imported = []
        history = []
        for section in results:
            label = section.pop("label")
            section.pop("index")
            ref = None
            if label != "duplicate":
                if len(existing) + len(imported) >= 500:
                    raise ValueError("单个演示库上限 500 个片段，请另建工作区。")
                ref = f"L{len(existing) + len(imported) + 1:03d}"
                issues = list(section["issues"])
                if label == "conflict":
                    issues.append("该版本同一位置存在不同文稿，请对照原文后确认。")
                lesson = {
                    **section,
                    "issues": issues,
                    "id": ref,
                    "rev": 1,
                    "demo": demo,
                    "at": now(),
                    "routes": routing(section["lines"], self.voices),
                    "gap": 600,
                    "initial": section,
                }
                db.execute("INSERT INTO library VALUES(?,?)", (ref, encode(lesson)))
                imported.append(ref)
            history.append(dict(id=ref, unit=section["unit"], title=section["title"], label=label))
        result = dict(
            edition=parts[0]["edition"],
            at=now(),
            demo=demo,
            added=imported,
            records=history,
            duplicates=len(parts) - len(imported),
            ignored=sum(len(p["ignored"]) for p in parts),
        )
        db.execute("INSERT INTO batches(data) VALUES(?)", (encode(result),))
        return result

    def preview(self, payload):
        parts = material.parse(payload)
        with self.connect() as db:
            return dict(parts=material.dedup(all_items(db), parts))

    def ingest(self, payload):
        parts = material.parse(payload)
        with self.connect(True) as db:
            return self._add(db, parts)

    def save(self, payload):
        with self.connect(True) as db:
            item = current(db, payload.get("id"))
            check_rev(item, payload)
            if item["issues"] and payload.get("confirmed") is not True:
                raise ValueError("请核对原文后确认修复。")
            lines = extract.clean_lines(payload.get("lines"))
            routes = check_routes(lines, payload.get("routes"), self.voices)
            gap = number(payload.get("gap"), 0, 5000, "句间停顿")
            if not item["issues"] and (item["lines"], item["routes"], item["gap"]) == (
                lines,
                routes,
                gap,
            ):
                return public_lesson(item)
            updated = dict(
                item,
                lines=lines,
                routes=routes,
                gap=gap,
                kind=extract.classify(lines),
                issues=[],
                review_lines=[],
                rev=item["rev"] + 1,
                at=now(),
            )
            for other in all_items(db):
                if (
                    other["id"] != item["id"]
                    and material.identity(updated) == material.identity(other)
                    and material.transcript(updated) == material.transcript(other)
                ):
                    raise ValueError("此文稿已在 " + other["id"] + " 中存在。请直接使用原课时。")
            db.execute("UPDATE library SET data=? WHERE id=?", (encode(updated), item["id"]))
            return public_lesson(updated)

    @staticmethod
    def _jobs(db):
        return [
            public_job(row) for row in db.execute("SELECT * FROM jobs ORDER BY id DESC LIMIT 500")
        ]

    def view(self):
        with self.connect() as db:
            lessons = all_items(db)
            batches = [
                json.loads(r[0])
                for r in db.execute("SELECT data FROM batches ORDER BY id DESC LIMIT 60")
            ]
            return dict(
                lessons=[public_lesson(x) for x in lessons],
                batches=batches,
                jobs=self._jobs(db),
                audio=self.audio,
                examples=extract.examples(),
                pdf=material.has_pdf(),
            )

    def jobs(self):
        with self.connect() as db:
            return self._jobs(db)

    def render(self, payload):
        items = payload.get("items")
        if not isinstance(items, list) or not 1 <= len(items) <= 25:
            raise ValueError("每批请选择 1 到 25 课。")
        if not self.voices:
            raise ValueError(self.audio["message"] or "未找到本机英语声线。")
        ids = []
        with self.connect(True) as db:
            outstanding = db.execute(
                "SELECT count(*) FROM jobs WHERE status IN ('queued','working','stopping')"
            ).fetchone()[0]
            if outstanding + len(items) > 50:
                raise Conflict("生成任务已满，请稍候。")
            seen = set()
            for requested in items:
                if not isinstance(requested, dict):
                    raise ValueError("请选择有效课时。")
                item = current(db, requested.get("id"))
                check_rev(item, requested)
                if item["id"] in seen:
                    raise ValueError("同一批次不能重复选择课时。")
                seen.add(item["id"])
                if item["issues"] or not item["lines"]:
                    raise ValueError(item["id"] + " 需要先修复文稿。")
                extract.clean_lines(item["lines"])
                check_routes(item["lines"], item["routes"], self.voices)
                if db.execute(
                    "SELECT 1 FROM jobs WHERE lesson=? AND rev=? AND status IN ('queued','working','stopping')",
                    (item["id"], item["rev"]),
                ).fetchone():
                    raise Conflict(item["id"] + " 已在生成队列中。")
                cursor = db.execute(
                    """INSERT INTO jobs(lesson,rev,edition,title,unit,status,done,total,at,snapshot)
                   VALUES(?,?,?,?,?,'queued',0,?,?,?)""",
                    (
                        item["id"],
                        item["rev"],
                        item["edition"],
                        item["title"],
                        item["unit"],
                        len(item["lines"]),
                        now(),
                        encode(item),
                    ),
                )
                ids.append(cursor.lastrowid)
        self.signal.set()
        return dict(ids=ids)

    def cancel(self, payload):
        key = job_id(payload.get("id"))
        with self.connect(True) as db:
            row = db.execute("SELECT status FROM jobs WHERE id=?", (key,)).fetchone()
            if not row:
                raise Missing("任务不存在。")
            if row[0] not in ("queued", "working"):
                raise Conflict("该任务已结束或已在取消中。")
            if row[0] == "queued":
                db.execute("UPDATE jobs SET status='cancelled',finished=? WHERE id=?", (now(), key))
            else:
                db.execute("UPDATE jobs SET status='stopping' WHERE id=?", (key,))
        return dict(id=key)

    def _worker(self):
        while not self.stopping.is_set():
            self.signal.wait(1)
            self.signal.clear()
            while not self.stopping.is_set():
                row = self._claim_job()
                if row is None:
                    break
                for _ in self._process(row):
                    pass

    def _claim_job(self):
        with self.connect(True) as db:
            row = db.execute(
                "SELECT * FROM jobs WHERE status='queued' ORDER BY id LIMIT 1"
            ).fetchone()
            if row is not None:
                db.execute("UPDATE jobs SET status='working' WHERE id=?", (row["id"],))
            return row

    def _process(self, row):
        """Render the claimed snapshot, yielding between spoken lines."""
        key = row["id"]
        scratch = self.media / f".tmp-{key}"

        def progress(done):
            with self.connect(True) as db:
                if (
                    self.stopping.is_set()
                    or db.execute("SELECT status FROM jobs WHERE id=?", (key,)).fetchone()[0]
                    != "working"
                ):
                    raise mix.Stopped()
                db.execute("UPDATE jobs SET done=? WHERE id=?", (done, key))

        try:
            scratch.mkdir()
            result = yield from mix.render_steps(
                scratch, json.loads(row["snapshot"]), self.audio["engine"], progress
            )
            with self.connect(True) as db:
                if (
                    db.execute("SELECT status FROM jobs WHERE id=?", (key,)).fetchone()[0]
                    != "working"
                ):
                    raise mix.Stopped()
                scratch.rename(self.media / str(key))
                db.execute(
                    "UPDATE jobs SET status='ready',finished=?,duration=? WHERE id=?",
                    (now(), result["duration"], key),
                )
        except Exception as exc:
            cancelled = isinstance(exc, mix.Stopped)
            why = (
                str(exc)[:250]
                if isinstance(exc, ValueError)
                else "本机音频写入失败，请检查语音服务或磁盘空间。"
            )
            with self.connect(True) as db:
                db.execute(
                    "UPDATE jobs SET status=?,finished=?,error=? WHERE id=?",
                    (
                        "cancelled" if cancelled else "failed",
                        now(),
                        None if cancelled else why,
                        key,
                    ),
                )
        finally:
            if scratch.exists() and not scratch.is_symlink():
                shutil.rmtree(scratch, ignore_errors=True)

    def file(self, params):
        key = job_id(params.get("id"))
        filename = params.get("file", "lesson.wav")
        if not re.fullmatch(
            r"lesson\.(?:wav|zip)|manifest\.json|captions\.srt|clips/[0-9]{3}\.wav|roles/[0-9]{2}\.wav",
            filename,
        ):
            raise Missing("文件不存在。")
        with self.connect() as db:
            row = db.execute("SELECT status FROM jobs WHERE id=?", (key,)).fetchone()
            if not row or row[0] != "ready":
                raise Missing("成品尚未就绪。")
        path = self.media / str(key) / filename
        if path.resolve() != path or not path.is_file():
            raise Missing("未找到成品，请重新生成。")
        return path
