"""
Bridge between the FastAPI backend and the Dentora AI inference engines.

Modes (configured in .env):
1) AI_SERVICE_URL set  -> forwards image to external AI HTTP microservice.
2) USE_MOCK_AI=true    -> returns deterministic mock findings (for unit tests).
3) Default (local AI)  -> runs the integrated Bitewing / Panoramic / Periapical PyTorch YOLO models.
"""
from pathlib import Path

import httpx

from ..config import settings
from ..schemas import AnalysisResultsIn, FindingIn


def analyze_xray(path: Path, xray_type: str = "Panoramic") -> tuple[list[FindingIn], str | None]:
    if settings.ai_service_url:
        headers = {"X-API-Key": settings.ai_service_key} if settings.ai_service_key else {}
        with open(path, "rb") as f:
            resp = httpx.post(
                settings.ai_service_url,
                files={"file": (path.name, f)},
                data={"xray_type": xray_type},
                headers=headers,
                timeout=120,
            )
        resp.raise_for_status()
        return AnalysisResultsIn.model_validate(resp.json()).findings, None

    if settings.use_mock_ai:
        return _mock_findings(), None

    from .ai_models import registry

    return registry.analyze(path, xray_type)


def analyze_image(path: Path, xray_type: str = "Panoramic") -> list[FindingIn]:
    findings, _ = analyze_xray(path, xray_type)
    return findings


def _mock_findings() -> list[FindingIn]:
    return [
        FindingIn(
            name="Dental Caries",
            confidence=92,
            description="Potential dental decay detected. (mock result)",
        ),
        FindingIn(
            name="Periapical Lesion",
            confidence=87,
            description="Possible periapical lesion detected. (mock result)",
        ),
    ]


def ai_runs_in_background() -> bool:
    return True
