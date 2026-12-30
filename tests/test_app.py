import io, os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
os.environ.update(DATA_DIR=tempfile.mkdtemp(), TECH_PASSWORD="t-pass", SUP_PASSWORD="s-pass")
os.environ.pop("ANTHROPIC_API_KEY", None)
from fastapi.testclient import TestClient
from PIL import Image
import app, rules

def client(name, password):
    c = TestClient(app.app)
    assert c.post("/api/login", json={"name": name, "password": password}).status_code == 200
    return c

def test_rules():
    assert rules.parse_number("das panel lage hain") == 10
    job = {"serial": "INV1", "panels": 10}
    flags = rules.evaluate("panels", 10, {"value": 9, "confidence": "high"}, job, [])
    assert any(f.startswith("Conflict") for f in flags)

def test_full_flow():
    tech, sup = client("tech", "t-pass"), client("supervisor", "s-pass")
    assert TestClient(app.app).get("/api/jobs").status_code == 401
    job = tech.post("/api/jobs", json={"site": "S1", "customer": "Demo", "serial": "INV1", "panels": 10}).json()["id"]
    img = io.BytesIO()
    Image.new("RGB", (800, 600), "gray").save(img, "PNG")
    url = f"/api/jobs/{job}/steps/panels"
    send = lambda answer: tech.post(url, data={"answer": answer}, files={"photo": ("a.png", img.getvalue())})
    assert send("is it safe?").status_code == 422
    item = send("nau").json()
    assert any("expected 10" in f for f in item["flags"]) and any("Blurred" in f for f in item["flags"])
    assert tech.get(item["photo"]).status_code == 200
    assert tech.post(url + "/review", json={"decision": "approved"}).status_code == 403
    assert sup.post(url + "/review", json={"decision": "retake"}).status_code == 200
    assert sup.get("/api/jobs").json()[0]["items"]["panels"]["review"] == "retake"

def test_security():
    anon = TestClient(app.app)
    codes = [anon.post("/api/login", json={"name": "nobody", "password": "x"}).status_code for _ in range(6)]
    assert codes == [401] * 5 + [429]
    assert anon.post("/api/logout", headers={"origin": "https://evil.example"}).status_code == 403
    assert "Content-Security-Policy" in anon.get("/health").headers

def test_user_management():
    sup = client("supervisor", "s-pass")
    new = {"name": "ravi", "password": "long-password-1"}
    assert client("tech", "t-pass").post("/api/users", json=new).status_code == 403
    assert sup.post("/api/users", json=new).status_code == 200
    ravi = client("ravi", new["password"])
    assert ravi.get("/api/jobs").json() == []
    sup.post("/api/users/ravi/toggle")
    assert ravi.get("/api/me").status_code == 401

def test_document_and_confidence():
    job = {"site": "S1", "serial": "INV1", "panels": 10}
    fields, flags = rules.check_document({"value": {"site": "S1", "serial": "INV9", "panels": None}, "confidence": "high"}, job)
    assert any("conflict: serial" in f for f in flags) and "Document: panels not found" in flags
    tech = client("tech", "t-pass")
    jid = tech.post("/api/jobs", json=dict(job, customer="Demo")).json()["id"]
    doc = tech.post(f"/api/jobs/{jid}/documents", files={"file": ("w.pdf", b"%PDF-1.4 test")}).json()
    assert doc["confidence"] == "not checked" and doc["flags"]
    assert tech.get(doc["url"]).status_code == 200
    assert tech.post(f"/api/jobs/{jid}/documents/{doc['id']}/review", json={}).status_code == 403
