"""Thin HTTP client for the StudyPath FastAPI backend."""
from __future__ import annotations

import os
from typing import Any

import requests

DEFAULT_API = os.environ.get("STUDYPATH_API_URL", "http://localhost:8000")


class ApiError(Exception):
    def __init__(self, message: str, status: int | None = None):
        super().__init__(message)
        self.message = message
        self.status = status


class Api:
    """Stateless wrapper — the bearer token is held in Streamlit session state."""

    def __init__(self, base_url: str | None = None, token: str | None = None, timeout: float = 90.0):
        self.base_url = (base_url or DEFAULT_API).rstrip("/")
        self.token = token
        self.timeout = timeout

    # ------------------------------------------------------------------ plumbing
    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.token}"} if self.token else {}

    def _request(self, method: str, path: str, **kwargs: Any) -> Any:
        url = f"{self.base_url}{path}"
        try:
            timeout = kwargs.pop("timeout", self.timeout)
            resp = requests.request(method, url, headers=self._headers(), timeout=timeout, **kwargs)
        except requests.RequestException as exc:
            raise ApiError(f"Cannot reach the StudyPath API at {self.base_url}. "
                           "Is the FastAPI server running?") from exc
        if resp.status_code >= 400:
            detail = resp.text
            try:
                body = resp.json()
                detail = body.get("detail") or body.get("message") or detail
                if isinstance(detail, list) and detail:
                    detail = detail[0].get("msg", str(detail[0]))
            except Exception:  # noqa: BLE001
                pass
            raise ApiError(str(detail), resp.status_code)
        if resp.status_code == 204 or not resp.content:
            return None
        return resp.json()

    # ------------------------------------------------------------------ auth
    def register(self, full_name: str, email: str, password: str) -> dict[str, Any]:
        return self._request("POST", "/api/auth/register",
                             json={"full_name": full_name, "email": email, "password": password})

    def login(self, email: str, password: str) -> dict[str, Any]:
        return self._request("POST", "/api/auth/login", json={"email": email, "password": password})

    def me(self) -> dict[str, Any]:
        return self._request("GET", "/api/auth/me")

    def account(self) -> dict[str, Any]:
        """Account + saved profile + preferences + completion in one call."""
        return self._request("GET", "/api/auth/account")

    def update_account(self, payload: dict[str, Any]) -> dict[str, Any]:
        return self._request("PATCH", "/api/auth/me", json=payload)

    def change_password(self, current_password: str, new_password: str) -> None:
        self._request("POST", "/api/auth/password",
                      json={"current_password": current_password, "new_password": new_password})

    # ------------------------------------------------------------------ profile
    def get_profile(self) -> dict[str, Any]:
        return self._request("GET", "/api/profile")

    def put_profile(self, payload: dict[str, Any]) -> dict[str, Any]:
        return self._request("PUT", "/api/profile", json=payload)

    def put_preferences(self, payload: dict[str, Any]) -> dict[str, Any]:
        return self._request("PUT", "/api/profile/preferences", json=payload)

    # ------------------------------------------------------------------ catalog
    def catalog_meta(self) -> dict[str, Any]:
        return self._request("GET", "/api/catalog/meta")

    def catalog_programs(self, **params: Any) -> dict[str, Any]:
        clean = {k: v for k, v in params.items() if v not in (None, "", [])}
        return self._request("GET", "/api/catalog/programs", params=clean)

    def program_detail(self, program_id: str) -> dict[str, Any]:
        return self._request("GET", f"/api/catalog/programs/{program_id}")

    # ------------------------------------------------------------------ research
        # ------------------------------------------------------------------ research
    def search(self, payload: dict[str, Any]) -> dict[str, Any]:
        return self._request("POST", "/api/research/search", timeout=600, json=payload)

    def latest_run(self) -> dict[str, Any]:
        return self._request("GET", "/api/research/runs/latest")

    def eligibility(self, program_id: str) -> dict[str, Any]:
        return self._request("GET", f"/api/recommendations/eligibility/{program_id}")

    # ------------------------------------------------------------------ saved
    def save(self, program_id: str, recommendation_id: str | None = None) -> dict[str, Any]:
        params = {"recommendation_id": recommendation_id} if recommendation_id else None
        return self._request("POST", f"/api/saved/{program_id}", params=params)

    def unsave(self, program_id: str) -> dict[str, Any]:
        return self._request("DELETE", f"/api/saved/{program_id}")

    def exclude(self, program_id: str, reason: str | None = None) -> dict[str, Any]:
        params = {"reason": reason} if reason else None
        return self._request("POST", f"/api/excluded/{program_id}", params=params)

    def saved(self) -> dict[str, Any]:
        return self._request("GET", "/api/saved")

    # ------------------------------------------------------------------ applications
    def applications(self) -> dict[str, Any]:
        return self._request("GET", "/api/applications")

    def create_application(self, program_id: str, intake: str | None = None) -> dict[str, Any]:
        return self._request("POST", "/api/applications",
                             json={"program_id": program_id, "intake": intake})

    def application_detail(self, application_id: str) -> dict[str, Any]:
        return self._request("GET", f"/api/applications/{application_id}")

    def generate_plan(self, application_id: str) -> dict[str, Any]:
        return self._request("POST", f"/api/applications/{application_id}/plan")

    def set_status(self, application_id: str, status: str, notes: str | None = None) -> dict[str, Any]:
        return self._request("PATCH", f"/api/applications/{application_id}/status",
                             json={"status": status, "notes": notes})

    def update_task(self, task_id: str, **changes: Any) -> dict[str, Any]:
        return self._request("PATCH", f"/api/tasks/{task_id}", json=changes)

    def update_checklist(self, item_id: str, status: str, note: str | None = None) -> dict[str, Any]:
        return self._request("PATCH", f"/api/checklist/{item_id}",
                             json={"status": status, "note": note})

    # ------------------------------------------------------------------ documents
    def documents(self) -> list[dict[str, Any]]:
        return self._request("GET", "/api/documents")

    def upload_document(self, filename: str, content: bytes, content_type: str | None = None,
                        declared_type: str | None = None) -> dict[str, Any]:
        return self._request("POST", "/api/documents",
                             files={"file": (filename, content, content_type or "application/octet-stream")},
                             data={"declared_type": declared_type} if declared_type else None)

    def delete_document(self, document_id: str) -> dict[str, Any]:
        return self._request("DELETE", f"/api/documents/{document_id}")

    def document_types(self) -> dict[str, Any]:
        return self._request("GET", "/api/documents/types")

    def cv_review(self, document_id: str) -> dict[str, Any]:
        return self._request("GET", "/api/cv/review", params={"document_id": document_id})

    # ------------------------------------------------------------------ SOP
    def sop_generate(self, payload: dict[str, Any]) -> dict[str, Any]:
        return self._request("POST", "/api/sop/generate", json=payload)

    def sop_drafts(self) -> list[dict[str, Any]]:
        return self._request("GET", "/api/sop/drafts")

    def sop_save(self, draft_id: str, content: str, approved: bool = False) -> dict[str, Any]:
        return self._request("PUT", f"/api/sop/drafts/{draft_id}",
                             json={"content": content, "approved": approved})

    # ------------------------------------------------------------------ dashboard
    def dashboard(self) -> dict[str, Any]:
        return self._request("GET", "/api/dashboard")

    def health(self) -> dict[str, Any]:
        return self._request("GET", "/health")

    # ------------------------------------------------------------------ discovery (Member 2)
    def discover(self, url: str, university_id: str | None = None, name: str | None = None,
                 country: str | None = None, extra_urls: list[str] | None = None) -> dict[str, Any]:
        return self._request("POST", "/api/discovery/discover", timeout=None,
                             json={"url": url, "university_id": university_id, "name": name,
                                   "country": country, "extra_urls": extra_urls or None})

    def save_discovered(self, record: dict[str, Any], university_name: str | None = None,
                        country: str | None = None) -> dict[str, Any]:
        return self._request("POST", "/api/discovery/save",
                             json={"record": record, "university_name": university_name,
                                   "country": country})
    def web_research(self, country: str, field: str, degree: str = "Master's",
                     max_pages: int = 3) -> dict[str, Any]:
        return self._request("POST", "/api/discovery/web-research", timeout=None,
                             json={"country": country, "field": field,
                                   "degree": degree, "max_pages": max_pages})
    def verify_program(self, program_id: str, note: str | None = None) -> dict[str, Any]:
        return self._request("POST", f"/api/discovery/verify/{program_id}", json={"note": note})