from nicegui import app, ui

from api_client import ApiClient
from components.navbar import render_navbar


@ui.page("/studies")
async def studies_page() -> None:
    token = app.storage.user.get("token")
    if not token:
        ui.navigate.to("/login")
        return

    role = app.storage.user.get("role", "")
    api = ApiClient(token=token)
    render_navbar()

    with ui.column().classes("w-full max-w-5xl mx-auto p-6 gap-4"):
        with ui.row().classes("w-full items-center justify-between"):
            ui.label("Studies").classes("text-2xl font-bold text-gray-800")
            if role in ("admin", "project_manager"):
                ui.button("+ New Study", on_click=lambda: create_dialog.open()).classes(
                    "bg-blue-700 text-white"
                )

        # Create study dialog
        with ui.dialog() as create_dialog, ui.card().classes("w-[480px] p-6"):
            ui.label("Create Study").classes("text-lg font-bold mb-4")
            desc_input = ui.input("Description").classes("w-full")
            with ui.row().classes("w-full gap-3"):
                modality_input = ui.select(
                    options=["CT", "MRI", "PET", "X-Ray", "Ultrasound"],
                    value="CT",
                    label="Modality",
                ).classes("flex-1")
                date_input = ui.input("Study Date (YYYY-MM-DD)").classes("flex-1")
            patient_input = ui.input("Patient ID (optional)").classes("w-full")
            create_err = ui.label("").classes("text-red-500 text-sm")

            async def do_create() -> None:
                create_err.text = ""
                try:
                    await api.create_study({
                        "description": desc_input.value.strip() or None,
                        "modality": modality_input.value,
                        "study_date": date_input.value.strip() or None,
                        "patient_id": patient_input.value.strip() or None,
                    })
                    create_dialog.close()
                    desc_input.value = ""
                    date_input.value = ""
                    patient_input.value = ""
                    load_studies.refresh()
                except Exception as e:
                    create_err.text = str(e)

            with ui.row().classes("w-full justify-end gap-2 mt-4"):
                ui.button("Cancel", on_click=create_dialog.close).classes("text-gray-600")
                ui.button("Create", on_click=do_create).classes("bg-blue-700 text-white")

        @ui.refreshable
        async def load_studies() -> None:
            try:
                studies = await api.list_studies()
                if not studies:
                    ui.label("No studies yet.").classes("text-gray-400")
                    return
                with ui.column().classes("w-full gap-3"):
                    for s in studies:
                        with ui.card().classes("w-full p-4"):
                            with ui.row().classes("w-full items-center justify-between"):
                                with ui.column().classes("gap-1"):
                                    with ui.row().classes("items-center gap-2"):
                                        ui.link(
                                            s.get("description") or f"Study #{s['id']}",
                                            f"/studies/{s['id']}",
                                        ).classes("font-semibold text-blue-700 hover:underline text-base")
                                        ui.html(
                                            f'<span style="background:#1565c0;color:#fff;font-size:11px;'
                                            f'font-weight:600;padding:2px 8px;border-radius:10px">'
                                            f'{s["modality"]}</span>'
                                        )
                                    meta = []
                                    if s.get("patient_id"):
                                        meta.append(f"Patient: {s['patient_id']}")
                                    if s.get("study_date"):
                                        meta.append(s["study_date"])
                                    meta.append(f"Added: {s['created_at'][:10]}")
                                    ui.label(" · ".join(meta)).classes("text-xs text-gray-400")

                                with ui.row().classes("gap-2 items-center"):
                                    if role == "admin":
                                        async def confirm_delete(st=s) -> None:
                                            with ui.dialog() as dlg, ui.card().classes("p-6"):
                                                ui.label(f"Delete study '{st.get('description') or st['id']}'?").classes("font-semibold")
                                                ui.label("Törli az összes series-t és CT fájlt is.").classes("text-sm text-gray-500")
                                                with ui.row().classes("justify-end gap-2 mt-4"):
                                                    ui.button("Cancel", on_click=dlg.close).classes("text-gray-600")
                                                    async def do_del(s_id=st["id"]) -> None:
                                                        try:
                                                            await api.delete_study(s_id)
                                                            dlg.close()
                                                            load_studies.refresh()
                                                        except Exception as ex:
                                                            ui.notify(str(ex), color="negative")
                                                    ui.button("Delete", on_click=do_del).classes("bg-red-600 text-white")
                                            dlg.open()
                                        ui.button(icon="delete", on_click=confirm_delete).props("flat dense").classes("text-red-500")
            except Exception as e:
                ui.label(f"Error: {e}").classes("text-red-500")

        await load_studies()


@ui.page("/studies/{study_id}")
async def study_detail_page(study_id: int) -> None:
    token = app.storage.user.get("token")
    if not token:
        ui.navigate.to("/login")
        return

    role = app.storage.user.get("role", "")
    api = ApiClient(token=token)
    render_navbar()

    with ui.column().classes("w-full max-w-5xl mx-auto p-6 gap-4"):
        try:
            study = await api.get_study(study_id)
        except Exception as e:
            ui.label(f"Error: {e}").classes("text-red-500")
            return

        with ui.row().classes("items-center gap-3"):
            ui.button(icon="arrow_back", on_click=lambda: ui.navigate.to("/studies")).props("flat")
            ui.label(study.get("description") or f"Study #{study['id']}").classes(
                "text-2xl font-bold text-gray-800"
            )
            ui.html(
                f'<span style="background:#1565c0;color:#fff;font-size:12px;'
                f'font-weight:600;padding:3px 10px;border-radius:10px">'
                f'{study["modality"]}</span>'
            )

        meta_parts = []
        if study.get("patient_id"):
            meta_parts.append(f"Patient ID: {study['patient_id']}")
        if study.get("study_date"):
            meta_parts.append(f"Date: {study['study_date']}")
        if meta_parts:
            ui.label(" · ".join(meta_parts)).classes("text-gray-500 text-sm")

        with ui.row().classes("w-full items-center justify-between mt-2"):
            ui.label("Series").classes("text-lg font-semibold")
            if role in ("admin", "project_manager"):
                ui.button("+ New Series", on_click=lambda: series_dialog.open()).classes(
                    "bg-blue-700 text-white"
                )

        # Create series dialog
        with ui.dialog() as series_dialog, ui.card().classes("w-[480px] p-6"):
            ui.label("Create Series").classes("text-lg font-bold mb-4")
            series_desc = ui.input("Description (pl. Axial 1mm)").classes("w-full")
            with ui.row().classes("w-full gap-3"):
                series_num = ui.number("Series number", value=None).classes("flex-1")
                body_part = ui.input("Body part (pl. chest)").classes("flex-1")
            series_err = ui.label("").classes("text-red-500 text-sm")

            async def do_create_series() -> None:
                series_err.text = ""
                try:
                    await api.create_series(study_id, {
                        "description": series_desc.value.strip() or None,
                        "series_number": int(series_num.value) if series_num.value else None,
                        "body_part": body_part.value.strip() or None,
                    })
                    series_dialog.close()
                    series_desc.value = ""
                    series_num.value = None
                    body_part.value = ""
                    load_series.refresh()
                except Exception as e:
                    series_err.text = str(e)

            with ui.row().classes("w-full justify-end gap-2 mt-4"):
                ui.button("Cancel", on_click=series_dialog.close).classes("text-gray-600")
                ui.button("Create", on_click=do_create_series).classes("bg-blue-700 text-white")

        @ui.refreshable
        async def load_series() -> None:
            series_list = study.get("series", [])
            if not series_list:
                ui.label("No series yet. Create one above.").classes("text-gray-400")
                return
            with ui.column().classes("w-full gap-2"):
                for s in series_list:
                    label = s.get("description") or f"Series #{s['id']}"
                    if s.get("series_number") is not None:
                        label = f"#{s['series_number']} — {label}"
                    sub = []
                    if s.get("body_part"):
                        sub.append(s["body_part"])
                    with ui.card().classes("w-full p-3"):
                        with ui.row().classes("w-full items-center justify-between"):
                            with ui.column().classes("gap-0"):
                                ui.link(label, f"/series/{s['id']}").classes(
                                    "font-medium text-blue-700 hover:underline"
                                )
                                if sub:
                                    ui.label(" · ".join(sub)).classes("text-xs text-gray-400")
                            with ui.row().classes("gap-2"):
                                if role == "admin":
                                    async def del_series(sid=s["id"]) -> None:
                                        try:
                                            await api.delete_series(sid)
                                            load_series.refresh()
                                        except Exception as ex:
                                            ui.notify(str(ex), color="negative")
                                    ui.button(icon="delete", on_click=del_series).props("flat dense").classes("text-red-500")

        await load_series()


@ui.page("/series/{series_id}")
async def series_detail_page(series_id: int) -> None:
    token = app.storage.user.get("token")
    if not token:
        ui.navigate.to("/login")
        return

    role = app.storage.user.get("role", "")
    api = ApiClient(token=token)
    render_navbar()

    with ui.column().classes("w-full max-w-5xl mx-auto p-6 gap-4"):
        try:
            series = await api.get_series(series_id)
        except Exception as e:
            ui.label(f"Error: {e}").classes("text-red-500")
            return

        study_id = series["study_id"]
        label = series.get("description") or f"Series #{series['id']}"
        if series.get("series_number") is not None:
            label = f"#{series['series_number']} — {label}"

        with ui.row().classes("items-center gap-3"):
            ui.button(icon="arrow_back", on_click=lambda: ui.navigate.to(f"/studies/{study_id}")).props("flat")
            ui.label(label).classes("text-2xl font-bold text-gray-800")
            if series.get("body_part"):
                ui.html(
                    f'<span style="background:#546e7a;color:#fff;font-size:11px;'
                    f'font-weight:600;padding:2px 8px;border-radius:10px">'
                    f'{series["body_part"]}</span>'
                )

        upload_state: dict = {"pending": 0, "done": 0, "errors": []}

        with ui.dialog() as upload_dialog, ui.card().classes("w-[480px] p-6"):
            ui.label("Upload NPZ Files").classes("text-lg font-bold mb-2")
            upload_status = ui.label("").classes("text-sm text-gray-600")
            upload_err_lbl = ui.label("").classes("text-red-500 text-sm")

            async def handle_upload(e) -> None:
                upload_state["pending"] += 1
                upload_status.text = f"Feltöltés: {upload_state['done']}/{upload_state['pending']}…"
                try:
                    await api.upload_ct_file(series_id, e.name, e.content)
                    upload_state["done"] += 1
                    upload_status.text = f"Kész: {upload_state['done']}/{upload_state['pending']}"
                    load_files.refresh()
                except Exception as ex:
                    upload_state["errors"].append(f"{e.name}: {ex}")
                    upload_err_lbl.text = "\n".join(upload_state["errors"])

            def open_upload() -> None:
                upload_state.update({"pending": 0, "done": 0, "errors": []})
                upload_status.text = ""
                upload_err_lbl.text = ""
                upload_dialog.open()

            ui.upload(on_upload=handle_upload, multiple=True, max_file_size=500_000_000).props('accept=".npz"').classes("w-full")
            ui.button("Close", on_click=upload_dialog.close).classes("mt-3 text-gray-600")

        # Mutable state — lives outside @ui.refreshable so it survives refresh
        sel_state: dict = {"ids": set(), "files": []}

        # Create-job dialog reads from sel_state on open
        with ui.dialog() as job_dialog, ui.card().classes("w-[460px] p-6"):
            ui.label("Create Job").classes("text-lg font-bold mb-1")
            job_sel_summary = ui.label("").classes("text-sm text-gray-500 mb-3")
            job_name_inp = ui.input("Job name").classes("w-full")
            job_desc_inp = ui.textarea("Description (optional)").classes("w-full")
            job_err = ui.label("").classes("text-red-500 text-sm")

            async def do_create_job() -> None:
                job_err.text = ""
                name = job_name_inp.value.strip()
                if not name:
                    job_err.text = "Name is required."
                    return
                if not sel_state["ids"]:
                    job_err.text = "Select at least one CT file."
                    return
                try:
                    job = await api.create_job({
                        "name": name,
                        "description": job_desc_inp.value.strip() or None,
                        "ct_file_ids": list(sel_state["ids"]),
                    })
                    job_dialog.close()
                    ui.navigate.to(f"/jobs/{job['id']}")
                except Exception as ex:
                    job_err.text = str(ex)

            with ui.row().classes("w-full justify-end gap-2 mt-4"):
                ui.button("Cancel", on_click=job_dialog.close).classes("text-gray-600")
                ui.button("Create", on_click=do_create_job).classes("bg-blue-700 text-white")

        def open_job_dialog() -> None:
            count = len(sel_state["ids"])
            job_sel_summary.text = f"{count} CT file(s) selected"
            if count == 1:
                fid = next(iter(sel_state["ids"]))
                fname = next(
                    (f["original_filename"] for f in sel_state["files"] if f["id"] == fid), ""
                )
                job_name_inp.value = fname.replace(".npz", "")
            else:
                job_name_inp.value = ""
            job_desc_inp.value = ""
            job_err.text = ""
            job_dialog.open()

        with ui.row().classes("w-full items-center justify-between mt-2"):
            ui.label("CT Images").classes("text-lg font-semibold")
            with ui.row().classes("gap-2"):
                if role in ("admin", "project_manager"):
                    create_job_btn = ui.button(
                        "Create Job from selection",
                        on_click=open_job_dialog,
                    ).classes("bg-green-700 text-white").props("disabled")
                    ui.button("Upload NPZ", on_click=open_upload).classes("bg-blue-700 text-white")

        def _set_btn_enabled(enabled: bool) -> None:
            if role in ("admin", "project_manager"):
                if enabled:
                    create_job_btn.props(remove="disabled")
                else:
                    create_job_btn.props("disabled")

        @ui.refreshable
        async def load_files() -> None:
            try:
                files = await api.list_ct_files(series_id)
            except Exception as ex:
                ui.label(f"Error: {ex}").classes("text-red-500")
                return

            # Reset selection on every refresh
            sel_state["ids"] = set()
            sel_state["files"] = files
            _set_btn_enabled(False)

            if not files:
                ui.label("No CT files yet.").classes("text-gray-400")
                return

            with ui.column().classes("w-full gap-2"):
                for f in files:
                    with ui.card().classes("w-full p-3"):
                        with ui.row().classes("w-full items-center justify-between"):
                            with ui.row().classes("items-center gap-3 flex-1"):
                                if role in ("admin", "project_manager"):
                                    cb = ui.checkbox("").props("dense")

                                    def on_check(e, fid=f["id"]) -> None:
                                        if e.value:
                                            sel_state["ids"].add(fid)
                                        else:
                                            sel_state["ids"].discard(fid)
                                        _set_btn_enabled(bool(sel_state["ids"]))

                                    cb.on_value_change(on_check)

                                with ui.column().classes("gap-0"):
                                    ui.label(f["original_filename"]).classes("font-medium")
                                    size_kb = (f.get("file_size_bytes") or 0) // 1024
                                    ui.label(f"{size_kb} KB · {f['uploaded_at'][:10]}").classes(
                                        "text-xs text-gray-400"
                                    )

                            if role == "admin":
                                async def del_file(fid=f["id"]) -> None:
                                    try:
                                        await api.delete_ct_file(series_id, fid)
                                        load_files.refresh()
                                    except Exception as ex:
                                        ui.notify(str(ex), color="negative")
                                ui.button(icon="delete", on_click=del_file).props("flat dense").classes("text-red-500")

        await load_files()
