"""Groq Cloud API wrapper for Text, Vision (unseen images), and Whisper STT.

Includes:
- Langfuse Cloud tracing (compatible no-op when keys are unset)
- Custom Prometheus LLM metrics (latency histogram, input/output tokens, error counts)
- Strict JSON extraction helper (handles fenced JSON and <think> tags)
"""

from __future__ import annotations

import base64
import io
import json
import logging
import re
import time
from typing import Any

from app.config import settings
from app.metrics import LLM_ERRORS_TOTAL, LLM_REQUEST_DURATION, LLM_TOKENS_TOTAL

logger = logging.getLogger(__name__)


class LLMNotConfiguredError(RuntimeError):
    """Raised when GROQ_API_KEY is missing — we never silently fake live AI results."""


class LLMRateLimitError(RuntimeError):
    """Raised when Groq free-tier rate limits (HTTP 429) are hit."""


class LLMCallError(RuntimeError):
    """Raised on upstream LLM API errors."""


def extract_json(raw: str) -> dict[str, Any]:
    """Extract a JSON object cleanly from LLM output (tolerates code fences & <think> blocks)."""
    cleaned = re.sub(r"<think>[\s\S]*?</think>", "", raw or "", flags=re.IGNORECASE).strip()
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    try:
        parsed = json.loads(cleaned)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start != -1 and end != -1 and end > start:
        return json.loads(cleaned[start : end + 1])
    raise ValueError(f"Could not parse JSON object from LLM output: {cleaned[:200]}")


class LLMService:
    """Unified Groq client with Langfuse tracing and Prometheus instrumentation."""

    def __init__(self) -> None:
        self._groq: Any = None
        self._langfuse: Any = None
        self._init_langfuse()

    def _init_langfuse(self) -> None:
        if not settings.langfuse_configured:
            return
        try:
            from langfuse import Langfuse

            self._langfuse = Langfuse(
                public_key=settings.langfuse_public_key,
                secret_key=settings.langfuse_secret_key,
                host=settings.langfuse_host,
            )
            logger.info("Langfuse tracing initialized (%s).", settings.langfuse_host)
        except Exception as exc:
            logger.warning("Langfuse init skipped: %s", exc)
            self._langfuse = None

    def _get_groq(self) -> Any:
        if not settings.groq_configured:
            raise LLMNotConfiguredError(
                "GROQ_API_KEY is not configured. Add your free key from https://console.groq.com "
                "into backend/.env to enable live unseen image recognition, AI chat, and voice STT."
            )
        if self._groq is None:
            from groq import Groq

            self._groq = Groq(api_key=settings.groq_api_key)
        return self._groq

    def _record_usage(self, response: Any) -> tuple[int, int]:
        usage = getattr(response, "usage", None)
        if not usage:
            return 0, 0
        prompt_tokens = int(getattr(usage, "prompt_tokens", 0) or 0)
        completion_tokens = int(getattr(usage, "completion_tokens", 0) or 0)
        if prompt_tokens:
            LLM_TOKENS_TOTAL.labels(type="input").inc(prompt_tokens)
        if completion_tokens:
            LLM_TOKENS_TOTAL.labels(type="output").inc(completion_tokens)
        return prompt_tokens, completion_tokens

    def _trace(
        self,
        name: str,
        model: str,
        input_summary: str,
        output_text: str,
        prompt_tokens: int,
        completion_tokens: int,
        latency_s: float,
    ) -> None:
        if self._langfuse is None:
            return
        try:
            usage_details = {"input": prompt_tokens, "output": completion_tokens}
            # Langfuse v3/v4 SDK (OpenTelemetry observation API)
            if hasattr(self._langfuse, "start_as_current_observation"):
                with self._langfuse.start_as_current_observation(
                    name=name,
                    as_type="generation",
                    model=model,
                    input=input_summary[:2000],
                    metadata={"latency_s": round(latency_s, 3)},
                ) as gen:
                    gen.update(
                        output=output_text[:4000],
                        usage_details=usage_details,
                    )
                self._langfuse.flush()
            elif hasattr(self._langfuse, "start_as_current_generation"):
                with self._langfuse.start_as_current_generation(
                    name=name,
                    model=model,
                    input=input_summary[:2000],
                    metadata={"latency_s": round(latency_s, 3)},
                ) as gen:
                    gen.update(
                        output=output_text[:4000],
                        usage_details=usage_details,
                    )
                self._langfuse.flush()
            # Langfuse v2 SDK fallback
            elif hasattr(self._langfuse, "trace"):
                trace = self._langfuse.trace(
                    name=name, metadata={"model": model, "latency_s": round(latency_s, 3)}
                )
                trace.generation(
                    name=name,
                    model=model,
                    input=input_summary[:2000],
                    output=output_text[:4000],
                    usage=usage_details,
                )
        except Exception as exc:
            logger.debug("Langfuse trace skipped: %s", exc)

    def _classify_error(self, exc: Exception) -> Exception:
        status = getattr(exc, "status_code", None)
        msg = str(exc)
        if status == 429 or "rate_limit" in msg.lower() or "429" in msg:
            LLM_ERRORS_TOTAL.labels(status="429").inc()
            retry_match = re.search(r"try again in\s+([0-9]+(?:\.[0-9]+)?[hms](?:[0-9]+(?:\.[0-9]+)?[hms])*)", msg, re.IGNORECASE)
            if retry_match:
                return LLMRateLimitError(
                    f"Daily AI quota reached across free models. Next limit resets in {retry_match.group(1)} — please continue then."
                )
            return LLMRateLimitError(
                "Groq free-tier rate limit reached. Please wait a few seconds and try again."
            )
        label = str(status) if status else type(exc).__name__
        LLM_ERRORS_TOTAL.labels(status=label).inc()
        return LLMCallError(f"AI service error: {msg}")

    def _is_rate_limit_error(self, exc: Exception) -> bool:
        status = getattr(exc, "status_code", None)
        msg = str(exc).lower()
        return status == 429 or "rate_limit" in msg or "429" in msg

    def _fallback_models(self, primary_model: str) -> list[str]:
        candidates = [primary_model, "openai/gpt-oss-120b", settings.groq_vision_model]
        seen: list[str] = []
        for m in candidates:
            if m and m not in seen:
                seen.append(m)
        return seen

    def chat_text(
        self,
        messages: list[dict[str, Any]],
        *,
        model: str | None = None,
        temperature: float = 0.25,
        max_tokens: int = 1200,
        json_mode: bool = False,
        trace_name: str = "groq-text",
    ) -> str:
        client = self._get_groq()
        primary = model or settings.groq_model
        models_to_try = self._fallback_models(primary)
        last_exc: Exception | None = None

        for chosen_model in models_to_try:
            kwargs: dict[str, Any] = {
                "model": chosen_model,
                "messages": messages,
                "temperature": temperature,
                "max_tokens": max_tokens,
            }
            if json_mode:
                kwargs["response_format"] = {"type": "json_object"}
            # Reduce hidden thinking overhead on GPT-OSS reasoning models so regional scripts never truncate
            if chosen_model.startswith("openai/gpt-oss"):
                kwargs["reasoning_effort"] = "low"

            t0 = time.perf_counter()
            try:
                response = client.chat.completions.create(**kwargs)
                latency = time.perf_counter() - t0
                LLM_REQUEST_DURATION.observe(latency)
                text = (response.choices[0].message.content or "").strip()
                in_tok, out_tok = self._record_usage(response)
                self._trace(
                    trace_name,
                    chosen_model,
                    str(messages[-1].get("content", "")),
                    text,
                    in_tok,
                    out_tok,
                    latency,
                )
                return text
            except LLMNotConfiguredError:
                raise
            except Exception as exc:
                last_exc = exc
                LLM_REQUEST_DURATION.observe(time.perf_counter() - t0)
                # Retry once without strict json_object if a model rejects or truncates JSON validation
                if json_mode and (
                    "response_format" in str(exc).lower() or "json_validate_failed" in str(exc).lower()
                ):
                    kwargs.pop("response_format", None)
                    return self.chat_text(
                        messages,
                        model=chosen_model,
                        temperature=temperature,
                        max_tokens=max(max_tokens, 2400),
                        json_mode=False,
                        trace_name=trace_name,
                    )
                if self._is_rate_limit_error(exc) and chosen_model != models_to_try[-1]:
                    logger.warning(
                        "Groq model '%s' hit 429 rate limit; failing over to next model.",
                        chosen_model,
                    )
                    continue
                raise self._classify_error(exc) from exc

        raise self._classify_error(last_exc or RuntimeError("All Groq fallback models exhausted"))

    def analyze_image(
        self,
        image_bytes: bytes,
        mime_type: str,
        prompt: str,
        *,
        system_prompt: str = "",
        max_tokens: int = 1400,
        trace_name: str = "groq-vision",
    ) -> str:
        """Analyze any new, unseen waste photo directly via Groq Multimodal Vision."""
        client = self._get_groq()
        chosen_model = settings.groq_vision_model
        b64 = base64.b64encode(image_bytes).decode("utf-8")
        data_url = f"data:{mime_type};base64,{b64}"

        messages: list[dict[str, Any]] = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append(
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {"type": "image_url", "image_url": {"url": data_url}},
                ],
            }
        )

        t0 = time.perf_counter()
        try:
            response = client.chat.completions.create(
                model=chosen_model,
                messages=messages,
                temperature=0.15,
                max_tokens=max_tokens,
            )
            latency = time.perf_counter() - t0
            LLM_REQUEST_DURATION.observe(latency)
            text = (response.choices[0].message.content or "").strip()
            in_tok, out_tok = self._record_usage(response)
            self._trace(trace_name, chosen_model, prompt[:500], text, in_tok, out_tok, latency)
            return text
        except LLMNotConfiguredError:
            raise
        except Exception as exc:
            LLM_REQUEST_DURATION.observe(time.perf_counter() - t0)
            raise self._classify_error(exc) from exc

    def transcribe_audio(
        self,
        audio_bytes: bytes,
        filename: str,
        language: str | None = None,
    ) -> str:
        """Transcribe multilingual speech audio using Groq Whisper."""
        client = self._get_groq()
        chosen_model = settings.groq_whisper_model
        audio_file = io.BytesIO(audio_bytes)
        audio_file.name = filename or "voice.webm"

        kwargs: dict[str, Any] = {
            "file": audio_file,
            "model": chosen_model,
            "response_format": "text",
        }
        if language and language in ("en", "te", "hi", "ta", "kn"):
            kwargs["language"] = language

        t0 = time.perf_counter()
        try:
            result = client.audio.transcriptions.create(**kwargs)
            latency = time.perf_counter() - t0
            LLM_REQUEST_DURATION.observe(latency)
            text = result if isinstance(result, str) else getattr(result, "text", "")
            self._trace("groq-whisper-stt", chosen_model, f"audio:{filename} ({len(audio_bytes)}B)", text, 0, 0, latency)
            return (text or "").strip()
        except LLMNotConfiguredError:
            raise
        except Exception as exc:
            LLM_REQUEST_DURATION.observe(time.perf_counter() - t0)
            raise self._classify_error(exc) from exc


llm_service = LLMService()
