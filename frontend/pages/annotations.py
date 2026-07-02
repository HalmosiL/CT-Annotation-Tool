from nicegui import app, ui

from api_client import ApiClient
from components.navbar import render_navbar

REVIEW_STATUS_COLORS = {
    "annotated": "bg-blue-100 text-blue-700",
    "accepted": "bg-teal-100 text-teal-700",
    "returned": "bg-red-100 text-red-700",
}


@ui.page("/annotations")
async def annotations_page() -> None:
    token = app.storage.user.get("token")
    if not token:
        ui.navigate.to("/login")
        return

    role = app.storage.user.get("role", "")
    api = ApiClient(token=token)
    render_navbar()

    with ui.column().classes("w-full max-w-5xl mx-auto p-6 gap-4"):
        ui.label("Annotations").classes("text-2xl font-bold text-gray-800")

        @ui.refreshable
        async def load_annotations() -> None:
            try:
                annotations = await api.list_annotations()
                if not annotations:
                    ui.label("No annotations found.").classes("text-gray-400")
                    return

                with ui.column().classes("w-full gap-2"):
                    for ann in sorted(
                        annotations, key=lambda a: a.get("created_at", ""), reverse=True
                    ):
                        with ui.card().classes("w-full p-4"):
                            with ui.row().classes("w-full items-center justify-between"):
                                with ui.column().classes("gap-1"):
                                    ui.label(
                                        f"Annotation #{ann['id']} — Job #{ann['job_id']}"
                                    ).classes("font-semibold")
                                    with ui.row().classes("gap-2 items-center"):
                                        rs = ann.get("review_status", "annotated")
                                        color = REVIEW_STATUS_COLORS.get(
                                            rs, "bg-gray-100 text-gray-700"
                                        )
                                        ui.badge(rs.title()).classes(
                                            f"text-xs px-2 py-0.5 rounded-full {color}"
                                        )
                                        ui.label(
                                            f"v{ann['version']} · {ann['created_at'][:10]}"
                                        ).classes("text-xs text-gray-400")

                                with ui.row().classes("gap-2"):
                                    ui.button(
                                        "Open Viewer",
                                        on_click=lambda a=ann: ui.navigate.to(
                                            f"/viewer/{a['id']}"
                                        ),
                                    ).classes("bg-blue-600 text-white text-sm")

                                    if role in ("reviewer", "admin", "project_manager"):
                                        if rs != "accepted":
                                            async def accept(a=ann) -> None:
                                                try:
                                                    await api.update_annotation_review_status(
                                                        a["id"], "accepted"
                                                    )
                                                    load_annotations.refresh()
                                                except Exception as e:
                                                    ui.notify(str(e), color="negative")

                                            ui.button("Accept", on_click=accept).classes(
                                                "bg-teal-600 text-white text-sm"
                                            )

                                        if rs != "returned":
                                            async def return_ann(a=ann) -> None:
                                                try:
                                                    await api.update_annotation_review_status(
                                                        a["id"], "returned"
                                                    )
                                                    load_annotations.refresh()
                                                except Exception as e:
                                                    ui.notify(str(e), color="negative")

                                            ui.button("Return", on_click=return_ann).classes(
                                                "bg-red-600 text-white text-sm"
                                            )

            except Exception as e:
                ui.label(f"Error loading annotations: {e}").classes("text-red-500")

        await load_annotations()
