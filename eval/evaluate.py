"""Mide la búsqueda de documentos y, opcionalmente, las respuestas de la API.

Uso:
    python -m eval.evaluate
    python -m eval.evaluate --api http://localhost:11434
"""

import argparse
import json
import sys
import time
from pathlib import Path

import httpx

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from retrieval import CHUNKS_PATH, Retriever, load_chunks  # noqa: E402

FALLBACK_HOST = "example.com/ciclopuente"


def retrieval_scores(retriever: Retriever, questions: list[dict], key: str, k: int) -> dict:
    top1 = topk = total = 0
    misses = []
    for q in questions:
        expected = set(q[key])
        if not expected:
            continue
        total += 1
        found = [p.id for p in retriever.search(q["question"], k=k)]
        top1 += found[0] in expected
        if expected & set(found):
            topk += 1
        else:
            misses.append((q["question"], found))
    return {"total": total, "top1": top1, "topk": topk, "misses": misses}


def ask(client: httpx.Client, question: str) -> tuple[str, float]:
    start = time.perf_counter()
    response = client.post(
        "/chat-with-context", json={"messages": [{"role": "user", "content": question}]}
    )
    response.raise_for_status()
    return response.json()["answer"], time.perf_counter() - start


def is_fallback(answer: str) -> bool:
    normalized = answer.lower()
    return "para más información" in normalized and FALLBACK_HOST in normalized


def answer_scores(api: str, questions: list[dict]) -> None:
    out_of_scope = [q for q in questions if not q["expected"]]
    in_scope = [q for q in questions if q["expected"]]
    with httpx.Client(base_url=api, timeout=180) as client:
        latencies = []
        refused = 0
        for q in out_of_scope:
            answer, seconds = ask(client, q["question"])
            latencies.append(seconds)
            if is_fallback(answer):
                refused += 1
            else:
                print(f"  Respondió fuera de tema: {q['question']} -> {answer}")
        answered = 0
        for q in in_scope:
            answer, seconds = ask(client, q["question"])
            latencies.append(seconds)
            text = answer.lower()
            if not is_fallback(answer) and any(w in text for w in q["answer_contains_any"]):
                answered += 1
            else:
                print(f"  Respuesta sin el dato esperado: {q['question']} -> {answer}")
    print(f"Preguntas fuera de tema rechazadas: {refused}/{len(out_of_scope)}")
    print(f"Respuestas con el dato esperado: {answered}/{len(in_scope)}")
    print(f"Latencia mediana: {sorted(latencies)[len(latencies) // 2]:.1f} s")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--k", type=int, default=3)
    parser.add_argument("--api", help="URL de la API para evaluar también las respuestas")
    args = parser.parse_args()

    questions = json.loads((HERE / "questions.json").read_text(encoding="utf-8"))
    setups = [
        ("Anterior", Retriever(load_chunks(HERE / "baseline_chunks.json"), path=None, baseline=True), "baseline_expected"),
        ("Actual", Retriever(load_chunks(CHUNKS_PATH), path=None), "expected"),
    ]
    print(f"| Configuración | Top 1 | Top {args.k} |")
    print("| --- | --- | --- |")
    results = {}
    for name, retriever, key in setups:
        s = results[name] = retrieval_scores(retriever, questions, key, args.k)
        print(f"| {name} | {s['top1']}/{s['total']} | {s['topk']}/{s['total']} |")

    for question, found in results["Actual"]["misses"]:
        print(f"Falla actual: {question} -> {', '.join(found)}")

    if args.api:
        answer_scores(args.api, questions)


if __name__ == "__main__":
    main()
