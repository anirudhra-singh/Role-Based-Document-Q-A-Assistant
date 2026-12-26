import hashlib
import json
import math
import re
from dataclasses import dataclass

from app.integrations.llm import LLMError, LLMResult

STOP_WORDS = {
    "the", "a", "an", "is", "are", "was", "were", "what", "whats", "how", "do", "does", "i", "my",
    "me", "we", "to", "of", "for", "in", "on", "and", "or", "at", "by", "with", "get", "many",
    "much", "can", "who", "which", "when", "s", "it", "that", "this",
}
_TOKEN = re.compile(r"[a-z0-9]+")
_SOURCE = re.compile(
    r'<source number="(\d+)" title="([^"]*)" page="[^"]*">\n(.*?)\n</source>', re.DOTALL
)
_QUESTION = re.compile(r"<question>\n(.*?)\n</question>", re.DOTALL)
_MESSAGE = re.compile(r"<message>\n(.*?)\n</message>", re.DOTALL)


def tokens(text: str) -> set[str]:
    return {word for word in _TOKEN.findall(text.lower()) if word not in STOP_WORDS}


class FakeEmbedder:
    model_name = "fake-embedding"
    dimensions = 768

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.document_calls: list[int] = []
        self.query_calls: list[str] = []

    def _vector(self, text: str) -> list[float]:
        vector = [0.0] * self.dimensions
        for word in _TOKEN.findall(text.lower()):
            index = int(hashlib.md5(word.encode()).hexdigest(), 16) % self.dimensions
            vector[index] += 1.0
        norm = math.sqrt(sum(value * value for value in vector)) or 1.0
        return [value / norm for value in vector]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        self.document_calls.append(len(texts))
        return [self._vector(text) for text in texts]

    def embed_query(self, text: str) -> list[float]:
        self.query_calls.append(text)
        return self._vector(text)


@dataclass
class LLMCall:
    schema: str
    system_prompt: str
    user_prompt: str


class FakeLLM:
    model_name = "fake-llm"

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.calls: list[LLMCall] = []
        self.plan: dict | None = None  
        self.fail_planner = False

    # ---- helpers for assertions ----
    def calls_for(self, schema: str) -> list[LLMCall]:
        return [call for call in self.calls if call.schema == schema]

    def everything_sent(self) -> str:
        return "\n".join(f"{call.system_prompt}\n{call.user_prompt}" for call in self.calls)

    # ---- the model interface ----
    def generate_json(self, system_prompt, user_prompt, schema, thinking_level=None) -> LLMResult:
        self.calls.append(LLMCall(schema.__name__, system_prompt, user_prompt))
        if schema.__name__ == "Plan":
            payload = self._plan(user_prompt)
        elif schema.__name__ == "ModelAnswer":
            payload = self._answer(user_prompt)
        else:
            raise AssertionError(f"unexpected schema {schema.__name__}")
        return LLMResult(text=json.dumps(payload), tokens_in=100, tokens_out=20)

    def _plan(self, user_prompt: str) -> dict:
        if self.fail_planner:
            raise LLMError("llm_request_failed")
        match = _MESSAGE.search(user_prompt)
        message = match.group(1) if match else ""
        default = {
            "action": "search",
            "standalone_question": message,
            "ticket_title": "",
            "ticket_description": "",
        }
        plan, self.plan = self.plan, None
        return {**default, **(plan or {})}

    def _answer(self, user_prompt: str) -> dict:
        question = _QUESTION.search(user_prompt)
        wanted = tokens(question.group(1)) if question else set()
        best_number, best_score, best_text = None, 0, ""
        for number, _title, content in _SOURCE.findall(user_prompt):
            score = len(wanted & tokens(content))
            if score > best_score:
                best_number, best_score, best_text = number, score, content
        if best_score < 2:
            return {"can_answer": False, "answer": "", "source_numbers": []}
        return {
            "can_answer": True,
            "answer": " ".join(best_text.split())[:300],
            "source_numbers": [int(best_number)],
        }