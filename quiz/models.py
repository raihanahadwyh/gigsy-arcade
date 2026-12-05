from pydantic import BaseModel, Field, field_validator


class Question(BaseModel):
    question: str = Field(min_length=5, max_length=300)
    options: list[str] = Field(min_length=4, max_length=4)
    correct: int = Field(ge=0, le=3)

    @field_validator("options")
    @classmethod
    def distinct(cls, value):
        cleaned = [v.strip()[:80] for v in value]
        if any(not v for v in cleaned) or len({v.lower() for v in cleaned}) != 4:
            raise ValueError("options must be four different answers")
        return cleaned


class Answer(BaseModel):
    choice: int = Field(ge=0, le=3)
    reason: str = ""


class HostLine(BaseModel):
    line: str
