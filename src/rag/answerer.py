import os
import time

import anthropic

_SYSTEM = """\
You are a business intelligence analyst. Answer questions about a person's professional
network using ONLY the provided context. Be concise and factual.
If the context is sparse, say so rather than speculating.
"""


def answer(person_name: str, context: str, backend_label: str) -> dict:
    client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
    model = os.environ.get("CLAUDE_MODEL", "claude-sonnet-4-6")

    question = (
        f"Based on the context below, who are the key business contacts "
        f"of {person_name} and what is the nature of their relationships?"
    )

    prompt = f"Context ({backend_label}):\n{context}\n\nQuestion: {question}"

    start = time.perf_counter()
    response = client.messages.create(
        model=model,
        max_tokens=1024,
        system=_SYSTEM,
        messages=[{"role": "user", "content": prompt}],
    )
    latency_ms = (time.perf_counter() - start) * 1000

    answer_text = response.content[0].text
    input_tokens = response.usage.input_tokens
    output_tokens = response.usage.output_tokens

    return {
        "backend": backend_label,
        "answer": answer_text,
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "total_tokens": input_tokens + output_tokens,
        "latency_ms": round(latency_ms, 2),
    }
