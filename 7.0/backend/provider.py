"""Future model boundary only. No transport, credentials, registration or fallback."""
from dataclasses import dataclass
from typing import Literal, Protocol


@dataclass(frozen=True)
class ModelRequest:
    project_id: str
    stage: str
    input_sha256: str
    payload: bytes  # existing engine request, no provider-specific rewriting
    model: str
    reasoning_effort: str | None
    token_budget: int | None


@dataclass(frozen=True)
class ModelResult:
    input_sha256: str
    invocation_id: str
    response: bytes  # untrusted until the original stage verifies it
    input_tokens: int | None
    output_tokens: int | None
    cached_input_tokens: int | None


class ProviderError(Exception):
    """Sanitized errors only. The caller must preserve the last valid checkpoint."""
    def __init__(self, code: Literal["unavailable", "auth", "timeout", "budget", "invalid_response"]):
        self.code = code
        super().__init__(code)


class ModelProvider(Protocol):
    def submit(self, request: ModelRequest) -> ModelResult:
        """Return a bound result or raise ProviderError. No automatic fallback."""
        ...
