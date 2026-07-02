from nicegui import app, ui

from api_client import ApiClient
from components.navbar import render_navbar

STATUS_COLORS = {
    "open": "bg-gray-100 text-gray-700",
    "assigned": "bg-blue-100 text-blue-700",
    "in_progress": "bg-yellow-100 text-yellow-700",
    "completed": "bg-green-100 text-green-700",
    "under_review": "bg-purple-100 text-purple-700",
    "approved": "bg-teal-100 text-teal-700",
    "returned": "bg-red-100 text-red-700",
}


@ui.page("/jobs/{job_id}")
async def job_detail_page(job_id: int) -> None:
    token = app.storage.user.get("token")
    if not token:
        ui.navigate.to("/login")
        return

    role = app.storage.user.get("role", "")
    user_id = app.storage.user.get("user_id")
    api = ApiClient(token=token)
    render_navbar()

    with ui.column().classes("w-full max-w-5xl mx-auto p-6 gap-4"):
        try:
            job = await api.get_job(job_id)
        except Exception as e:
            ui.label(f"Error loading job: {e}").classes("text-red-500")
            return

        # Header
        with ui.row().classes("items-center gap-4"):
            ui.button(icon="arrow_back", on_click=lambda: ui.navigate.to("/jobs")).props("flat")
            ui.label(job["name"]).classes("text-2xl font-bold text-gray-800")
            status = job.get("status", "open")
            color_cls = STATUS_COLORS.get(status, "bg-gray-100 text-gray-700")
            ui.badge(status.replace("_", " ").title()).classes(
                f"text-sm px-3 py-1 rounded-full font-medium {color_cls}"
            )

        if job.get("description"):
            ui.label(job["description"]).classes("text-gray-500")

        # Actions
        with ui.row().classes("gap-2 flex-wrap"):
            # Assign job
            if role in ("admin", "project_manager") and status == "open":
                async def open_assign_dialog() -> None:
                    try:
                        users = await api.list_users()
                        annotators = [u for u in users if u["role"] in ("annotator", "admin") and u["is_active"]]
                        assignee_select.options = {u["id"]: u["username"] for u in annotators}
                        assignee_select.value = None
                        assignee_select.update()
                    except Exception:
                        pass
                    assign_err.text = ""
                    assign_dialog.open()

                ui.button("Assign", on_click=open_assign_dialog).classes("bg-blue-700 text-white")

            # Status transitions
            if role in ("annotator", "admin") and status == "in_progress":
                async def mark_completed() -> None:
                    try:
                        await api.update_job_status(job_id, "completed")
                        ui.navigate.to(f"/jobs/{job_id}")
                    except Exception as e:
                        ui.notify(str(e), color="negative")
                ui.button("Mark Completed", on_click=mark_completed).classes("bg-green-600 text-white")

            if role in ("annotator", "admin") and status == "completed":
                async def submit_for_review() -> None:
                    try:
                        await api.update_job_status(job_id, "under_review")
                        ui.navigate.to(f"/jobs/{job_id}")
                    except Exception as e:
                        ui.notify(str(e), color="negative")
                ui.button("Submit for Review", on_click=submit_for_review).classes("bg-purple-600 text-white")

            if role in ("reviewer", "admin", "project_manager") and status == "under_review":
                async def approve_job() -> None:
                    try:
                        await api.update_job_status(job_id, "approved")
                        ui.navigate.to(f"/jobs/{job_id}")
                    except Exception as e:
                        ui.notify(str(e), color="negative")

                async def return_job() -> None:
                    try:
                        await api.update_job_status(job_id, "returned")
                        ui.navigate.to(f"/jobs/{job_id}")
                    except Exception as e:
                        ui.notify(str(e), color="negative")

                ui.button("Approve", on_click=approve_job).classes("bg-teal-600 text-white")
                ui.button("Return", on_click=return_job).classes("bg-red-600 text-white")

            if role in ("annotator", "admin") and status == "returned":
                async def resume_work() -> None:
                    try:
                        await api.update_job_status(job_id, "in_progress")
                        ui.navigate.to(f"/jobs/{job_id}")
                    except Exception as e:
                        ui.notify(str(e), color="negative")
                ui.button("Resume Work", on_click=resume_work).classes("bg-yellow-600 text-white")

            if role == "admin":
                async def delete_job() -> None:
                    try:
                        await api.delete_job(job_id)
                        ui.navigate.to("/jobs")
                    except Exception as e:
                        ui.notify(str(e), color="negative")
                ui.button("Delete Job", on_click=delete_job).classes("bg-red-600 text-white")

        # Assign dialog
        with ui.dialog() as assign_dialog, ui.card().classes("w-96 p-6"):
            ui.label("Assign Job").classes("text-lg font-bold mb-4")
            assignee_select = ui.select(
                options={},
                label="Select annotator…",
                with_input=True,
            ).classes("w-full")
            assign_err = ui.label("").classes("text-red-500 text-sm")

            async def do_assign() -> None:
                assign_err.text = ""
                if not assignee_select.value:
                    assign_err.text = "Válassz annotátort."
                    return
                try:
                    await api.assign_job(job_id, assignee_select.value)
                    assign_dialog.close()
                    ui.navigate.to(f"/jobs/{job_id}")
                except Exception as e:
                    assign_err.text = str(e)

            with ui.row().classes("justify-end gap-2 mt-4"):
                ui.button("Cancel", on_click=assign_dialog.close).classes("text-gray-600")
                ui.button("Assign", on_click=do_assign).classes("bg-blue-700 text-white")

        # ── Job Configuration (admin / PM only) ──────────────────────────────
        if role in ("admin", "project_manager"):
            ui.separator()
            with ui.expansion("Job Configuration", icon="settings").classes("w-full"):
                await _render_job_config(api, job_id, job)

        ui.separator()

        ct_files = job.get("ct_files", [])
        annotations = job.get("annotations", [])

        REVIEW_STYLE = {
            "annotated": "#1e88e5",
            "accepted":  "#43a047",
            "returned":  "#e53935",
        }
        REVIEW_LABEL = {
            "annotated": "Annotált",
            "accepted":  "Elfogadva",
            "returned":  "Visszaküldve",
        }

        can_annotate = role in ("annotator", "admin") and status in (
            "assigned", "in_progress", "returned"
        )

        # Group annotations by ct_file_id
        anns_by_ct: dict = {}
        for ann in annotations:
            fid = ann.get("ct_file_id")
            anns_by_ct.setdefault(fid, []).append(ann)

        ui.label(f"CT Images ({len(ct_files)})").classes("text-lg font-semibold")

        if not ct_files:
            ui.label("No CT files linked.").classes("text-gray-400")
        else:
            with ui.column().classes("w-full gap-2"):
                for ct in ct_files:
                    ct_anns = anns_by_ct.get(ct["id"], [])
                    latest = ct_anns[-1] if ct_anns else None

                    with ui.card().classes("w-full p-4"):
                        with ui.row().classes("w-full items-center justify-between flex-wrap gap-2"):
                            with ui.row().classes("items-center gap-3 flex-wrap"):
                                ui.label(ct["original_filename"]).classes("font-medium")
                                if latest:
                                    rs = latest["review_status"]
                                    bg = REVIEW_STYLE.get(rs, "#757575")
                                    badge_label = REVIEW_LABEL.get(rs, rs.title())
                                    ui.html(
                                        f'<span style="background:{bg} !important;color:#fff !important;'
                                        f'font-size:11px;font-weight:600;padding:3px 10px;'
                                        f'border-radius:12px;white-space:nowrap;display:inline-block">'
                                        f'{badge_label}</span>'
                                    )
                                else:
                                    ui.html(
                                        '<span style="background:#9e9e9e !important;color:#fff !important;'
                                        'font-size:11px;font-weight:600;padding:3px 10px;'
                                        'border-radius:12px;white-space:nowrap;display:inline-block">'
                                        'Nincs annotálva</span>'
                                    )

                            with ui.row().classes("gap-2"):
                                if latest:
                                    ui.button(
                                        "Open",
                                        on_click=lambda a=latest: ui.navigate.to(f"/viewer/{a['id']}"),
                                    ).props("flat dense").classes("text-blue-700")
                                if can_annotate:
                                    async def do_annotate(ct_id=ct["id"]) -> None:
                                        try:
                                            ann = await api.create_annotation(job_id, ct_id)
                                            ui.navigate.to(f"/viewer/{ann['id']}")
                                        except Exception as ex:
                                            ui.notify(str(ex), color="negative")
                                    ui.button(
                                        "Annotate",
                                        on_click=do_annotate,
                                    ).classes("bg-blue-700 text-white text-sm")

                        # Annotation history per CT file
                        if ct_anns:
                            with ui.column().classes("w-full gap-1 mt-2 pt-2 border-t border-gray-100"):
                                for ann in reversed(ct_anns):
                                    rs = ann.get("review_status", "annotated")
                                    bg = REVIEW_STYLE.get(rs, "#757575")
                                    badge_label = REVIEW_LABEL.get(rs, rs.title())
                                    with ui.row().classes("items-center gap-2"):
                                        ui.label(f"v{ann['version']}").classes("text-gray-400 text-xs w-6")
                                        ui.html(
                                            f'<span style="background:{bg} !important;color:#fff !important;'
                                            f'font-size:10px;font-weight:600;padding:2px 7px;'
                                            f'border-radius:9px;white-space:nowrap;display:inline-block">'
                                            f'{badge_label}</span>'
                                        )
                                        ui.button(
                                            "Open",
                                            on_click=lambda a=ann: ui.navigate.to(f"/viewer/{a['id']}"),
                                        ).props("flat dense").classes("text-blue-700 text-xs")


import uuid  # noqa: E402  (module-level import moved here to avoid circular issues)

DEFAULT_LAYER_COLORS = ["#ff4444", "#4499ff", "#44dd88", "#ffcc44", "#ff88cc", "#bb88ff"]


async def _render_job_config(api, job_id: int, job: dict) -> None:
    """Render the layer-preset + annotation-form editors for a job."""
    import copy

    # ── Working copies (mutated by the UI, saved on button click) ───────────
    layer_state: dict = {
        "layers": copy.deepcopy(job.get("layer_preset") or [
            {"id": "nodule", "name": "Nodule", "color": "#ff4444"},
            {"id": "lung",   "name": "Lung",   "color": "#4499ff"},
            {"id": "vessel", "name": "Vessel", "color": "#44dd88"},
            {"id": "airway", "name": "Airway", "color": "#ffcc44"},
            {"id": "pleura", "name": "Pleura", "color": "#ff88cc"},
            {"id": "other",  "name": "Other",  "color": "#bb88ff"},
        ])
    }
    form_state: dict = {
        "fields": copy.deepcopy(job.get("annotation_form") or [])
    }

    with ui.tabs().classes("w-full") as tabs:
        tab_layers = ui.tab("Layer Preset")
        tab_form = ui.tab("Annotation Form")

    with ui.tab_panels(tabs, value=tab_layers).classes("w-full"):

        # ── Layer Preset tab ─────────────────────────────────────────────────
        with ui.tab_panel(tab_layers):
            layer_feedback = ui.label("").classes("text-sm text-green-600")

            @ui.refreshable
            def render_layers() -> None:
                with ui.column().classes("w-full gap-2"):
                    for i, layer in enumerate(layer_state["layers"]):
                        with ui.row().classes("items-center gap-2 w-full"):
                            color_inp = ui.color_input(value=layer["color"]).classes("w-16").props("dense")
                            color_inp.on_value_change(lambda e, idx=i: layer_state["layers"].__setitem__(idx, {**layer_state["layers"][idx], "color": e.value}))

                            name_inp = ui.input(value=layer["name"]).classes("flex-1").props("dense")
                            name_inp.on_value_change(lambda e, idx=i: layer_state["layers"].__setitem__(idx, {**layer_state["layers"][idx], "name": e.value}))

                            def del_layer(idx=i) -> None:
                                layer_state["layers"].pop(idx)
                                render_layers.refresh()

                            ui.button(icon="delete", on_click=del_layer).props("flat dense").classes("text-red-400")

            render_layers()

            def add_layer() -> None:
                color = DEFAULT_LAYER_COLORS[len(layer_state["layers"]) % len(DEFAULT_LAYER_COLORS)]
                layer_state["layers"].append({"id": f"layer_{uuid.uuid4().hex[:6]}", "name": "New layer", "color": color})
                render_layers.refresh()

            async def save_layers() -> None:
                layer_feedback.text = ""
                # Sync names/colors from current inputs — already done via on_value_change
                try:
                    await api.update_job_config(job_id, layer_state["layers"], None)
                    layer_feedback.text = "Saved!"
                except Exception as ex:
                    layer_feedback.text = f"Error: {ex}"

            with ui.row().classes("gap-2 mt-2"):
                ui.button("+ Add Layer", on_click=add_layer).props("flat dense").classes("text-blue-700")
                ui.button("Save Layer Preset", on_click=save_layers).classes("bg-blue-700 text-white")
            layer_feedback

        # ── Annotation Form tab ──────────────────────────────────────────────
        with ui.tab_panel(tab_form):
            form_feedback = ui.label("").classes("text-sm text-green-600")

            FIELD_TYPES = ["text", "number", "select", "checkbox"]

            @ui.refreshable
            def render_form_fields() -> None:
                if not form_state["fields"]:
                    ui.label("No fields yet. Add one below.").classes("text-gray-400 text-sm")
                    return
                with ui.column().classes("w-full gap-3"):
                    for i, field in enumerate(form_state["fields"]):
                        with ui.card().classes("w-full p-3"):
                            with ui.row().classes("items-center gap-2 w-full"):
                                lbl_inp = ui.input("Label", value=field.get("label", "")).classes("flex-1").props("dense")
                                lbl_inp.on_value_change(lambda e, idx=i: form_state["fields"].__setitem__(idx, {**form_state["fields"][idx], "label": e.value}))

                                type_sel = ui.select(FIELD_TYPES, value=field.get("type", "text"), label="Type").classes("w-28").props("dense")
                                type_sel.on_value_change(lambda e, idx=i: form_state["fields"].__setitem__(idx, {**form_state["fields"][idx], "type": e.value}))

                                def del_field(idx=i) -> None:
                                    form_state["fields"].pop(idx)
                                    render_form_fields.refresh()

                                ui.button(icon="delete", on_click=del_field).props("flat dense").classes("text-red-400")

                            if field.get("type") == "select":
                                opts_str = ", ".join(field.get("options", []))
                                opts_inp = ui.input("Options (comma-separated)", value=opts_str).classes("w-full mt-1").props("dense")

                                def on_opts(e, idx=i) -> None:
                                    opts = [o.strip() for o in e.value.split(",") if o.strip()]
                                    form_state["fields"][idx] = {**form_state["fields"][idx], "options": opts}

                                opts_inp.on_value_change(on_opts)

            render_form_fields()

            def add_field() -> None:
                form_state["fields"].append({
                    "id": f"field_{uuid.uuid4().hex[:6]}",
                    "label": "New field",
                    "type": "text",
                })
                render_form_fields.refresh()

            async def save_form() -> None:
                form_feedback.text = ""
                try:
                    await api.update_job_config(job_id, None, form_state["fields"])
                    form_feedback.text = "Saved!"
                except Exception as ex:
                    form_feedback.text = f"Error: {ex}"

            with ui.row().classes("gap-2 mt-2"):
                ui.button("+ Add Field", on_click=add_field).props("flat dense").classes("text-blue-700")
                ui.button("Save Form", on_click=save_form).classes("bg-blue-700 text-white")
            form_feedback
