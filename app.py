import hashlib, io, json, os, secrets, sqlite3, time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from fastapi import Cookie, Depends, FastAPI, File, Form, HTTPException, Request, Response, UploadFile
from fastapi.responses import FileResponse
from PIL import Image, ImageFilter, ImageOps, ImageStat
from pydantic import BaseModel, Field
import ai, rules, security

BASE = Path(__file__).parent
DATA = Path(os.getenv("DATA_DIR", BASE / "data"))
DATA.mkdir(parents=True, exist_ok=True)

@contextmanager
def db():
    con = sqlite3.connect(DATA / "saathi.db", timeout=15)
    con.row_factory = sqlite3.Row
    try:
        with con:
            yield con
    finally:
        con.close()

def hashed(password, salt):
    return hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), 200_000).hex()

def init():
    with db() as c:
        c.executescript("""
        PRAGMA journal_mode=WAL;
        CREATE TABLE IF NOT EXISTS docs(job TEXT, id TEXT, data TEXT, PRIMARY KEY(job, id));
        CREATE TABLE IF NOT EXISTS attempts(key TEXT, at REAL);
        CREATE TABLE IF NOT EXISTS history(job TEXT, step TEXT, data TEXT, at REAL, who TEXT);
        CREATE TABLE IF NOT EXISTS users(name TEXT PRIMARY KEY, role TEXT, salt TEXT, hash TEXT);
        CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY, name TEXT, expires REAL);
        CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY, owner TEXT, site TEXT, customer TEXT,
          serial TEXT, panels INTEGER, created TEXT);
        CREATE TABLE IF NOT EXISTS items(job TEXT, step TEXT, data TEXT, PRIMARY KEY(job, step));
        CREATE TABLE IF NOT EXISTS audit(job TEXT, at TEXT, who TEXT, action TEXT);""")
        if "active" not in [r["name"] for r in c.execute("PRAGMA table_info(users)")]:
            c.execute("ALTER TABLE users ADD COLUMN active INTEGER DEFAULT 1")
        production = os.getenv("APP_ENV") == "production"
        if production and not c.execute("SELECT 1 FROM users WHERE role='Supervisor'").fetchone() \
                and len(os.getenv("SUP_PASSWORD", "")) < 12:
            raise RuntimeError("Set SUP_PASSWORD to at least 12 characters")
        for name, role, env in (("tech", "Technician", "TECH_PASSWORD"), ("supervisor", "Supervisor", "SUP_PASSWORD")):
            if not (production and name == "tech") and not c.execute("SELECT 1 FROM users WHERE name=?", (name,)).fetchone():
                password = os.getenv(env) or secrets.token_urlsafe(9)
                salt = secrets.token_hex(16)
                c.execute("INSERT INTO users(name,role,salt,hash) VALUES(?,?,?,?)", (name, role, salt, hashed(password, salt)))
                if not os.getenv(env):
                    print(f"Created user '{name}' with password: {password}")

init()
app = FastAPI(title="SiteCheck Saathi", docs_url=None, redoc_url=None, openapi_url=None)
app.middleware("http")(security.guard)

def user(session: str = Cookie("")):
    with db() as c:
        row = c.execute("SELECT u.name,u.role FROM sessions s JOIN users u USING(name) WHERE token=? AND expires>? AND u.active=1",
                        (session, time.time())).fetchone()
    if not row:
        raise HTTPException(401, "Please sign in")
    return dict(row)

def audit(c, job, who, action):
    c.execute("INSERT INTO audit VALUES(?,?,?,?)", (job, datetime.now(timezone.utc).isoformat(timespec="seconds"), who, action))

def own_job(c, job_id, u):
    j = c.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
    if not j or (u["role"] != "Supervisor" and j["owner"] != u["name"]):
        raise HTTPException(404, "Job not found")
    return dict(j)

class Login(BaseModel):
    name: str
    password: str

@app.post("/api/login")
def login(body: Login, request: Request, response: Response):
    key = f"{body.name}|{request.client.host}"
    with db() as c:
        c.execute("DELETE FROM attempts WHERE at<?", (time.time() - 900,))
        c.execute("DELETE FROM sessions WHERE expires<?", (time.time(),))
        if c.execute("SELECT COUNT(*) FROM attempts WHERE key=?", (key,)).fetchone()[0] >= 5:
            raise HTTPException(429, "Too many attempts. Wait 15 minutes.")
        u = c.execute("SELECT * FROM users WHERE name=?", (body.name,)).fetchone()
        if not u or not u["active"] or not secrets.compare_digest(u["hash"], hashed(body.password, u["salt"])):
            c.execute("INSERT INTO attempts VALUES(?,?)", (key, time.time()))
            c.commit()
            raise HTTPException(401, "Wrong name or password")
        token = secrets.token_urlsafe(32)
        c.execute("INSERT INTO sessions VALUES(?,?,?)", (token, u["name"], time.time() + 43200))
    response.set_cookie("session", token, httponly=True, samesite="strict",
                        secure=os.getenv("COOKIE_SECURE") == "1", max_age=43200)
    return {"name": u["name"], "role": u["role"]}

@app.post("/api/logout")
def logout(response: Response, session: str = Cookie("")):
    with db() as c:
        c.execute("DELETE FROM sessions WHERE token=?", (session,))
    response.delete_cookie("session")

@app.get("/api/me")
def me(u=Depends(user)):
    return u

@app.get("/api/jobs")
def jobs(u=Depends(user)):
    with db() as c:
        rows = c.execute("SELECT * FROM jobs WHERE ?='Supervisor' OR owner=? ORDER BY created",
                         (u["role"], u["name"])).fetchall()
        return [dict(j, tech=j["owner"],
                     documents=[json.loads(r["data"]) for r in c.execute("SELECT data FROM docs WHERE job=?", (j["id"],))],
                     items={r["step"]: json.loads(r["data"]) for r in c.execute("SELECT * FROM items WHERE job=?", (j["id"],))},
                     log=[f"{a['at']} · {a['who']} · {a['action']}" for a in c.execute("SELECT * FROM audit WHERE job=?", (j["id"],))])
                for j in rows]

class Job(BaseModel):
    site: str = Field(pattern=r"^[A-Za-z0-9_-]{1,30}$")
    customer: str = Field(max_length=80)
    serial: str = Field(min_length=1, max_length=40)
    panels: int = Field(gt=0, le=500)

@app.post("/api/jobs")
def create(body: Job, u=Depends(user)):
    job_id = secrets.token_hex(6)
    with db() as c:
        c.execute("INSERT INTO jobs VALUES(?,?,?,?,?,?,?)", (job_id, u["name"], body.site, body.customer,
                  body.serial, body.panels, datetime.now(timezone.utc).isoformat()))
        audit(c, job_id, u["name"], "Job created")
    return {"id": job_id}

def process(raw):
    try:
        img = ImageOps.exif_transpose(Image.open(io.BytesIO(raw))).convert("RGB")
    except Exception:
        raise HTTPException(400, "This file is not a readable photo")
    img.thumbnail((1600, 1600))
    small = img.convert("L")
    small = small.resize((400, max(3, round(400 * small.height / small.width))))
    edges = small.filter(ImageFilter.Kernel((3, 3), [0, -1, 0, -1, 4, -1, 0, -1, 0], 1, 128))
    flags = []
    if ImageStat.Stat(edges.crop((1, 1, small.width - 1, small.height - 1))).var[0] < 60:
        flags.append("Blurred photo: retake advised")
    if ImageStat.Stat(small).mean[0] < 50:
        flags.append("Dark photo: retake advised")
    out = io.BytesIO()
    img.save(out, "JPEG", quality=85)  # re-encoding also strips location metadata
    return out.getvalue(), flags

def supervisor_only(u=Depends(user)):
    if u["role"] != "Supervisor":
        raise HTTPException(403, "Supervisor only")
    return u

@app.post("/api/jobs/{job_id}/steps/{step}")
def record(job_id: str, step: str, answer: str = Form(..., max_length=500), speech: float | None = Form(None, ge=0, le=1),
           photo: UploadFile | None = File(None), u=Depends(user)):
    if step not in rules.STEPS:
        raise HTTPException(404, "Unknown step")
    with db() as c:
        job = own_job(c, job_id, u)
    if photo is None:
        item = {"value": answer, "flags": ["Missing photo: needs follow-up"]}
    else:
        if rules.is_safety_request(answer):
            raise HTTPException(422, "I cannot certify safety. Ask a qualified supervisor, and record only what you observed.")
        value = rules.parse_value(step, answer)
        if value is None:
            raise HTTPException(422, "I could not understand that value. Type it in digits or letters.")
        with db() as c:
            recent = c.execute("SELECT COUNT(*) FROM history WHERE who=? AND at>?", (u["name"], time.time() - 3600)).fetchone()[0]
        if recent >= int(os.getenv("CHECKS_PER_HOUR", "60")):
            raise HTTPException(429, "Hourly photo check limit reached")
        raw = photo.file.read(8_000_001)
        if len(raw) > 8_000_000:
            raise HTTPException(413, "Photo is larger than 8 MB")
        jpeg, quality = process(raw)
        start = time.time()
        seen = ai.read_photo(jpeg, rules.STEPS[step][1])
        name = f"{job_id}-{step}-{secrets.token_hex(4)}.jpg"
        (DATA / name).write_bytes(jpeg)
        item = {"value": value, "read": seen.get("value") if seen else None, "seen": seen.get("seen") if seen else None,
                "flags": rules.evaluate(step, value, seen, job, quality), "photo": f"/api/photo/{job_id}/{name}",
                "confidence": seen.get("confidence", "low") if seen else "not checked", "speech": speech,
                "ms": round((time.time() - start) * 1000) if seen else 0}
    with db() as c:
        c.execute("INSERT OR REPLACE INTO items VALUES(?,?,?)", (job_id, step, json.dumps(item)))
        c.execute("INSERT INTO history VALUES(?,?,?,?,?)", (job_id, step, json.dumps(item), time.time(), u["name"]))
        audit(c, job_id, u["name"], f"Recorded {step} with {len(item['flags'])} flag(s)")
    return item

class Review(BaseModel):
    decision: str = Field(pattern="^(approved|retake)$")

@app.post("/api/jobs/{job_id}/steps/{step}/review")
def review(job_id: str, step: str, body: Review, u=Depends(user)):
    if u["role"] != "Supervisor":
        raise HTTPException(403, "Supervisor only")
    with db() as c:
        row = c.execute("SELECT data FROM items WHERE job=? AND step=?", (job_id, step)).fetchone()
        if not row:
            raise HTTPException(404, "Nothing recorded for this step")
        c.execute("UPDATE items SET data=? WHERE job=? AND step=?",
                  (json.dumps(dict(json.loads(row["data"]), review=body.decision)), job_id, step))
        audit(c, job_id, u["name"], f"{body.decision} {step}")

@app.post("/api/jobs/{job_id}/documents")
def add_document(job_id: str, file: UploadFile = File(...), u=Depends(user)):
    with db() as c:
        job = own_job(c, job_id, u)
        recent = c.execute("SELECT COUNT(*) FROM history WHERE who=? AND at>?", (u["name"], time.time() - 3600)).fetchone()[0]
    if recent >= int(os.getenv("CHECKS_PER_HOUR", "60")):
        raise HTTPException(429, "Hourly check limit reached")
    raw = file.file.read(5_000_001)
    if len(raw) > 5_000_000:
        raise HTTPException(413, "Document is larger than 5 MB")
    if raw.startswith(b"%PDF-"):
        media, ext = "application/pdf", "pdf"
    else:
        raw, _ = process(raw)
        media, ext = "image/jpeg", "jpg"
    doc_id = secrets.token_hex(6)
    (DATA / f"{job_id}-doc-{doc_id}.{ext}").write_bytes(raw)
    seen = ai.read_photo(raw, 'This is a work order. Set "value" to an object {"site": site ID, "serial": inverter serial, '
                              '"panels": panel count}, using null for anything not written.', media)
    fields, flags = rules.check_document(seen, job)
    doc = {"id": doc_id, "name": (file.filename or "document")[:80], "fields": fields, "flags": flags,
           "confidence": seen.get("confidence", "low") if seen else "not checked",
           "url": f"/api/doc/{job_id}/{job_id}-doc-{doc_id}.{ext}"}
    with db() as c:
        c.execute("INSERT INTO docs VALUES(?,?,?)", (job_id, doc_id, json.dumps(doc)))
        c.execute("INSERT INTO history VALUES(?,?,?,?,?)", (job_id, "document", json.dumps(doc), time.time(), u["name"]))
        audit(c, job_id, u["name"], f"Added document with {len(flags)} flag(s)")
    return doc

@app.post("/api/jobs/{job_id}/documents/{doc_id}/review")
def review_document(job_id: str, doc_id: str, u=Depends(supervisor_only)):
    with db() as c:
        row = c.execute("SELECT data FROM docs WHERE job=? AND id=?", (job_id, doc_id)).fetchone()
        if not row:
            raise HTTPException(404, "Document not found")
        c.execute("UPDATE docs SET data=? WHERE job=? AND id=?",
                  (json.dumps(dict(json.loads(row["data"]), review="approved")), job_id, doc_id))
        audit(c, job_id, u["name"], "approved document")

@app.get("/api/doc/{job_id}/{name}")
def document_file(job_id: str, name: str, u=Depends(user)):
    with db() as c:
        own_job(c, job_id, u)
    path = DATA / Path(name).name
    if not name.startswith(job_id + "-doc-") or not path.is_file():
        raise HTTPException(404, "Document not found")
    return FileResponse(path, filename=name)

@app.get("/api/photo/{job_id}/{name}")
def photo_file(job_id: str, name: str, u=Depends(user)):
    with db() as c:
        own_job(c, job_id, u)
    path = DATA / Path(name).name
    if not name.startswith(job_id + "-") or not path.is_file():
        raise HTTPException(404, "Photo not found")
    return FileResponse(path)

class NewUser(BaseModel):
    name: str = Field(pattern=r"^[a-z0-9_.-]{3,30}$")
    password: str = Field(min_length=12, max_length=128)

class Password(BaseModel):
    current: str
    new: str = Field(min_length=12, max_length=128)

def supervisor(u=Depends(user)):
    if u["role"] != "Supervisor":
        raise HTTPException(403, "Supervisor only")
    return u

def set_password(c, name, password):
    salt = secrets.token_hex(16)
    c.execute("UPDATE users SET salt=?, hash=? WHERE name=?", (salt, hashed(password, salt), name))
    c.execute("DELETE FROM sessions WHERE name=?", (name,))

@app.get("/api/users")
def users(u=Depends(supervisor)):
    with db() as c:
        return [dict(r) for r in c.execute("SELECT name,role,active FROM users ORDER BY name")]

@app.post("/api/users")
def add_user(body: NewUser, u=Depends(supervisor)):
    with db() as c:
        if c.execute("SELECT 1 FROM users WHERE name=?", (body.name,)).fetchone():
            raise HTTPException(409, "That name is already taken")
        c.execute("INSERT INTO users(name,role,salt,hash) VALUES(?,'Technician','','')", (body.name,))
        set_password(c, body.name, body.password)

@app.post("/api/users/{name}/toggle")
def toggle(name: str, u=Depends(supervisor)):
    with db() as c:
        c.execute("UPDATE users SET active=1-active WHERE name=? AND role='Technician'", (name,))
        c.execute("DELETE FROM sessions WHERE name=?", (name,))

@app.post("/api/password")
def change_password(body: Password, u=Depends(user)):
    with db() as c:
        row = c.execute("SELECT * FROM users WHERE name=?", (u["name"],)).fetchone()
        if not secrets.compare_digest(row["hash"], hashed(body.current, row["salt"])):
            raise HTTPException(403, "Current password is wrong")
        set_password(c, u["name"], body.new)

@app.get("/health")
def health():
    with db() as c:
        c.execute("SELECT 1")
    return {"ok": True}

@app.get("/app.js")
def script():
    return FileResponse(BASE / "static" / "app.js", media_type="text/javascript")

@app.get("/")
def index():
    return FileResponse(BASE / "static" / "index.html")
