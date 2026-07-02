from datetime import datetime

from pydantic import BaseModel


class StudyCreate(BaseModel):
    description: str | None = None
    modality: str = "CT"
    study_date: str | None = None
    patient_id: str | None = None
    study_uid: str | None = None


class StudyUpdate(BaseModel):
    description: str | None = None
    modality: str | None = None
    study_date: str | None = None
    patient_id: str | None = None


class CTFileOut(BaseModel):
    id: int
    series_id: int
    original_filename: str
    filepath: str
    file_size_bytes: int | None
    uploaded_at: datetime

    model_config = {"from_attributes": True}


class SeriesCreate(BaseModel):
    series_number: int | None = None
    description: str | None = None
    body_part: str | None = None


class SeriesUpdate(BaseModel):
    series_number: int | None = None
    description: str | None = None
    body_part: str | None = None


class SeriesOut(BaseModel):
    id: int
    study_id: int
    series_number: int | None
    description: str | None
    body_part: str | None
    created_at: datetime

    model_config = {"from_attributes": True}


class SeriesDetailOut(SeriesOut):
    ct_files: list[CTFileOut] = []


class StudyOut(BaseModel):
    id: int
    study_uid: str | None
    patient_id: str | None
    modality: str
    description: str | None
    study_date: str | None
    created_at: datetime

    model_config = {"from_attributes": True}


class StudyDetailOut(StudyOut):
    series: list[SeriesOut] = []
