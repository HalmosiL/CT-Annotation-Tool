from nicegui import app, ui


def render_navbar(title: str = "CT Annotation Platform") -> None:
    """Render the top navigation bar."""
    role = app.storage.user.get("role", "")
    username = app.storage.user.get("username", "")

    with ui.header().classes("bg-blue-800 text-white px-4 py-2 flex items-center gap-4"):
        ui.label(title).classes("text-lg font-bold mr-4")

        ui.link("Dashboard", "/dashboard").classes("text-white hover:text-blue-200 no-underline")
        ui.link("Jobs", "/jobs").classes("text-white hover:text-blue-200 no-underline")

        if role in ("admin", "project_manager"):
            ui.link("Studies", "/studies").classes("text-white hover:text-blue-200 no-underline")

        if role == "admin":
            ui.link("Admin", "/admin").classes("text-white hover:text-blue-200 no-underline")

        ui.space()

        with ui.row().classes("items-center gap-2"):
            ui.label(f"{username} ({role})").classes("text-sm text-blue-200")
            ui.button(
                "Logout",
                on_click=_logout,
            ).classes("bg-blue-600 hover:bg-blue-500 text-white text-sm px-3 py-1 rounded")


async def _logout() -> None:
    app.storage.user.clear()
    ui.navigate.to("/login")
