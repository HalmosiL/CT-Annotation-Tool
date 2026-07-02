from nicegui import app, ui

from api_client import ApiClient
from components.navbar import render_navbar
from components.job_card import render_job_card

STATUS_COLORS = {
    "open": "#9e9e9e",
    "assigned": "#2196f3",
    "in_progress": "#ff9800",
    "completed": "#4caf50",
    "under_review": "#9c27b0",
    "approved": "#009688",
    "returned": "#f44336",
}


@ui.page("/dashboard")
async def dashboard_page() -> None:
    token = app.storage.user.get("token")
    if not token:
        ui.navigate.to("/login")
        return

    role = app.storage.user.get("role", "")
    api = ApiClient(token=token)

    render_navbar()

    with ui.column().classes("w-full max-w-5xl mx-auto p-6 gap-6"):
        ui.label("Dashboard").classes("text-2xl font-bold text-gray-800")

        @ui.refreshable
        async def load_stats() -> None:
            try:
                jobs = await api.list_jobs()
                status_counts: dict[str, int] = {}
                for job in jobs:
                    s = job.get("status", "open")
                    status_counts[s] = status_counts.get(s, 0) + 1

                with ui.row().classes("w-full gap-4 flex-wrap"):
                    total_card = ui.card().classes("flex-1 min-w-32 p-4 bg-blue-50")
                    with total_card:
                        ui.label(str(len(jobs))).classes("text-3xl font-bold text-blue-700")
                        ui.label("Total Jobs").classes("text-sm text-gray-500")

                    for status, count in status_counts.items():
                        color = STATUS_COLORS.get(status, "#9e9e9e")
                        with ui.card().classes("flex-1 min-w-32 p-4"):
                            ui.label(str(count)).classes("text-3xl font-bold").style(f"color: {color}")
                            ui.label(status.replace("_", " ").title()).classes("text-sm text-gray-500")

                ui.separator()

                # Recent jobs
                ui.label("Recent Jobs").classes("text-lg font-semibold mt-2")
                recent = sorted(jobs, key=lambda j: j.get("created_at", ""), reverse=True)[:5]
                if not recent:
                    ui.label("No jobs found.").classes("text-gray-400")
                else:
                    with ui.column().classes("w-full gap-2"):
                        for job in recent:
                            render_job_card(
                                job,
                                on_click=lambda j=job: ui.navigate.to(f"/jobs/{j['id']}"),
                            )

                if role in ("admin", "project_manager"):
                    ui.separator()
                    try:
                        datasets = await api.list_datasets()
                        with ui.row().classes("items-center gap-2"):
                            ui.label("Datasets:").classes("font-semibold")
                            ui.label(str(len(datasets))).classes("text-xl font-bold text-green-700")
                    except Exception:
                        pass

            except Exception as e:
                ui.label(f"Error loading dashboard: {e}").classes("text-red-500")

        await load_stats()
