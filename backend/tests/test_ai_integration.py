import io
import os
import tempfile

_tmp = tempfile.mkdtemp()
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/ai_test.db"
os.environ["UPLOAD_DIR"] = f"{_tmp}/uploads"
os.environ["USE_MOCK_AI"] = "false"
os.environ["PRELOAD_MODELS"] = "true"

from fastapi.testclient import TestClient
from PIL import Image

from app.main import app


def _png_bytes() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (320, 240), "gray").save(buf, "PNG")
    return buf.getvalue()


def test_real_models_and_sqlite_end_to_end():
    with TestClient(app) as client:
        health = client.get("/api/health")
        assert health.status_code == 200
        hdata = health.json()
        assert hdata["database"] == "sqlite"
        assert hdata["ai_mode"] == "local"
        assert hdata["models"]["models_loaded"] == {
            "Bitewing": True,
            "Panoramic": True,
            "Periapical": True,
        }

        reg = client.post(
            "/api/auth/register",
            json={
                "full_name": "Dr Integration",
                "email": "integration@dentora.com",
                "password": "password123",
            },
        )
        assert reg.status_code == 201
        headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

        pat = client.post("/api/patients", json={"name": "Sample Patient", "age": 32}, headers=headers)
        assert pat.status_code == 201
        pid = pat.json()["id"]

        img = _png_bytes()
        for xray_type in ("Panoramic", "Periapical", "Bitewing"):
            up = client.post(
                "/api/xrays",
                headers=headers,
                data={"patient_id": str(pid), "xray_type": xray_type},
                files={"file": ("sample.png", img, "image/png")},
            )
            assert up.status_code == 201, up.text
            xid = up.json()["id"]

            res = client.get(f"/api/xrays/{xid}", headers=headers)
            assert res.status_code == 200
            xdata = res.json()
            assert xdata["status"] == "completed"
            assert len(xdata["findings"]) >= 1
            assert xdata["annotated_image_url"] == f"/api/xrays/{xid}/annotated"
            assert xdata["report_id"] is not None

            ann = client.get(xdata["annotated_image_url"], headers=headers)
            assert ann.status_code == 200
            assert ann.headers["content-type"].startswith("image/")

        stats = client.get("/api/dashboard/stats", headers=headers).json()
        assert stats["total_patients"] == 1
        assert stats["total_xrays"] == 3
        assert stats["xrays_analyzed"] == 3
        assert stats["reports_generated"] == 3
