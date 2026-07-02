from nicegui import app, ui

from api_client import ApiClient
from components.navbar import render_navbar
from components.job_card import render_job_card


@ui.page("/jobs")
async def jobs_page() -> None:
    token = app.storage.user.get("token")
    if not token:
        ui.navigate.to("/login")
        return

    role = app.storage.user.get("role", "")
    api = ApiClient(token=token)
    render_navbar()

    with ui.column().classes("w-full max-w-5xl mx-auto p-6 gap-4"):
        with ui.row().classes("w-full items-center justify-between"):
            ui.label("Jobs").classes("text-2xl font-bold text-gray-800")
            if role in ("admin", "project_manager"):
                ui.button(
                    "+ New Job",
                    on_click=lambda: ui.navigate.to("/studies"),
                ).classes("bg-blue-700 text-white").tooltip(
                    "Browse Studies → Series → CT file to create a job"
                )

        @ui.refreshable
        async def load_jobs() -> None:
            try:
                jobs = await api.list_jobs()
                if not jobs:
                    with ui.column().classes("items-center gap-3 py-12 text-gray-400"):
                        ui.label("No jobs found.")
                        if role in ("admin", "project_manager"):
                            ui.link("Go to Studies to create jobs", "/studies").classes(
                                "text-blue-600 hover:underline"
                            )
                    return
                with ui.column().classes("w-full gap-2"):
                    for job in sorted(jobs, key=lambda j: j.get("created_at", ""), reverse=True):
                        render_job_card(
                            job,
                            on_click=lambda j=job: ui.navigate.to(f"/jobs/{j['id']}"),
                        )
            except Exception as e:
                ui.label(f"Error: {e}").classes("text-red-500")

        await load_jobs()
