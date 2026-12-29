import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import app as api  # noqa: E402
from retrieval import Passage, load_chunks  # noqa: E402


class FakeRetriever:
    def __init__(self, chunks):
        self.chunks = {c["id"]: c for c in chunks}

    def search(self, question, k):
        return [
            Passage(c["id"], c["title"], c["text"], c["url"], 0.1)
            for c in list(self.chunks.values())[:k]
        ]


@pytest.fixture
def client(monkeypatch):
    calls = []

    def fake_chat(model, messages, options):
        calls.append({"model": model, "messages": messages, "options": options})
        return SimpleNamespace(message=SimpleNamespace(content="Respuesta de prueba"))

    monkeypatch.setattr(api, "Retriever", FakeRetriever)
    monkeypatch.setattr(api.ollama, "chat", fake_chat)
    with TestClient(api.app) as c:
        c.calls = calls
        yield c


def ask(client, path="/chat-with-context", question="¿Cuánto cuesta?", **extra):
    body = {"messages": [{"role": "user", "content": question}], **extra}
    return client.post(path, json=body)


@pytest.mark.parametrize("path", ["/chat-with-context", "/chat", "/api/chat"])
def test_chat_routes_return_answer_and_sources(client, path):
    response = ask(client, path)
    assert response.status_code == 200
    body = response.json()
    assert body["answer"] == "Respuesta de prueba"
    assert len(body["sources"]) == api.DEFAULT_K
    assert "debug_context" not in body


def test_server_controls_model_and_limits(client):
    assert ask(client, model="otro-modelo").status_code == 200
    assert client.calls[-1]["model"] == api.MODEL
    assert ask(client, k=api.MAX_K + 1).status_code == 422
    assert ask(client, question="   ").status_code == 422


def test_context_keeps_full_passage():
    text = "x" * 500
    context = api.build_context([Passage("a", "Título", text, "https://example.com", 0.0)])
    assert text in context
    assert "Título" in context


def test_evaluation_questions_point_to_existing_chunks():
    current = {c["id"] for c in load_chunks()}
    baseline = {c["id"] for c in load_chunks(ROOT / "eval" / "baseline_chunks.json")}
    questions = json.loads((ROOT / "eval" / "questions.json").read_text(encoding="utf-8"))
    for q in questions:
        if q["expected"]:
            assert q["expected"][0] in current
            assert set(q["baseline_expected"]) <= baseline
