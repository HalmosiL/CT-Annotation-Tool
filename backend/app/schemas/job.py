from datetime import datetime

from pydantic import BaseModel


class JobCreate(BaseModel):
    name: str
    description: str | None = None
    ct_file_ids: list[int]


class JobAssign(BaseModel):
    assignee_id: int


class JobStatusUpdate(BaseModel):
    status: str


class CTFileRef(BaseModel):
    id: int
    series_id: int
    original_filename: str
    filepath: str

    model_config = {"from_attributes": True}


class AnnotationRef(BaseModel):
    id: int
    ct_file_id: int | None
    annotator_id: int
    version: int
    review_status: str
    created_at: datetime

    model_config = {"from_attributes": True}


class JobConfigUpdate(BaseModel):
    layer_preset: list[dict] | None = None
    annotation_form: list[dict] | None = None


class JobOut(BaseModel):
    id: int
    name: str
    description: str | None
    status: str
    assignee_id: int | None
    created_by_id: int
    created_at: datetime
    updated_at: datetime | None

    model_config = {"from_attributes": True}


class JobDetailOut(BaseModel):
    id: int
    name: str
    description: str | None
    status: str
    layer_preset: list[dict] | None
    annotation_form: list[dict] | None
    ct_files: list[CTFileRef]
    assignee_id: int | None
    created_by_id: int
    created_at: datetime
    updated_at: datetime | None
    annotations: list[AnnotationRef]

    model_config = {"from_attributes": True}
