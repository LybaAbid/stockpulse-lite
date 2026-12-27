"""Endpoint for the AI assistant."""

from fastapi import APIRouter
from pydantic import BaseModel
from rag import assistant

router = APIRouter(tags=["Assistant"])


class Question(BaseModel):
    question: str


@router.post("/assistant")
def ask_assistant(body: Question):
    return assistant(body.question)
