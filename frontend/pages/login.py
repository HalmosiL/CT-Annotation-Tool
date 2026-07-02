from nicegui import app, ui

from api_client import ApiClient


@ui.page("/login")
async def login_page() -> None:
    # If already logged in, redirect to dashboard
    if app.storage.user.get("token"):
        ui.navigate.to("/dashboard")
        return

    with ui.column().classes("items-center justify-center min-h-screen w-full bg-gray-50"):
        with ui.card().classes("w-96 p-8 shadow-lg"):
            ui.label("CT Annotation Platform").classes("text-2xl font-bold text-center mb-2 text-blue-800")
            ui.label("Sign in to your account").classes("text-sm text-gray-500 text-center mb-6")

            username_input = ui.input("Username").classes("w-full")
            password_input = ui.input("Password", password=True, password_toggle_button=True).classes("w-full")
            error_label = ui.label("").classes("text-red-500 text-sm")

            async def do_login() -> None:
                error_label.text = ""
                username = username_input.value.strip()
                password = password_input.value

                if not username or not password:
                    error_label.text = "Please enter username and password."
                    return

                try:
                    api = ApiClient()
                    data = await api.login(username, password)
                    token = data["access_token"]

                    # Get user info
                    api_auth = ApiClient(token=token)
                    me = await api_auth.get_me()

                    app.storage.user["token"] = token
                    app.storage.user["role"] = me["role"]
                    app.storage.user["user_id"] = me["id"]
                    app.storage.user["username"] = me["username"]

                    ui.navigate.to("/dashboard")
                except Exception as e:
                    error_label.text = f"Login failed: {str(e)}"

            ui.button("Sign In", on_click=do_login).classes(
                "w-full bg-blue-700 text-white hover:bg-blue-600 mt-4"
            )
            password_input.on("keydown.enter", do_login)
