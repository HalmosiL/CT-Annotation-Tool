from nicegui import ui

STATUS_COLORS = {
    "open": "bg-gray-100 text-gray-700",
    "assigned": "bg-blue-100 text-blue-700",
    "in_progress": "bg-yellow-100 text-yellow-700",
    "completed": "bg-green-100 text-green-700",
    "under_review": "bg-purple-100 text-purple-700",
    "approved": "bg-teal-100 text-teal-700",
    "returned": "bg-red-100 text-red-700",
}


def render_job_card(job: dict, on_click=None) -> None:
    """Render a single job card."""
    status = job.get("status", "open")
    color_cls = STATUS_COLORS.get(status, "bg-gray-100 text-gray-700")

    with ui.card().classes("w-full cursor-pointer hover:shadow-md transition-shadow"):
        if on_click:
            ui.on("click", on_click)
        with ui.row().classes("w-full items-start justify-between"):
            with ui.column().classes("gap-1"):
                ui.label(job.get("name", "Unnamed Job")).classes("font-semibold text-base")
                if job.get("description"):
                    ui.label(job["description"]).classes("text-sm text-gray-500")
            ui.badge(status.replace("_", " ").title()).classes(
                f"text-xs px-2 py-1 rounded-full font-medium {color_cls}"
            )

        with ui.row().classes("text-xs text-gray-400 gap-4 mt-1"):
            ui.label(f"ID: {job.get('id', '?')}")
            if job.get("assignee_id"):
                ui.label(f"Assignee: {job['assignee_id']}")
            created_at = job.get("created_at", "")
            if created_at:
                ui.label(f"Created: {created_at[:10]}")
