import io
import os
import tempfile

_tmp = tempfile.mkdtemp()
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/test.db"
os.environ["UPLOAD_DIR"] = f"{_tmp}/uploads"
os.environ["USE_MOCK_AI"] = "true"
os.environ["AI_SERVICE_KEY"] = "test-key"

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.main import app


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def png_bytes():
    buf = io.BytesIO()
    Image.new("RGB", (20, 20), "white").save(buf, "PNG")
    return buf.getvalue()


def register(client, email, name="Dr Test"):
    r = client.post("/api/auth/register", json={
        "full_name": name, "email": email, "password": "password123"})
    assert r.status_code == 201, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_auth_flow(client):
    register(client, "a@x.com")
    assert client.post("/api/auth/register", json={
        "full_name": "Dup", "email": "A@x.com", "password": "password123"}).status_code == 409
    assert client.post("/api/auth/login", json={"email": "a@x.com", "password": "bad"}).status_code == 401
    r = client.post("/api/auth/login", json={"email": "a@x.com", "password": "password123"})
    assert r.status_code == 200 and "access_token" in r.json()
    assert client.get("/api/patients").status_code == 401
    assert client.get("/api/patients", headers={"Authorization": "Bearer junk"}).status_code == 401


def test_doctor_isolation_and_full_flow(client):
    a = register(client, "doc1@x.com", "Doc One")
    b = register(client, "doc2@x.com", "Doc Two")

    pid = client.post("/api/patients", json={"name": "Ahmed Mohamed", "age": 28}, headers=a).json()["id"]

    # upload as A -> mock AI runs in background -> completed + report
    r = client.post("/api/xrays", headers=a, data={"patient_id": pid, "xray_type": "Panoramic"},
                    files={"file": ("x.png", png_bytes(), "image/png")})
    assert r.status_code == 201, r.text
    xid = r.json()["id"]
    x = client.get(f"/api/xrays/{xid}", headers=a).json()
    assert x["status"] == "completed" and len(x["findings"]) == 2 and x["report_id"]
    rid = x["report_id"]
    assert client.get(f"/api/xrays/{xid}/image", headers=a).status_code == 200

    # B cannot see anything of A
    assert client.get("/api/patients", headers=b).json() == []
    assert client.get(f"/api/patients/{pid}", headers=b).status_code == 404
    assert client.delete(f"/api/patients/{pid}", headers=b).status_code == 404
    assert client.get(f"/api/xrays/{xid}", headers=b).status_code == 404
    assert client.get(f"/api/xrays/{xid}/image", headers=b).status_code == 404
    assert client.get(f"/api/reports/{rid}", headers=b).status_code == 404
    assert client.patch(f"/api/reports/{rid}", json={"notes": "x"}, headers=b).status_code == 404
    assert client.get("/api/reports", headers=b).json() == []
    # B can't upload for A's patient
    assert client.post("/api/xrays", headers=b, data={"patient_id": pid},
                       files={"file": ("x.png", png_bytes(), "image/png")}).status_code == 404

    # reports + dashboard for A
    assert len(client.get("/api/reports?q=ahmed", headers=a).json()) == 1
    assert client.get("/api/reports?q=zzz", headers=a).json() == []
    d = client.patch(f"/api/reports/{rid}", json={"notes": "ok"}, headers=a).json()
    assert d["notes"] == "ok" and d["patient_name"] == "Ahmed Mohamed"
    s = client.get("/api/dashboard/stats", headers=a).json()
    assert (s["total_patients"], s["xrays_analyzed"], s["reports_generated"]) == (1, 1, 1)
    s2 = client.get("/api/dashboard/stats", headers=b).json()
    assert s2["total_patients"] == 0 and s2["reports_generated"] == 0

    # deleting patient cascades
    assert client.delete(f"/api/patients/{pid}", headers=a).status_code == 204
    assert client.get(f"/api/xrays/{xid}", headers=a).status_code == 404


def test_upload_validation(client):
    a = register(client, "v@x.com")
    pid = client.post("/api/patients", json={"name": "Val Patient"}, headers=a).json()["id"]
    bad = client.post("/api/xrays", headers=a, data={"patient_id": pid},
                      files={"file": ("x.png", b"not an image", "image/png")})
    assert bad.status_code == 400
    bad_type = client.post("/api/xrays", headers=a, data={"patient_id": pid, "xray_type": "Foo"},
                           files={"file": ("x.png", png_bytes(), "image/png")})
    assert bad_type.status_code == 422


def test_ai_results_endpoint_and_profile(client):
    a = register(client, "p@x.com")
    pid = client.post("/api/patients", json={"name": "Pat Pat"}, headers=a).json()["id"]
    xid = client.post("/api/xrays", headers=a, data={"patient_id": pid},
                      files={"file": ("x.png", png_bytes(), "image/png")}).json()["id"]
    body = {"findings": [{"name": "Cyst", "confidence": 55.5}]}
    assert client.post(f"/api/xrays/{xid}/results", json=body).status_code == 401
    assert client.post(f"/api/xrays/{xid}/results", json=body,
                       headers={"X-API-Key": "wrong"}).status_code == 401
    r = client.post(f"/api/xrays/{xid}/results", json=body, headers={"X-API-Key": "test-key"})
    assert r.status_code == 200 and [f["name"] for f in r.json()["findings"]] == ["Cyst"]
    # a doctor token must NOT work as AI key
    assert client.post(f"/api/xrays/{xid}/results", json=body, headers=a).status_code == 401

    me = client.put("/api/doctors/me", json={"phone": "010", "specialization": "Orthodontist"}, headers=a)
    assert me.json()["phone"] == "010"
    assert client.post("/api/doctors/me/change-password",
                       json={"current_password": "nope", "new_password": "newpassword1"},
                       headers=a).status_code == 400
    assert client.post("/api/doctors/me/change-password",
                       json={"current_password": "password123", "new_password": "newpassword1"},
                       headers=a).status_code == 204
    assert client.post("/api/auth/login", json={"email": "p@x.com", "password": "newpassword1"}).status_code == 200
