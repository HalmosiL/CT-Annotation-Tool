from datetime import datetime

from pydantic import BaseModel


class AnnotationCreate(BaseModel):
    job_id: int
    ct_file_id: int


class AnnotationReviewUpdate(BaseModel):
    review_status: str


class VoxelEntry(BaseModel):
    vi0: int
    vi1: int
    vi2: int
    r: int = 1


class LayerData(BaseModel):
    id: str
    name: str
    color: str
    voxels: list[VoxelEntry]


class SaveLabelRequest(BaseModel):
    shape: list[int]
    layers: list[LayerData]


class FormResponseUpdate(BaseModel):
    responses: dict


class AnnotationOut(BaseModel):
    id: int
    job_id: int
    ct_file_id: int | None
    annotator_id: int
    filepath: str | None
    version: int
    review_status: str
    form_responses: dict | None
    created_at: datetime

    model_config = {"from_attributes": True}
