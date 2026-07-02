from datetime import datetime

from pydantic import BaseModel


class DatasetCreate(BaseModel):
    name: str
    description: str | None = None


class DatasetUpdate(BaseModel):
    name: str | None = None
    description: str | None = None


class CTFileOut(BaseModel):
    id: int
    dataset_id: int
    original_filename: str
    filepath: str
    file_size_bytes: int | None
    uploaded_at: datetime

    model_config = {"from_attributes": True}


class DatasetOut(BaseModel):
    id: int
    name: str
    description: str | None
    created_at: datetime

    model_config = {"from_attributes": True}


class DatasetDetailOut(BaseModel):
    id: int
    name: str
    description: str | None
    created_at: datetime
    files: list[CTFileOut]

    model_config = {"from_attributes": True}
