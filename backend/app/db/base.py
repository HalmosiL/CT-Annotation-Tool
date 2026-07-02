from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass


# Import all models here so Alembic autogenerate can discover them
from app.db.models.user import User  # noqa: E402, F401
from app.db.models.study import Study  # noqa: E402, F401
from app.db.models.series import Series  # noqa: E402, F401
from app.db.models.dataset import CTFile  # noqa: E402, F401
from app.db.models.job import Job, JobCTFile  # noqa: E402, F401
from app.db.models.annotation import Annotation  # noqa: E402, F401
