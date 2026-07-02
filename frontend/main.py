import os

from dotenv import load_dotenv
from nicegui import app, ui

load_dotenv()

# Import all pages to register @ui.page routes
import pages.login  # noqa: F401
import pages.dashboard  # noqa: F401
import pages.studies  # noqa: F401
import pages.jobs  # noqa: F401
import pages.job_detail  # noqa: F401
import pages.annotations  # noqa: F401
import pages.admin  # noqa: F401
import pages.viewer  # noqa: F401


@ui.page("/")
async def index():
    ui.navigate.to("/dashboard")


if __name__ == "__main__":
    storage_secret = os.environ.get("STORAGE_SECRET", "change-this-secret")
    port = int(os.environ.get("FRONTEND_PORT", "3000"))

    ui.run(
        host="0.0.0.0",
        port=port,
        title="CT Annotation Platform",
        storage_secret=storage_secret,
        reload=False,
        show=False,
    )
