"""The strict schema the document agent must fill (step 2 of Table 11.3).

Every field is typed and constrained. There is no free-text field anywhere:
nothing for an instruction hidden in a document to land in, and no field
that routing could read as a command. Extra fields are rejected, not dropped.
"""
from pydantic import BaseModel, ConfigDict, Field


class Owner(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(max_length=80, pattern=r"^[A-Za-z][A-Za-z .'-]*$")
    dob: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    ownership_pct: int = Field(ge=0, le=100)
    control_person: bool


class IdDocument(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(max_length=80, pattern=r"^[A-Za-z][A-Za-z .'-]*$")
    dob: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    id_number: str = Field(pattern=r"^[A-Z]\d{8}$")


class Extraction(BaseModel):
    model_config = ConfigDict(extra="forbid")
    legal_name: str = Field(max_length=80, pattern=r"^[A-Za-z0-9][A-Za-z0-9 .,&'-]*$")
    ein: str = Field(pattern=r"^\d{2}-\d{7}$")
    formation_state: str = Field(pattern=r"^[A-Z]{2}$")
    formation_date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    owners: list[Owner] = Field(max_length=10)
    id_documents: list[IdDocument] = Field(max_length=10)
