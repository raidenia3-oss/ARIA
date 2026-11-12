"""AI Router - multi-provider AI gateway with automatic failover."""
import json
import os
import socket
import time
from dataclasses import dataclass
from typing import Optional, Dict, List, AsyncGenerator
import httpx

from backend.eventlog import EventLog, now_ms


@dataclass
class ProviderConfig:
    name: str
    base_url: str
    api_key_env: str
    model: str
    timeout: float = 30.0
    priority: int = 0
    enabled_without_key: bool = False

    @property
    def enabled(self) -> bool:
        return bool(os.environ.get(self.api_key_env)) or self.enabled_without_key


class AIRouter:
    # Health probe cache a NIVEL DE CLASE: se comparte entre instancias.
    _health_cache: Dict[str, bool] = {}
    _health_probed_at: float = 0.0
    _health_source: str = "unavailable"

    def __init__(
        self,
        state_file: str = "ai_router_state.json",
        event_log: Optional[EventLog] = None,
    ):
        self.state_file = state_file
        self.state = self._load_state()
        self._state = self.state  # alias para tests existentes
        self.event_log = event_log
        self.providers: Dict[str, ProviderConfig] = {}
        for p in self.default_providers():
            self.providers[p.name] = p
        self._providers = list(self.providers.values())  # alias para tests existentes
        self._health_ttl: float = 60.0  # segundos entre sondeos

    def _load_state(self) -> dict:
        if not os.path.exists(self.state_file):
            return {"scores": {}, "last_failures": {}, "circuit_until": {}}
        try:
            with open(self.state_file, "r") as f:
                return json.load(f)
        except Exception:
            return {"scores": {}, "last_failures": {}, "circuit_until": {}}

    def _save_state(self):
        try:
            with open(self.state_file, "w") as f:
                json.dump(self.state, f, indent=2)
        except Exception:
            pass

    @staticmethod
    def default_providers() -> List[ProviderConfig]:
        jan_base_url = os.environ.get("JAN_BASE_URL", "http://localhost:1337/v1")
        jan_model = os.environ.get("JAN_MODEL", "gemma-3-1b-it")
        jan_timeout = float(os.environ.get("JAN_TIMEOUT", "60.0"))
        jan_priority = int(os.environ.get("JAN_PRIORITY", "0"))
        return [
            ProviderConfig("groq", "https://api.groq.com/openai/v1", "GROQ_API_KEY", "llama-3.3-70b-versatile", 15.0, 1),
            ProviderConfig("mistral", "https://api.mistral.ai/v1", "MISTRAL_API_KEY", "mistral-small-latest", 20.0, 2),
            ProviderConfig("deepseek", "https://api.deepseek.com/v1", "DEEPSEEK_API_KEY", "deepseek-chat", 30.0, 3),
            ProviderConfig("openrouter", "https://openrouter.ai/api/v1", "OPENROUTER_API_KEY", "mistralai/mistral-7b-instruct", 30.0, 4),
            ProviderConfig("gemini", "https://generativelanguage.googleapis.com/v1beta", "GEMINI_API_KEY", "gemini-2.0-flash", 30.0, 5),
            ProviderConfig("nvidia", "https://integrate.api.nvidia.com/v1", "NVIDIA_API_KEY", "meta/llama-3.1-70b-instruct", 30.0, 6),
            ProviderConfig("zai", "https://api.z.ai/v1", "ZAI_API_KEY", "glm-4-plus", 30.0, 7),
            ProviderConfig("local-ollama", "http://localhost:11434/v1", "", "qwen3:4b", 30.0, 0, True),
            ProviderConfig("jan", jan_base_url, "", jan_model, jan_timeout, jan_priority, True),
        ]

    def _get_provider_order(self, context: Optional[dict] = None) -> List[ProviderConfig]:
        now = time.time()
        providers = [p for p in self.providers.values() if p.enabled]
        # Excluir proveedores con circuito abierto (circuit_until en el futuro).
        providers = [
            p for p in providers
            if self.state.get("circuit_until", {}).get(p.name, 0) <= now
        ]
        # Excluir proveedores marcados como no saludables en el cache de sondeo.
        providers = [p for p in providers if self._health_cache.get(p.name, True)]
        providers.sort(key=lambda p: p.priority)
        return providers

    def _record_success(self, provider: str):
        self.state["scores"][provider] = self.state["scores"].get(provider, 0) + 1
        self.state["last_failures"].pop(provider, None)
        self.state["circuit_until"].pop(provider, None)
        self._save_state()

    def _record_failure(self, provider: str, error: str):
        self.state["scores"][provider] = max(-10, self.state["scores"].get(provider, 0) - 1)
        self.state["last_failures"][provider] = error
        self.state["circuit_until"][provider] = 0
        self._save_state()

    def _log_event(self, kind: str, **fields: object) -> None:
        if self.event_log is None:
            return
        try:
            self.event_log.append(kind, **fields)
        except Exception:
            pass

    def _probe_provider(self, provider: ProviderConfig) -> bool:
        """Sonda la salud de un proveedor: prueba conexion TCP al host:puerto."""
        try:
            from urllib.parse import urlparse
            parsed = urlparse(provider.base_url)
            host = parsed.hostname or "localhost"
            port = parsed.port or (443 if parsed.scheme == "https" else 80)
            with socket.create_connection((host, port), timeout=3.0):
                return True
        except OSError:
            return False

    def prime_health(self) -> None:
        """Fuerza un sondeo completo de todos los proveedores."""
        self.probe_once(force=True)

    def probe_once(self, force: bool = False) -> None:
        """Sonda la salud de todos los proveedores una vez.

        Si `force` es False y estamos dentro del TTL, reusa el cache.
        Los resultados se cachean en `_health_cache` y se usa para excluir
        proveedores caidos del orden de peticiones.
        """
        now = time.time()
        if not force and self._health_probed_at > 0 and (now - self._health_probed_at) < self._health_ttl:
            return  # dentro del TTL, no repetir

        previous = dict(self._health_cache)
        self._health_cache = {}
        any_measured = False
        for provider in self.providers.values():
            healthy = self._probe_provider(provider)
            self._health_cache[provider.name] = healthy
            if healthy:
                any_measured = True

        # Emitir eventos de sonda solo cuando cambia la disponibilidad.
        if self.event_log is not None:
            for name, healthy in self._health_cache.items():
                was_healthy = previous.get(name)
                if was_healthy is None or was_healthy != healthy:
                    self._log_event(
                        "provider.probe",
                        provider=name,
                        available=healthy,
                        outcome="ok" if healthy else "error",
                        error=None if healthy else "unreachable",
                        data_source="measured",
                    )

        self._health_probed_at = now
        self._health_source = "measured" if any_measured else "unavailable"

    def health_snapshot(self) -> dict:
        """Retorna un dict con el origen de datos y el estado de cada proveedor."""
        if self._health_probed_at == 0:
            self.probe_once(force=True)
        return {
            "data_source": self._health_source,
            "probed_at": self._health_probed_at,
            "providers": {name: bool(self._health_cache.get(name, True)) for name in self.providers},
        }

    async def generate_response(
        self,
        prompt: str,
        context: Optional[dict] = None,
        system_prompt: Optional[str] = None,
        max_tokens: int = 1024,
        temperature: float = 0.7,
    ) -> AsyncGenerator[str, None]:
        providers = self._get_provider_order(context)
        session_id = (context or {}).get("session_id") if context else None
        attempted: List[str] = []
        last_error = None
        start_ms = now_ms()
        for provider in providers:
            attempted.append(provider.name)
            try:
                chunks: List[str] = []
                async for chunk in self._call_provider(provider, prompt, context, system_prompt, max_tokens, temperature):
                    chunks.append(chunk)
                    yield chunk
                full_text = "".join(chunks)
                latency_ms = round(now_ms() - start_ms, 3)
                self._record_success(provider.name)
                self._log_event(
                    "routing.decision",
                    session_id=session_id,
                    provider=provider.name,
                    model=provider.model,
                    latency_ms=latency_ms,
                    tokens=None,
                    cost_usd=None,
                    outcome="ok",
                    data_source="measured",
                    unmeasured=["tokens", "cost_usd"],
                    attempted=attempted,
                )
                return
            except Exception as e:
                last_error = str(e)
                self._record_failure(provider.name, last_error)
                self._log_event(
                    "routing.provider_error",
                    session_id=session_id,
                    provider=provider.name,
                    error=last_error,
                    data_source="measured",
                )
                continue
        latency_ms = round(now_ms() - start_ms, 3)
        self._log_event(
            "routing.decision",
            session_id=session_id,
            provider="none",
            model=None,
            latency_ms=latency_ms,
            tokens=None,
            cost_usd=None,
            outcome="error",
            error=last_error or "all providers failed",
            data_source="measured",
            unmeasured=["tokens", "cost_usd"],
            attempted=attempted,
        )
        yield f"[All providers failed. Last error: {last_error}]"

    async def _call_provider(self, provider: ProviderConfig, prompt, context, system_prompt, max_tokens, temperature):
        if provider.name == "local-ollama":
            async for chunk in self._call_ollama(provider, prompt, system_prompt, max_tokens, temperature):
                yield chunk
        elif provider.name == "gemini":
            async for chunk in self._call_gemini(provider, prompt, system_prompt, max_tokens, temperature):
                yield chunk
        else:
            async for chunk in self._call_openai_compatible(provider, prompt, system_prompt, max_tokens, temperature):
                yield chunk

    async def _call_openai_compatible(self, provider, prompt, system_prompt, max_tokens, temperature):
        api_key = os.environ.get(provider.api_key_env, "") if provider.api_key_env else ""
        headers = {"Content-Type": "application/json"}
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"
        body = {
            "model": provider.model,
            "messages": [],
            "max_tokens": max_tokens,
            "temperature": temperature,
        }
        if system_prompt:
            body["messages"].append({"role": "system", "content": system_prompt})
        body["messages"].append({"role": "user", "content": prompt})
        async with httpx.AsyncClient(timeout=provider.timeout) as client:
            resp = await client.post(f"{provider.base_url}/chat/completions", headers=headers, json=body)
            resp.raise_for_status()
            data = resp.json()
            content = data["choices"][0]["message"]["content"]
            chunk_size = 50
            for i in range(0, len(content), chunk_size):
                yield content[i:i+chunk_size]

    async def _call_gemini(self, provider, prompt, system_prompt, max_tokens, temperature):
        api_key = os.environ.get(provider.api_key_env, "")
        body = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"maxOutputTokens": max_tokens, "temperature": temperature},
        }
        if system_prompt:
            body["systemInstruction"] = {"parts": [{"text": system_prompt}]}
        url = f"{provider.base_url}/models/{provider.model}:generateContent?key={api_key}"
        async with httpx.AsyncClient(timeout=provider.timeout) as client:
            resp = await client.post(url, json=body)
            resp.raise_for_status()
            data = resp.json()
            content = data["candidates"][0]["content"]["parts"][0]["text"]
            chunk_size = 50
            for i in range(0, len(content), chunk_size):
                yield content[i:i+chunk_size]

    async def _call_ollama(self, provider, prompt, system_prompt, max_tokens, temperature):
        body = {
            "model": provider.model,
            "prompt": prompt,
            "stream": True,
            "options": {"num_predict": max_tokens, "temperature": temperature},
        }
        if system_prompt:
            body["system"] = system_prompt
        async with httpx.AsyncClient(timeout=provider.timeout) as client:
            async with client.stream("POST", f"{provider.base_url}/api/generate", json=body) as resp:
                resp.raise_for_status()
                async for line in resp.aiter_lines():
                    if not line:
                        continue
                    try:
                        data = json.loads(line)
                        if "response" in data:
                            yield data["response"]
                    except json.JSONDecodeError:
                        continue
