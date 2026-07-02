import httpx
import os
from typing import Any

BACKEND_URL = os.environ.get("BACKEND_URL", "http://localhost:8080")


class ApiClient:
    def __init__(self, token: str | None = None) -> None:
        self.token = token
        self.base_url = BACKEND_URL

    def _headers(self) -> dict[str, str]:
        headers: dict[str, str] = {"Content-Type": "application/json"}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        return headers

    async def _get(self, path: str, params: dict | None = None) -> Any:
        async with httpx.AsyncClient(timeout=30.0) as client:
            r = await client.get(f"{self.base_url}{path}", headers=self._headers(), params=params)
            r.raise_for_status()
            return r.json()

    async def _post(self, path: str, json: Any = None, data: Any = None, files: Any = None) -> Any:
        async with httpx.AsyncClient(timeout=60.0) as client:
            if files is not None:
                headers = {}
                if self.token:
                    headers["Authorization"] = f"Bearer {self.token}"
                r = await client.post(
                    f"{self.base_url}{path}", headers=headers, data=data, files=files
                )
            else:
                r = await client.post(
                    f"{self.base_url}{path}", headers=self._headers(), json=json
                )
            r.raise_for_status()
            return r.json()

    async def _patch(self, path: str, json: Any = None) -> Any:
        async with httpx.AsyncClient(timeout=30.0) as client:
            r = await client.patch(
                f"{self.base_url}{path}", headers=self._headers(), json=json
            )
            r.raise_for_status()
            return r.json()

    async def _delete(self, path: str) -> None:
        async with httpx.AsyncClient(timeout=30.0) as client:
            r = await client.delete(f"{self.base_url}{path}", headers=self._headers())
            r.raise_for_status()

    # ── Auth ──────────────────────────────────────────────────────────────────

    async def login(self, username: str, password: str) -> dict:
        return await self._post("/api/auth/login", json={"username": username, "password": password})

    async def get_me(self) -> dict:
        return await self._get("/api/auth/me")

    # ── Users ─────────────────────────────────────────────────────────────────

    async def list_users(self) -> list[dict]:
        return await self._get("/api/users/")

    async def create_user(self, payload: dict) -> dict:
        return await self._post("/api/users/", json=payload)

    async def get_user(self, user_id: int) -> dict:
        return await self._get(f"/api/users/{user_id}")

    async def update_user(self, user_id: int, payload: dict) -> dict:
        return await self._patch(f"/api/users/{user_id}", json=payload)

    async def delete_user(self, user_id: int) -> None:
        await self._delete(f"/api/users/{user_id}")

    # ── Studies ───────────────────────────────────────────────────────────────

    async def list_studies(self) -> list[dict]:
        return await self._get("/api/studies/")

    async def get_study(self, study_id: int) -> dict:
        return await self._get(f"/api/studies/{study_id}")

    async def create_study(self, payload: dict) -> dict:
        return await self._post("/api/studies/", json=payload)

    async def update_study(self, study_id: int, payload: dict) -> dict:
        return await self._patch(f"/api/studies/{study_id}", json=payload)

    async def delete_study(self, study_id: int) -> None:
        await self._delete(f"/api/studies/{study_id}")

    async def create_series(self, study_id: int, payload: dict) -> dict:
        return await self._post(f"/api/studies/{study_id}/series", json=payload)

    # ── Series ────────────────────────────────────────────────────────────────

    async def get_series(self, series_id: int) -> dict:
        return await self._get(f"/api/series/{series_id}")

    async def update_series(self, series_id: int, payload: dict) -> dict:
        return await self._patch(f"/api/series/{series_id}", json=payload)

    async def delete_series(self, series_id: int) -> None:
        await self._delete(f"/api/series/{series_id}")

    async def list_ct_files(self, series_id: int) -> list[dict]:
        return await self._get(f"/api/series/{series_id}/files")

    async def upload_ct_file(self, series_id: int, filename: str, content: bytes) -> dict:
        return await self._post(
            f"/api/series/{series_id}/files",
            files={"file": (filename, content, "application/octet-stream")},
        )

    async def delete_ct_file(self, series_id: int, file_id: int) -> None:
        await self._delete(f"/api/series/{series_id}/files/{file_id}")

    # ── Jobs ──────────────────────────────────────────────────────────────────

    async def list_jobs(self) -> list[dict]:
        return await self._get("/api/jobs/")

    async def get_job(self, job_id: int) -> dict:
        return await self._get(f"/api/jobs/{job_id}")

    async def create_job(self, payload: dict) -> dict:
        return await self._post("/api/jobs/", json=payload)

    async def assign_job(self, job_id: int, assignee_id: int) -> dict:
        return await self._post(f"/api/jobs/{job_id}/assign", json={"assignee_id": assignee_id})

    async def update_job_status(self, job_id: int, new_status: str) -> dict:
        return await self._patch(f"/api/jobs/{job_id}/status", json={"status": new_status})

    async def delete_job(self, job_id: int) -> None:
        await self._delete(f"/api/jobs/{job_id}")

    async def update_job_config(
        self, job_id: int, layer_preset: list | None, annotation_form: list | None
    ) -> dict:
        return await self._patch(
            f"/api/jobs/{job_id}/config",
            json={"layer_preset": layer_preset, "annotation_form": annotation_form},
        )

    # ── Annotations ───────────────────────────────────────────────────────────

    async def list_annotations(self, job_id: int | None = None) -> list[dict]:
        params = {"job_id": job_id} if job_id is not None else None
        return await self._get("/api/annotations/", params=params)

    async def get_annotation(self, annotation_id: int) -> dict:
        return await self._get(f"/api/annotations/{annotation_id}")

    async def create_annotation(self, job_id: int, ct_file_id: int) -> dict:
        return await self._post("/api/annotations/", json={"job_id": job_id, "ct_file_id": ct_file_id})

    async def save_annotation_label(
        self, annotation_id: int, shape: list[int], layers: list[dict]
    ) -> dict:
        return await self._post(
            f"/api/annotations/{annotation_id}/save-label",
            json={"shape": shape, "layers": layers},
        )

    async def save_form_response(self, annotation_id: int, responses: dict) -> dict:
        return await self._patch(
            f"/api/annotations/{annotation_id}/form-response",
            json={"responses": responses},
        )

    async def update_annotation_review_status(
        self, annotation_id: int, review_status: str
    ) -> dict:
        return await self._patch(
            f"/api/annotations/{annotation_id}/review-status",
            json={"review_status": review_status},
        )
