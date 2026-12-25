"""AEGIS trusted-host SDK. Do not expose Gateway.resolve to untrusted agents."""
from .gateway import Call, Gateway, assess
from .llm import Ollama

__all__ = ["Call", "Gateway", "Ollama", "assess"]
