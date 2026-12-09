import logging
import os
from dataclasses import asdict
from functools import lru_cache
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from ask_prozorro.agent import CATALOG, SCHEMA, Agent

logger = logging.getLogger("ask_prozorro")
app = FastAPI(title="Ask Prozorro")


class Turn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(max_length=6000)


class Question(BaseModel):
    question: str = Field(min_length=2, max_length=1000)
    history: list[Turn] = Field(default_factory=list, max_length=6)


@lru_cache(maxsize=1)
def agent():
    return Agent(fallbacks=[m for m in os.getenv("PROZORRO_FALLBACK_MODELS", "").split(",") if m])


@app.get("/")
def index():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@lru_cache(maxsize=1)
def coverage():
    _, rows = agent().execute(
        "SELECT (SELECT count(*) FROM {0}.tenders_ua), (SELECT count(*) FROM {0}.tenders_lviv), "
        "(SELECT min(created_date) FROM {0}.tenders_ua), (SELECT max(created_date) FROM {0}.tenders_ua)".format(
            f"{CATALOG}.{SCHEMA}"
        )
    )
    return {"national": int(rows[0][0]), "lviv": int(rows[0][1]), "from": rows[0][2], "to": rows[0][3]}


@app.get("/api/coverage")
def get_coverage():
    return coverage()


@app.post("/api/ask")
def ask(body: Question):
    try:
        return asdict(agent().ask(body.question, [t.model_dump() for t in body.history]))
    except Exception as error:
        logger.exception("ask failed")
        raise HTTPException(502, "The agent could not reach the data or the model. Try again in a minute.") from error
