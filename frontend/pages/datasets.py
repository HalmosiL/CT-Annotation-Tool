from nicegui import app, ui

from api_client import ApiClient
from components.navbar import render_navbar


@ui.page("/datasets")
async def datasets_page() -> None:
    token = app.storage.user.get("token")
    if not token:
        ui.navigate.to("/login")
        return

    role = app.storage.user.get("role", "")
    if role not in ("admin", "project_manager"):
        ui.navigate.to("/dashboard")
        return

    api = ApiClient(token=token)
    render_navbar()

    with ui.column().classes("w-full max-w-5xl mx-auto p-6 gap-4"):
        with ui.row().classes("w-full items-center justify-between"):
            ui.label("Datasets").classes("text-2xl font-bold text-gray-800")
            if role in ("admin", "project_manager"):
                ui.button("+ New Dataset", on_click=lambda: create_dialog.open()).classes(
                    "bg-blue-700 text-white"
                )

        # Create dataset dialog
        with ui.dialog() as create_dialog, ui.card().classes("w-96 p-6"):
            ui.label("Create Dataset").classes("text-lg font-bold mb-4")
            name_input = ui.input("Name").classes("w-full")
            desc_input = ui.textarea("Description").classes("w-full")
            err_label = ui.label("").classes("text-red-500 text-sm")

            async def do_create() -> None:
                err_label.text = ""
                name = name_input.value.strip()
                if not name:
                    err_label.text = "Name is required."
                    return
                try:
                    await api.create_dataset({"name": name, "description": desc_input.value or None})
                    create_dialog.close()
                    name_input.value = ""
                    desc_input.value = ""
                    load_datasets.refresh()
                except Exception as e:
                    err_label.text = str(e)

            with ui.row().classes("w-full justify-end gap-2 mt-4"):
                ui.button("Cancel", on_click=create_dialog.close).classes("text-gray-600")
                ui.button("Create", on_click=do_create).classes("bg-blue-700 text-white")

        @ui.refreshable
        async def load_datasets() -> None:
            try:
                datasets = await api.list_datasets()
                if not datasets:
                    ui.label("No datasets found.").classes("text-gray-400")
                    return

                with ui.column().classes("w-full gap-3"):
                    for ds in datasets:
                        with ui.card().classes("w-full p-4"):
                            with ui.row().classes("w-full items-start justify-between"):
                                with ui.column().classes("gap-1"):
                                    ui.link(
                                        ds["name"],
                                        f"/datasets/{ds['id']}",
                                    ).classes("font-semibold text-blue-700 hover:underline text-base")
                                    if ds.get("description"):
                                        ui.label(ds["description"]).classes("text-sm text-gray-500")
                                    ui.label(f"Created: {ds['created_at'][:10]}").classes(
                                        "text-xs text-gray-400"
                                    )

                                with ui.row().classes("gap-2"):
                                    if role == "admin":
                                        ui.button(
                                            icon="delete",
                                            on_click=lambda d=ds: confirm_delete(d),
                                        ).classes("text-red-500").props("flat dense")

            except Exception as e:
                ui.label(f"Error loading datasets: {e}").classes("text-red-500")

        async def confirm_delete(ds: dict) -> None:
            with ui.dialog() as dlg, ui.card().classes("p-6"):
                ui.label(f"Delete dataset '{ds['name']}'?").classes("font-semibold")
                ui.label("This will also delete all associated CT files.").classes(
                    "text-sm text-gray-500"
                )
                with ui.row().classes("justify-end gap-2 mt-4"):
                    ui.button("Cancel", on_click=dlg.close).classes("text-gray-600")

                    async def do_delete() -> None:
                        try:
                            await api.delete_dataset(ds["id"])
                            dlg.close()
                            load_datasets.refresh()
                        except Exception as e:
                            ui.notify(f"Error: {e}", color="negative")

                    ui.button("Delete", on_click=do_delete).classes("bg-red-600 text-white")
            dlg.open()

        await load_datasets()


@ui.page("/datasets/{dataset_id}")
async def dataset_detail_page(dataset_id: int) -> None:
    token = app.storage.user.get("token")
    if not token:
        ui.navigate.to("/login")
        return

    role = app.storage.user.get("role", "")
    api = ApiClient(token=token)
    render_navbar()

    with ui.column().classes("w-full max-w-5xl mx-auto p-6 gap-4"):
        try:
            ds = await api.get_dataset(dataset_id)
        except Exception as e:
            ui.label(f"Error: {e}").classes("text-red-500")
            return

        with ui.row().classes("items-center gap-4"):
            ui.button(icon="arrow_back", on_click=lambda: ui.navigate.to("/datasets")).props("flat")
            ui.label(ds["name"]).classes("text-2xl font-bold text-gray-800")

        if ds.get("description"):
            ui.label(ds["description"]).classes("text-gray-500")

        # Upload dialog
        upload_state = {"pending": 0, "done": 0, "errors": []}

        with ui.dialog() as upload_dialog, ui.card().classes("w-[480px] p-6"):
            ui.label("Upload NPZ Files").classes("text-lg font-bold mb-2")
            ui.label("Több fájlt is kiválaszthatsz egyszerre.").classes("text-sm text-gray-500 mb-3")

            upload_status = ui.label("").classes("text-sm text-gray-600")
            upload_err = ui.label("").classes("text-red-500 text-sm")

            async def handle_upload(e) -> None:
                upload_state["pending"] += 1
                upload_status.text = f"Feltöltés: {upload_state['done']}/{upload_state['pending']} fájl…"
                try:
                    await api.upload_ct_file(dataset_id, e.name, e.content)
                    upload_state["done"] += 1
                    upload_status.text = f"Kész: {upload_state['done']}/{upload_state['pending']} fájl"
                    load_files.refresh()
                except Exception as ex:
                    upload_state["errors"].append(f"{e.name}: {ex}")
                    upload_err.text = "\n".join(upload_state["errors"])

            def open_upload_dialog() -> None:
                upload_state["pending"] = 0
                upload_state["done"] = 0
                upload_state["errors"] = []
                upload_status.text = ""
                upload_err.text = ""
                upload_dialog.open()

            ui.upload(
                on_upload=handle_upload,
                multiple=True,
                max_file_size=500_000_000,
            ).props('accept=".npz"').classes("w-full")

            ui.button("Close", on_click=upload_dialog.close).classes("mt-3 text-gray-600")

        with ui.row().classes("w-full items-center justify-between mt-4"):
            ui.label("CT Files").classes("text-lg font-semibold")
            if role in ("admin", "project_manager"):
                ui.button("Upload NPZ", on_click=open_upload_dialog).classes("bg-blue-700 text-white")

        @ui.refreshable
        async def load_files() -> None:
            try:
                files = await api.list_ct_files(dataset_id)
                if not files:
                    ui.label("No files uploaded yet.").classes("text-gray-400")
                    return

                with ui.column().classes("w-full gap-2"):
                    for f in files:
                        with ui.card().classes("w-full p-3"):
                            with ui.row().classes("w-full items-center justify-between"):
                                with ui.column().classes("gap-0"):
                                    ui.label(f["original_filename"]).classes("font-medium")
                                    size_kb = (f.get("file_size_bytes") or 0) // 1024
                                    ui.label(f"{size_kb} KB · {f['uploaded_at'][:10]}").classes(
                                        "text-xs text-gray-400"
                                    )
                                if role == "admin":
                                    ui.button(
                                        icon="delete",
                                        on_click=lambda fi=f: confirm_delete_file(fi),
                                    ).classes("text-red-500").props("flat dense")

            except Exception as e:
                ui.label(f"Error: {e}").classes("text-red-500")

        async def confirm_delete_file(f: dict) -> None:
            with ui.dialog() as dlg, ui.card().classes("p-6"):
                ui.label(f"Delete file '{f['original_filename']}'?").classes("font-semibold")
                with ui.row().classes("justify-end gap-2 mt-4"):
                    ui.button("Cancel", on_click=dlg.close).classes("text-gray-600")

                    async def do_delete() -> None:
                        try:
                            await api.delete_ct_file(dataset_id, f["id"])
                            dlg.close()
                            load_files.refresh()
                        except Exception as ex:
                            ui.notify(f"Error: {ex}", color="negative")

                    ui.button("Delete", on_click=do_delete).classes("bg-red-600 text-white")
            dlg.open()

        await load_files()
