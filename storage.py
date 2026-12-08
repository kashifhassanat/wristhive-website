"""Pending drafts and the approved content calendar share a local SQLite file."""
import json
import os
import sqlite3
from contextlib import contextmanager, closing
from datetime import datetime, timezone, timedelta
from pathlib import Path
from artwork import render
from generator import PLATFORMS, ROOT

PKT = timezone(timedelta(hours=5))

@contextmanager
def db():
    path = Path(os.environ.get("REVIEW_DB", ROOT / "local" / "review.sqlite"))
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path)) as conn:
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys=ON")
        with conn:
            yield conn

def init():
    with db() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS packs (
            id INTEGER PRIMARY KEY, idea TEXT NOT NULL, data TEXT NOT NULL, image BLOB NOT NULL,
            source TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'Waiting', version INTEGER NOT NULL DEFAULT 1);
        CREATE TABLE IF NOT EXISTS calendar (
            pack_id INTEGER REFERENCES packs(id), platform TEXT, post_at TEXT NOT NULL,
            PRIMARY KEY (pack_id, platform));
        UPDATE packs SET status='Scheduled', version=version+1
        WHERE status='Approved' AND EXISTS (SELECT 1 FROM calendar WHERE pack_id=packs.id);
        """)
        old = c.execute("""SELECT id,idea,data,version FROM packs WHERE status='Waiting'
            AND COALESCE(json_extract(data,'$.art_version'),0)<3
            AND COALESCE(json_extract(data,'$.image_source'),'Offline illustration')
                IN ('Offline illustration','Gemini drawing','Gift illustration')""").fetchall()
        for row in old:
            pack = json.loads(row["data"])
            pack.update(art_version=3, image_source="Gift illustration")
            c.execute("""UPDATE packs SET image=?,data=?,version=version+1
                WHERE id=? AND status='Waiting' AND version=?""",
                (render(row["idea"],pack),json.dumps(pack),row["id"],row["version"]))

def save(idea, pack, source):
    png = render(idea, pack)
    pack = {**pack, "image_source": "Gift illustration", "art_version": 3}
    with db() as c:
        return c.execute("INSERT INTO packs(idea,data,image,source) VALUES(?,?,?,?)",
                         (idea,json.dumps(pack),png,source)).lastrowid

def schedule(pack_id, version, when):
    try:
        moment = datetime.strptime(when, "%Y-%m-%dT%H:%M").replace(tzinfo=PKT)
    except (TypeError, ValueError) as exc:
        raise ValueError("Choose a date and time in Pakistan time.") from exc
    if moment <= datetime.now(PKT):
        raise ValueError("Choose a future time for the calendar.")
    with db() as c:
        updated = c.execute("""UPDATE packs SET status='Scheduled',version=version+1
            WHERE id=? AND version=? AND status='Approved'""", (pack_id,version))
        if updated.rowcount != 1:
            raise ValueError("Only an approved, unscheduled draft can be scheduled. Reopen the draft.")
        c.executemany("INSERT INTO calendar VALUES(?,?,?)",
                      [(pack_id,p,moment.isoformat(timespec="minutes")) for p in PLATFORMS])
    return moment.date()

def review(pack_id, version, action, replacement=None):
    with db() as c:
        if action == "approve":
            status = "Approved"
        elif action == "reject":
            status = "Rejected"
        elif action in ("rewrite", "attach") and replacement:
            status = "Waiting"
        else:
            raise ValueError("Unknown review action.")
        updated = c.execute("UPDATE packs SET status=?,version=version+1 WHERE id=? AND version=? AND status='Waiting'",
                            (status,pack_id,version))
        if updated.rowcount != 1:
            raise ValueError("This review has changed. Reload the sheet.")
        if action == "rewrite":
            data,source = replacement
            previous = json.loads(c.execute("SELECT data FROM packs WHERE id=?", (pack_id,)).fetchone()[0])
            image_source = previous.get("image_source", "Offline illustration")
            if image_source in ("Gemini drawing", "Offline illustration", "Gift illustration"):
                png = render("", data)
                image_source = "Gift illustration"
                c.execute("UPDATE packs SET image=? WHERE id=?", (png, pack_id))
            c.execute("UPDATE packs SET data=?,source=? WHERE id=?",
                      (json.dumps({**data, "image_source": image_source, "art_version": 3}),source,pack_id))
        elif action == "attach":
            c.execute("""UPDATE packs SET image=?,data=json_set(data,'$.image_source','Uploaded picture')
                         WHERE id=?""", (replacement,pack_id))

