"""Local review sheet. Run with python app.py and open the printed address."""
from datetime import date, datetime, timedelta
from calendar import monthcalendar, monthrange
from collections import Counter
from html import escape
from itertools import groupby
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import csv
import json
import io
from PIL import Image
import os
from urllib.parse import parse_qs, urlencode, urlsplit
from email.parser import BytesParser
from email import policy
from uuid import uuid4

from artwork import prepare_upload
from generator import generate, provider, PLATFORMS, ROOT
from storage import db, init, PKT, review, save, schedule

TOKEN = uuid4().hex
NAMES = {"linkedin":"LinkedIn", "x":"X", "instagram":"Instagram"}
SUBJECTS = {"ring":"Ring", "bracelet":"Bracelet", "chocolates":"Chocolates", "ring and bracelet":"Ring and bracelet", "box":"Gift box", "basket":"Baby gift basket", "plate":"Nikah plate",
            "booklet":"Nikah booklet", "plate and booklet":"Nikah plate and booklet"}
def esc(value):
    return escape(str(value), quote=True)

def protected():
    return f'<input type="hidden" name="token" value="{TOKEN}">'

STATUS_LABELS = {"Waiting": "Needs review", "Approved": "Ready to schedule",
                 "Scheduled": "Scheduled", "Rejected": "Rejected"}

def badge(status):
    return f'<span class="status {esc(status.lower())}">{esc(STATUS_LABELS[status])}</span>'

def layout(title, content, current="/"):
    links = []
    for path, label in (("/", "Posts"), ("/calendar", "Calendar"), ("/evaluation", "Evaluation results")):
        active = ' aria-current="page"' if path == current else ""
        links.append(f'<a href="{path}"{active}>{label}</a>')
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>{esc(title)} · Wrist.Hive</title><link rel="stylesheet" href="/style.css"><script src="/ui.js" defer></script></head><body>
    <header><nav aria-label="Main"><a class="brand" href="/">Wrist.Hive</a>
    <div class="links">{''.join(links)}</div></nav></header>
    <main>{content}</main></body></html>"""

def steps(current):
    return f'<p class="step">Step {current} of 3</p>'

def home(view="all"):
    with db() as c:
        rows=c.execute("""SELECT p.id,p.idea,p.status,p.version,MIN(c.post_at) AS post_at
            FROM packs p LEFT JOIN calendar c ON p.id=c.pack_id
            GROUP BY p.id ORDER BY p.id DESC""").fetchall()
    if not rows:
        return new_post()
    sections = {"Waiting": [], "Approved": [], "Scheduled": [], "Rejected": []}
    for row in rows:
        status = row["status"]
        url = f"/review?id={row['id']}"
        action = {"Waiting": "Review posts", "Approved": "Choose date",
                  "Scheduled": "View on calendar", "Rejected": "View posts"}[status]
        when = ""
        if status == "Scheduled" and row["post_at"]:
            moment = datetime.fromisoformat(row["post_at"]).astimezone(PKT)
            url = f"/calendar?day={moment.date()}#pack-{row['id']}"
            when = f"<small>{moment:%d %b %Y · %I:%M %p} PKT</small>"
        sections[status].append(f"""<li><a class="draft-item" href="{url}">
            <img loading="lazy" alt="" src="/image?id={row['id']}&amp;v={row['version']}">
            <span class="item-body"><strong>{esc(row['idea'])}</strong>{when}</span>
            <span class="item-action">{action} →</span></a></li>""")
    groups = []
    for status, items in sections.items():
        if not items or view not in ("all", status):
            continue
        group = f'{STATUS_LABELS[status]} <small>({len(items)})</small>'
        listing = f'<ul class="draft-list">{"".join(items)}</ul>'
        if status in ("Scheduled","Rejected") and view == "all":
            groups.append(f'<details class="archive"><summary>{group}</summary>{listing}</details>')
        else:
            groups.append(f'<section class="work-group"><h2>{group}</h2>{listing}</section>')
    return layout("Your posts", f"""<div class="workspace">
        <div class="page-head"><h1>Your posts</h1><a class="primary-link" href="/new">+ New post</a></div>
        {''.join(groups) or '<p>No posts in this view. <a href="/">See all posts</a></p>'}</div>""")

def new_post(idea="", error=""):
    ideas=json.loads((ROOT/"ideas.json").read_text(encoding="utf-8"))
    samples = "".join(f'<option value="{esc(example)}">{label}</option>'
                      for label,example in zip(("Rings","Chocolates","Bracelets"),ideas))
    problem = f'<p class="error" role="alert">{esc(error)}</p>' if error else ""
    return layout("New post", f"""<div class="single">{steps(1)}<h1>New post</h1>
    <form class="panel compose" method="post" action="/generate" data-busy="Writing your posts…">{protected()}
    <label for="idea">What’s your post idea?</label>
    <textarea id="idea" name="idea" maxlength="1200" required placeholder="Example: Promote our rings as birthday gifts. Invite customers to message us for sizes.">{esc(idea)}</textarea>
    <label class="samples" hidden><select aria-label="Use an example idea"><option value="">Use an example…</option>{samples}</select></label>{problem}
    <p class="hint">You’ll review a picture and three drafts for LinkedIn, X and Instagram.</p>
    <div class="form-foot"><button>Generate drafts</button><small>{esc(provider())}</small></div></form></div>""")

def get_pack(i):
    with db() as c:
        row=c.execute("SELECT id,idea,data,source,status,version FROM packs WHERE id=?",(i,)).fetchone()
    if row is None:
        raise ValueError("Draft pack not found.")
    return row

def detail(i, error="", chosen_date="", chosen_time=""):
    r=get_pack(i)
    pack=json.loads(r["data"])
    posts = []
    selectors = []
    for platform in PLATFORMS:
        text = pack[platform]
        count = f"<small>{len(text)} / 279 characters</small>" if platform == "x" else ""
        checked = " checked" if platform == "instagram" else ""
        selectors.append(f'<label><input type="radio" name="channel" value="{platform}"{checked}><span>{NAMES[platform]}</span></label>')
        posts.append(f'<article class="caption-{platform}"><div class="row"><h3>{NAMES[platform]} caption</h3>{count}</div>'
                     f'<p class="copy">{esc(text)}</p></article>')
    controls=""
    picture_form=""
    if r["status"]=="Waiting":
        prompt = (f"Draw one square gift illustration for Wrist.Hive in Sargodha. "
                  f"Subject: {pack['scene']}. Palette: {pack['palette']}. "
                  f"Match this caption: {pack['instagram']}. Use soft daylight. No writing or logos.")
        studio = "https://aistudio.google.com/prompts/new_chat?" + urlencode(
            {"model": "gemini-3.1-flash-lite-image", "prompt": prompt})
        picture_form=f"""<details><summary>Change picture</summary>
        <p><a href="{esc(studio)}" target="_blank" rel="noreferrer">Open the image prompt in Google AI Studio</a></p>
        <form method="post" action="/picture" enctype="multipart/form-data">{protected()}
        <input type="hidden" name="id" value="{i}"><input type="hidden" name="version" value="{r['version']}">
        <label for="picture">Choose the downloaded picture</label>
        <input id="picture" name="picture" type="file" required accept="image/png,image/jpeg,image/webp">
        <button>Use this picture</button></form></details>"""
        controls=f"""<form class="decision" method="post" action="/decision">{protected()}
        <input type="hidden" name="id" value="{i}"><input type="hidden" name="version" value="{r['version']}">
        <div class="actions"><button name="action" value="approve">Approve all 3 posts</button>
        <button class="secondary" name="action" value="reject">Reject</button></div>"""
        if provider()!="Offline writer":
            controls+='''<details><summary>Request a rewrite</summary><label for="note">What should change?</label>
            <textarea id="note" name="note" maxlength="800"></textarea>
            <button name="action" value="rewrite">Rewrite for review</button></details>'''
        controls+="</form>"
    elif r["status"] == "Approved":
        now = datetime.now(PKT)
        suggested = (now + timedelta(days=1)).date().isoformat()
        problem = f'<p role="alert" class="error">{esc(error)}</p>' if error else ""
        controls = f"""<form class="panel schedule-form" method="post" action="/schedule">{protected()}
        <input type="hidden" name="id" value="{i}"><input type="hidden" name="version" value="{r['version']}">
        <p class="approved-note">✓ All three posts are approved.</p>
        <p class="idea">{esc(r['idea'])}</p>
        <div class="date-fields"><label>Posting date<input type="date" name="date" required
        min="{now.date()}" value="{esc(chosen_date or suggested)}"></label>
        <label>Time in Pakistan<input type="time" name="time" required value="{esc(chosen_time or '10:00')}"></label></div>
        <p class="hint" id="schedule-preview" aria-live="polite" hidden></p>
        {problem}<div class="actions"><button>Schedule all 3 posts</button><a href="/">Decide later</a></div></form>"""
    elif r["status"] == "Scheduled":
        with db() as c:
            row = c.execute("SELECT MIN(post_at) FROM calendar WHERE pack_id=?", (i,)).fetchone()
        if row[0]:
            moment = datetime.fromisoformat(row[0]).astimezone(PKT)
            controls = f'<div class="decision"><h2>On the calendar</h2><p>{moment:%d %b %Y, %I:%M %p} PKT</p><a href="/calendar?day={moment.date()}">View in calendar →</a></div>'
    uploaded = pack.get("image_source") == "Uploaded picture"
    subject = "Uploaded picture" if uploaded else SUBJECTS.get(pack.get("scene"), "Gift illustration")
    image_url = f"/image?id={i}&amp;v={r['version']}"
    preview = f"""<section class="preview" aria-label="Post preview">
    <fieldset class="channels"><legend class="sr-only">Preview a platform</legend>{''.join(selectors)}</fieldset>
    <div class="grid"><div class="picture"><figure><a href="{image_url}" target="_blank" rel="noreferrer"
      aria-label="Open full-size picture: {esc(subject)}"><img src="{image_url}" alt="{esc(subject)}"></a>
      <figcaption><strong>{esc(subject)}</strong><small>One picture for all three posts</small></figcaption></figure>
      {picture_form}</div><div class="posts">{''.join(posts)}</div></div></section>"""
    if r["status"] == "Approved":
        return layout("Schedule posts", f"""<div class="single">{steps(3)}<h1>Schedule posts</h1>
            {controls}<details><summary>See approved posts and picture</summary>{preview}</details></div>""")
    if r["status"] == "Waiting":
        return layout("Review posts", f"""<div class="workspace">{steps(2)}<h1>Review posts</h1>
            <p class="idea">{esc(r['idea'])}</p>{preview}{controls}</div>""")
    return layout("Post details",f"""<div class="workspace"><a class="back" href="/">← Your posts</a>
        <div class="title"><h1>Post details</h1>{badge(r['status'])}</div>
        <p class="idea">{esc(r['idea'])}</p>{controls}{preview}</div>""")

def calendar(day=None, month=None):
    today = datetime.now(PKT).date()
    selected = date.fromisoformat(day) if day else None
    anchor = selected or (date.fromisoformat(month + "-01") if month else today)
    start = anchor.replace(day=1)
    last = start.replace(day=monthrange(start.year,start.month)[1])
    month_url = f"/calendar?month={start:%Y-%m}"
    with db() as c:
        rows = c.execute("""SELECT p.id,p.version,p.idea,c.platform,c.post_at FROM calendar c
            JOIN packs p ON p.id=c.pack_id WHERE c.post_at LIKE ?
            ORDER BY c.post_at,p.id,CASE c.platform WHEN 'linkedin' THEN 1 WHEN 'x' THEN 2 ELSE 3 END""",
            (start.strftime("%Y-%m")+"-%",)).fetchall()
        approved = c.execute("SELECT id,idea FROM packs WHERE status='Approved' ORDER BY id DESC").fetchall()
        next_date = c.execute("SELECT MIN(post_at) FROM calendar WHERE post_at>?",
                              (last.isoformat()+"T23:59:59",)).fetchone()[0]

    counts = Counter(r["post_at"][:10] for r in rows)
    weeks = []
    for week in monthcalendar(start.year,start.month):
        cells = []
        for number in week:
            if not number:
                cells.append("<td></td>")
                continue
            dt = start.replace(day=number)
            count = counts[dt.isoformat()]
            active = ' aria-current="true"' if selected == dt else ""
            marked = ' class="has-posts"' if count else ""
            cells.append(f'<td><a href="/calendar?day={dt}"{active}{marked} '
                         f'aria-label="{dt:%d %B %Y}, {count} scheduled posts">{number}</a></td>')
        weeks.append("<tr>"+"".join(cells)+"</tr>")
    weekdays = "".join(f'<th scope="col">{d}</th>' for d in ("Mo","Tu","We","Th","Fr","Sa","Su"))
    picker = f"""<details class="date-picker"><summary>Choose date</summary>
        <div class="date-pop"><table class="month" aria-label="Choose a day in {start:%B %Y}">
        <thead><tr>{weekdays}</tr></thead><tbody>{''.join(weeks)}</tbody></table>
        <p><i aria-hidden="true"></i> Posts scheduled</p></div></details>"""
    prev = f'<a aria-label="Previous month" href="/calendar?month={start-timedelta(days=1):%Y-%m}">‹</a>' if start > date.min else ""
    nxt = f'<a aria-label="Next month" href="/calendar?month={last+timedelta(days=1):%Y-%m}">›</a>' if last < date.max else ""
    controls = f"""<div class="schedule-toolbar"><div class="month-controls">
        <h2>{start:%B %Y}</h2>{prev}{nxt}</div><div class="date-controls">
        <a href="/calendar?day={today}">Today</a>{picker}</div></div>"""
    dates = []
    for iso_day, entries in groupby(rows,key=lambda r:r["post_at"][:10]):
        if selected and iso_day != selected.isoformat():
            continue
        day_date = date.fromisoformat(iso_day)
        items = []
        for (timestamp, pack_id), pack_rows in groupby(entries,key=lambda r:(r["post_at"],r["id"])):
            pack = list(pack_rows)
            first = pack[0]
            channels = " · ".join(NAMES[row["platform"]] for row in pack)
            items.append(f"""<li id="pack-{pack_id}"><a class="schedule-entry" href="/review?id={pack_id}">
                <img alt="" width="84" height="84" src="/thumbnail?id={pack_id}&amp;v={first['version']}">
                <span class="schedule-text"><time datetime="{timestamp}">{datetime.fromisoformat(timestamp):%I:%M %p} PKT</time>
                <strong>{esc(first['idea'])}</strong><small>{channels}</small></span>
                <span class="open-post">View posts →</span></a></li>""")
        dates.append(f"""<section class="schedule-day"><h3><time datetime="{iso_day}">{day_date:%A, %d %B}</time></h3>
                     <ul>{''.join(items)}</ul></section>""")
    show_month = f'<a href="{month_url}">Show whole month</a>' if selected else ""
    if not dates:
        period = selected.strftime("%A, %d %B") if selected else start.strftime("%B")
        lines = f"<p>No posts scheduled for {period}.</p>"
        if next_date and not selected:
            next_day = date.fromisoformat(next_date[:10])
            lines += f'<a href="/calendar?day={next_day}">Next scheduled day · {next_day:%d %b %Y}</a>'
        dates.append(f'<div class="empty-schedule">{lines}</div>')
    queue = ""
    if approved:
        items = "".join(f'<li><a href="/review?id={r["id"]}">{esc(r["idea"])} <span>Choose time →</span></a></li>'
                        for r in approved)
        queue = f'<section class="queue"><h2>Ready to schedule</h2><ul>{items}</ul></section>'
    return layout("Calendar", f"""<div class="schedule-workspace"><h1>Post calendar</h1>{controls}
        <div id="agenda">{''.join(dates)}{show_month}</div>{queue}</div>""", "/calendar")

def evaluation():
    checks = {
        "tone": "Topic, voice and format",
        "length": "Platform length",
        "no_banned_phrase": "No banned phrases",
        "call_to_action": "Invitation to shop or get in touch",
    }
    sections = []
    for source, name, folder in (("n8n", "n8n · Gemini", ROOT / "n8n"),
                                 ("website", "Website · Offline writer", ROOT)):
        with (folder / "evaluation" / "scores.csv").open(encoding="utf-8") as scores:
            rows = list(csv.DictReader(scores))
        total = len(rows)
        passed = sum(row["pass"] == "True" for row in rows)
        results = "".join(
            f'<tr><th scope="row">{label}</th><td>{sum(r[key] == "True" for r in rows)} / {total}</td></tr>'
            for key, label in checks.items()
        )
        ideas = len({r["idea_id"] for r in rows})
        sections.append(f'''<section class="report" id="{source}" aria-labelledby="{source}-title">
            <h2 id="{source}-title">{name}</h2><p><strong>{passed} of {total} drafts passed</strong> across {ideas} ideas.</p>
            <table aria-labelledby="{source}-title"><thead><tr><th scope="col">Check</th><th scope="col">Passed</th></tr></thead>
            <tbody>{results}</tbody></table></section>''')
    return layout("Evaluation results", f'''<div class="single"><h1>Evaluation results</h1>
        <p class="intro">Last saved tests for LinkedIn, X and Instagram.</p>{"".join(sections)}</div>''', "/evaluation")

class Handler(BaseHTTPRequestHandler):
    def reply(self,body,kind="text/html; charset=utf-8",status=200):
        data=body.encode() if isinstance(body,str) else body
        self.send_response(status)
        self.send_header("Content-Type",kind)
        self.send_header("Content-Length",str(len(data)))
        self.send_header("Cache-Control","no-store")
        self.end_headers()
        self.wfile.write(data)

    def failure(self,exc):
        self.reply(layout("Review sheet",f'<h1>Action needs attention</h1><p>{esc(exc)}</p><a href="/">Return to review sheet</a>'),status=400)

    def do_GET(self):
        route=urlsplit(self.path)
        try:
            if route.path=="/": return self.reply(home(parse_qs(route.query).get("view",["all"])[0]))
            if route.path=="/new": return self.reply(new_post())
            if route.path=="/evaluation": return self.reply(evaluation())
            if route.path=="/calendar":
                params = parse_qs(route.query)
                return self.reply(calendar(params.get("day",[None])[0],params.get("month",[None])[0]))
            if route.path=="/style.css": return self.reply((ROOT/"style.css").read_bytes(),"text/css")
            if route.path=="/ui.js": return self.reply((ROOT/"ui.js").read_bytes(),"text/javascript")
            if route.path in ("/review","/image","/thumbnail"):
                i=int(parse_qs(route.query).get("id",["0"])[0])
                if route.path=="/review": return self.reply(detail(i))
                with db() as c: row=c.execute("SELECT image FROM packs WHERE id=?",(i,)).fetchone()
                if row and route.path=="/thumbnail":
                    with Image.open(io.BytesIO(row[0])) as image:
                        image.thumbnail((180,180), Image.Resampling.LANCZOS)
                        thumbnail = io.BytesIO()
                        image.convert("RGB").save(thumbnail,format="JPEG",quality=82)
                    return self.reply(thumbnail.getvalue(),"image/jpeg")
                if row: return self.reply(row[0],"image/png")
            self.send_error(404)
        except ValueError as exc: self.failure(exc)

    def do_POST(self):
        try:
            length=int(self.headers.get("Content-Length",0))
            if self.path=="/picture":
                if not 0 < length <= 16*1024*1024: raise ValueError("Choose a file under 16 MB.")
                if self.headers.get_content_type()!="multipart/form-data": raise ValueError("Expected an image upload.")
                mime_type=self.headers["Content-Type"]
                form=BytesParser(policy=policy.default).parsebytes(
                    f"Content-Type: {mime_type}\r\n\r\n".encode("ascii")+self.rfile.read(length))
                fields={p.get_param("name",header="content-disposition"):p.get_payload(decode=True)
                        for p in form.iter_parts()}
                if fields.get("token")!=TOKEN.encode(): raise ValueError("Reload the sheet and try again.")
                i=int(fields["id"])
                review(i,int(fields["version"]),"attach",replacement=prepare_upload(fields["picture"]))
                self.send_response(303)
                self.send_header("Location",f"/review?id={i}")
                self.end_headers()
                return
            if not 0 < length <= 16000: raise ValueError("Form is too large or empty.")
            fields={k:v[0] for k,v in parse_qs(self.rfile.read(length).decode()).items()}
            if fields.get("token")!=TOKEN: raise ValueError("Reload the sheet and try again.")
            if self.path=="/generate":
                idea=fields.get("idea","").strip()
                try:
                    i=save(idea,generate(idea),provider())
                except ValueError as exc:
                    return self.reply(new_post(idea=idea,error=str(exc)),status=400)
                target=f"/review?id={i}"
            elif self.path=="/decision":
                i=int(fields["id"])
                action=fields["action"]
                replacement=None
                if action=="rewrite":
                    note=fields.get("note","").strip()
                    if not 1 <= len(note) <= 800: raise ValueError("Enter a short review note first.")
                    r=get_pack(i)
                    if r["status"]!="Waiting" or r["version"]!=int(fields["version"]):
                        raise ValueError("This review has changed. Reload the sheet.")
                    pack=generate(r["idea"],note,json.loads(r["data"]))
                    replacement=(pack,provider())
                review(i,int(fields["version"]),action,replacement=replacement)
                target=f"/review?id={i}"
            elif self.path=="/schedule":
                i=int(fields["id"])
                day, hour = fields.get("date",""), fields.get("time","")
                try:
                    scheduled_day=schedule(i,int(fields["version"]),fields.get("when") or f"{day}T{hour}")
                except ValueError as exc:
                    if get_pack(i)["status"] == "Approved":
                        return self.reply(detail(i,str(exc),day,hour),status=400)
                    raise
                target=f"/calendar?day={scheduled_day}#pack-{i}"
            else: return self.send_error(404)
            self.send_response(303)
            self.send_header("Location",target)
            self.end_headers()
        except (KeyError, ValueError) as exc: self.failure(exc)

if __name__=="__main__":
    init()
    port=int(os.environ.get("PORT","8787"))
    print(f"Open http://127.0.0.1:{port}   |   Writer: {provider()}",flush=True)
    ThreadingHTTPServer(("127.0.0.1",port),Handler).serve_forever()



