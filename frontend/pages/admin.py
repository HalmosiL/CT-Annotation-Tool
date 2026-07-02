from nicegui import app, ui

from api_client import ApiClient
from components.navbar import render_navbar

VALID_ROLES = ["admin", "project_manager", "annotator", "reviewer"]
ROLE_COLORS = {
    "admin": "bg-red-100 text-red-700",
    "project_manager": "bg-purple-100 text-purple-700",
    "annotator": "bg-blue-100 text-blue-700",
    "reviewer": "bg-green-100 text-green-700",
}


@ui.page("/admin")
async def admin_page() -> None:
    token = app.storage.user.get("token")
    if not token:
        ui.navigate.to("/login")
        return

    role = app.storage.user.get("role", "")
    if role != "admin":
        ui.navigate.to("/dashboard")
        return

    api = ApiClient(token=token)
    render_navbar()

    with ui.column().classes("w-full max-w-5xl mx-auto p-6 gap-4"):
        with ui.row().classes("w-full items-center justify-between"):
            ui.label("User Management").classes("text-2xl font-bold text-gray-800")
            ui.button("+ New User", on_click=lambda: create_dialog.open()).classes(
                "bg-blue-700 text-white"
            )

        # Create user dialog
        with ui.dialog() as create_dialog, ui.card().classes("w-96 p-6"):
            ui.label("Create User").classes("text-lg font-bold mb-4")
            new_username = ui.input("Username").classes("w-full")
            new_email = ui.input("Email").classes("w-full")
            new_password = ui.input("Password", password=True).classes("w-full")
            new_role = ui.select(VALID_ROLES, label="Role", value="annotator").classes("w-full")
            create_err = ui.label("").classes("text-red-500 text-sm")

            async def do_create() -> None:
                create_err.text = ""
                username = new_username.value.strip()
                email = new_email.value.strip()
                password = new_password.value
                if not all([username, email, password]):
                    create_err.text = "All fields required."
                    return
                try:
                    await api.create_user({
                        "username": username,
                        "email": email,
                        "password": password,
                        "role": new_role.value,
                    })
                    create_dialog.close()
                    new_username.value = ""
                    new_email.value = ""
                    new_password.value = ""
                    load_users.refresh()
                    ui.notify("User created", color="positive")
                except Exception as e:
                    create_err.text = str(e)

            with ui.row().classes("justify-end gap-2 mt-4"):
                ui.button("Cancel", on_click=create_dialog.close).classes("text-gray-600")
                ui.button("Create", on_click=do_create).classes("bg-blue-700 text-white")

        @ui.refreshable
        async def load_users() -> None:
            try:
                users = await api.list_users()
                if not users:
                    ui.label("No users found.").classes("text-gray-400")
                    return

                with ui.column().classes("w-full gap-2"):
                    for user in users:
                        with ui.card().classes("w-full p-4"):
                            with ui.row().classes("w-full items-center justify-between"):
                                with ui.column().classes("gap-1"):
                                    with ui.row().classes("items-center gap-2"):
                                        ui.label(user["username"]).classes("font-semibold")
                                        r = user.get("role", "")
                                        color = ROLE_COLORS.get(r, "bg-gray-100 text-gray-700")
                                        ui.badge(r).classes(
                                            f"text-xs px-2 py-0.5 rounded-full {color}"
                                        )
                                        if not user.get("is_active", True):
                                            ui.badge("inactive").classes(
                                                "text-xs px-2 py-0.5 rounded-full bg-gray-200 text-gray-500"
                                            )
                                    ui.label(user["email"]).classes("text-sm text-gray-500")
                                    ui.label(f"ID: {user['id']} · Created: {user['created_at'][:10]}").classes(
                                        "text-xs text-gray-400"
                                    )

                                with ui.row().classes("gap-1"):
                                    ui.button(
                                        icon="edit",
                                        on_click=lambda u=user: open_edit_dialog(u),
                                    ).props("flat dense").classes("text-blue-500")
                                    ui.button(
                                        icon="delete",
                                        on_click=lambda u=user: confirm_delete_user(u),
                                    ).props("flat dense").classes("text-red-500")

            except Exception as e:
                ui.label(f"Error: {e}").classes("text-red-500")

        edit_dialog_ref: dict = {}

        def open_edit_dialog(user: dict) -> None:
            with ui.dialog() as dlg, ui.card().classes("w-96 p-6"):
                edit_dialog_ref["dlg"] = dlg
                ui.label(f"Edit User: {user['username']}").classes("text-lg font-bold mb-4")
                edit_email = ui.input("Email", value=user.get("email", "")).classes("w-full")
                edit_role = ui.select(
                    VALID_ROLES, label="Role", value=user.get("role", "annotator")
                ).classes("w-full")
                edit_active = ui.checkbox("Active", value=user.get("is_active", True))
                edit_password = ui.input("New Password (optional)", password=True).classes("w-full")
                edit_err = ui.label("").classes("text-red-500 text-sm")

                async def do_edit() -> None:
                    edit_err.text = ""
                    payload: dict = {
                        "email": edit_email.value or None,
                        "role": edit_role.value,
                        "is_active": edit_active.value,
                    }
                    if edit_password.value:
                        payload["password"] = edit_password.value
                    try:
                        await api.update_user(user["id"], payload)
                        dlg.close()
                        load_users.refresh()
                        ui.notify("User updated", color="positive")
                    except Exception as e:
                        edit_err.text = str(e)

                with ui.row().classes("justify-end gap-2 mt-4"):
                    ui.button("Cancel", on_click=dlg.close).classes("text-gray-600")
                    ui.button("Save", on_click=do_edit).classes("bg-blue-700 text-white")

            dlg.open()

        async def confirm_delete_user(user: dict) -> None:
            current_uid = app.storage.user.get("user_id")
            if user["id"] == current_uid:
                ui.notify("Cannot delete yourself", color="warning")
                return

            with ui.dialog() as dlg, ui.card().classes("p-6"):
                ui.label(f"Delete user '{user['username']}'?").classes("font-semibold")
                ui.label("This action cannot be undone.").classes("text-sm text-gray-500")

                with ui.row().classes("justify-end gap-2 mt-4"):
                    ui.button("Cancel", on_click=dlg.close).classes("text-gray-600")

                    async def do_delete() -> None:
                        try:
                            await api.delete_user(user["id"])
                            dlg.close()
                            load_users.refresh()
                            ui.notify("User deleted", color="positive")
                        except Exception as e:
                            ui.notify(str(e), color="negative")

                    ui.button("Delete", on_click=do_delete).classes("bg-red-600 text-white")
            dlg.open()

        await load_users()
