"""Contrats JSON et contraintes communes à OpenAPI et à l'exécution."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, create_model, model_validator

from src.config import MAX_BATCH

SAMPLE = "My mortgage lender charged me twice for my monthly mortgage payment."
QUESTION = "Quel est le délai de remboursement après acceptation ?"
Score = Annotated[
    float, Field(ge=0, le=1, description="Score indicatif, sans garantie individuelle.")
]


class Input(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid", strict=True)


def complaint(limit, name="Complaint"):
    return create_model(
        name,
        __base__=Input,
        text=(
            str,
            Field(
                min_length=15,
                max_length=limit,
                examples=[SAMPLE],
                description="Récit en anglais. Minimum 15 caractères après nettoyage et deux variables reconnues.",
            ),
        ),
    )


def batch(limit):
    text = Annotated[str, Field(min_length=15, max_length=limit)]
    return create_model(
        "Batch",
        __base__=Input,
        texts=(
            list[text],
            Field(
                min_length=1,
                max_length=MAX_BATCH,
                examples=[[SAMPLE, "My student loan balance is wrong."]],
                description="Récits en anglais dans l’ordre de traitement. Lot indivisible.",
            ),
        ),
    )


class Question(Input):
    question: str = Field(
        min_length=5,
        max_length=500,
        examples=[QUESTION],
        description="Question en français sur les documents fictifs.",
    )


class Choice(BaseModel):
    category: str
    score: Score


class Result(Choice):
    top3: list[Choice] = Field(
        min_length=3,
        max_length=3,
        description="Trois familles distinctes par score décroissant.",
    )
    review: bool = Field(
        description="Vrai si le score principal est strictement inférieur au seuil."
    )
    threshold: Score
    version: str

    @model_validator(mode="after")
    def consistent(self):
        if (
            self.top3[0].category != self.category
            or self.top3[0].score != self.score
            or len({c.category for c in self.top3}) != 3
            or any(a.score < b.score for a, b in zip(self.top3, self.top3[1:]))
            or self.review != (self.score < self.threshold)
        ):
            raise ValueError("Résultat incohérent")
        return self


class Timed(BaseModel):
    request_id: str
    processing_ms: float = Field(
        ge=0, description="Durée du service, hors transport et sérialisation."
    )


class Prediction(Result, Timed):
    pass


class Predictions(Timed):
    results: list[Result] = Field(min_length=1, max_length=MAX_BATCH)
    version: str


class AssistantStatus(BaseModel):
    enabled: bool
    generator: bool = Field(
        description="Modèle génératif présent dans le registre local et activé."
    )
    embeddings: bool
    timeout_s: float


class Source(BaseModel):
    id: str
    sha256: str
    document: str
    section: str
    title: str
    excerpt: str


class Answer(Timed):
    method: Literal["lexical", "semantic", "hybrid"]
    search_ms: float
    generation_ms: float | None
    fallback: bool
    mode: Literal["abstention", "extrait", "rag"]
    answer: str
    sources: list[Source]


class Health(BaseModel):
    status: Literal["ok", "ready"]
    version: str | None


class Category(BaseModel):
    name: str
    description: str


class ModelInfo(BaseModel):
    model: str
    version: str
    algorithm: str
    features: int
    ngram_range: tuple[int, int]
    language: Literal["en"]
    threshold: Score
    historical_accuracy: Score
    historical_f1_macro: Score
    max_text: int
    max_batch: int
    max_body_bytes: int


class Error(BaseModel):
    code: str
    message: str
    detail: str = Field(description="Même message pour les clients historiques.")
    request_id: str
