import sqlite3
import json
from contextlib import contextmanager
from datetime import datetime
from config import DB_PATH


@contextmanager
def _conn():
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    try:
        yield con
        con.commit()
    finally:
        con.close()


def init_db():
    with _conn() as con:
        con.executescript("""
            CREATE TABLE IF NOT EXISTS posts (
                id           INTEGER PRIMARY KEY AUTOINCREMENT,
                quote_text   TEXT NOT NULL,
                author       TEXT,
                caption      TEXT NOT NULL,
                hashtags     TEXT NOT NULL,
                image_path   TEXT,
                status       TEXT DEFAULT 'queued',
                style_tag    TEXT,
                posted_at    DATETIME,
                ig_media_id  TEXT,
                error_msg    TEXT,
                created_at   DATETIME DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS generation_log (
                id               INTEGER PRIMARY KEY AUTOINCREMENT,
                quotes_requested INTEGER,
                quotes_created   INTEGER,
                model_used       TEXT,
                input_tokens     INTEGER,
                output_tokens    INTEGER,
                created_at       DATETIME DEFAULT (datetime('now'))
            );
        """)


def insert_post(post: dict) -> int:
    with _conn() as con:
        cur = con.execute(
            """INSERT INTO posts (quote_text, author, caption, hashtags, style_tag)
               VALUES (:quote_text, :author, :caption, :hashtags, :style_tag)""",
            {
                "quote_text": post["quote"],
                "author": post.get("author"),
                "caption": post["caption"],
                "hashtags": json.dumps(post["hashtags"]),
                "style_tag": post.get("style_tag"),
            },
        )
        return cur.lastrowid


def update_image_path(post_id: int, image_path: str):
    with _conn() as con:
        con.execute("UPDATE posts SET image_path = ? WHERE id = ?", (image_path, post_id))


def get_next_queued() -> dict | None:
    with _conn() as con:
        row = con.execute(
            "SELECT * FROM posts WHERE status = 'queued' AND image_path IS NOT NULL ORDER BY id LIMIT 1"
        ).fetchone()
        return dict(row) if row else None


def get_next_queued_without_image() -> dict | None:
    with _conn() as con:
        row = con.execute(
            "SELECT * FROM posts WHERE status = 'queued' ORDER BY id LIMIT 1"
        ).fetchone()
        return dict(row) if row else None


def mark_posted(post_id: int, ig_media_id: str):
    with _conn() as con:
        con.execute(
            "UPDATE posts SET status = 'posted', posted_at = ?, ig_media_id = ? WHERE id = ?",
            (datetime.utcnow().isoformat(), ig_media_id, post_id),
        )


def mark_failed(post_id: int, error_msg: str):
    with _conn() as con:
        con.execute(
            "UPDATE posts SET status = 'failed', error_msg = ? WHERE id = ?",
            (error_msg, post_id),
        )


def queue_depth() -> int:
    with _conn() as con:
        row = con.execute(
            "SELECT COUNT(*) FROM posts WHERE status = 'queued' AND image_path IS NOT NULL"
        ).fetchone()
        return row[0]


def get_all_quotes() -> set:
    with _conn() as con:
        rows = con.execute("SELECT quote_text FROM posts").fetchall()
        return {row[0] for row in rows}


def log_generation(requested: int, created: int, model: str, input_tokens: int, output_tokens: int):
    with _conn() as con:
        con.execute(
            """INSERT INTO generation_log (quotes_requested, quotes_created, model_used, input_tokens, output_tokens)
               VALUES (?, ?, ?, ?, ?)""",
            (requested, created, model, input_tokens, output_tokens),
        )


def get_status_summary() -> dict:
    with _conn() as con:
        total = con.execute("SELECT COUNT(*) FROM posts").fetchone()[0]
        queued = con.execute("SELECT COUNT(*) FROM posts WHERE status = 'queued'").fetchone()[0]
        posted = con.execute("SELECT COUNT(*) FROM posts WHERE status = 'posted'").fetchone()[0]
        failed = con.execute("SELECT COUNT(*) FROM posts WHERE status = 'failed'").fetchone()[0]
        last = con.execute(
            "SELECT posted_at FROM posts WHERE status = 'posted' ORDER BY posted_at DESC LIMIT 1"
        ).fetchone()
        return {
            "total": total,
            "queued": queued,
            "posted": posted,
            "failed": failed,
            "last_posted_at": last[0] if last else None,
        }
