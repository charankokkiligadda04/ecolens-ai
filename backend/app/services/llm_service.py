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
import urllib.error
import urllib.parse
import urllib.request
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
    """Extract a JSON object cleanly from LLM output (tolerates code fences, trailing commas & <think> blocks)."""
    cleaned = re.sub(r"<think>[\s\S]*?</think>", "", raw or "", flags=re.IGNORECASE).strip()
    # Handle truncated/unclosed <think> block safely
    if cleaned.lower().startswith("<think>") and "{" in cleaned:
        cleaned = cleaned[cleaned.find("{") :]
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
        snippet = cleaned[start : end + 1]
        try:
            return json.loads(snippet)
        except json.JSONDecodeError:
            # Strip trailing commas before } or ] (common LLM glitch)
            fixed = re.sub(r",\s*([}\]])", r"\1", snippet)
            return json.loads(fixed)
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
        candidates = [primary_model, settings.groq_vision_model, "openai/gpt-oss-20b"]
        seen: list[str] = []
        for m in candidates:
            if m and m not in seen:
                seen.append(m)
        return seen

    def _openai_compat_call(
        self,
        *,
        provider: str,
        endpoint: str,
        api_key: str,
        model: str,
        messages: list[dict[str, Any]],
        temperature: float = 0.2,
        max_tokens: int = 1600,
        json_mode: bool = False,
        trace_name: str = "fallback",
    ) -> str:
        """Pure-stdlib OpenAI-compatible HTTP client for Mistral & OpenRouter free failover."""
        payload: dict[str, Any] = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max(max_tokens, 900),
        }
        if json_mode:
            payload["response_format"] = {"type": "json_object"}
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
            "Accept": "application/json",
        }
        if provider == "openrouter":
            headers["HTTP-Referer"] = "https://ecolens-ai-six.vercel.app"
            headers["X-Title"] = "EcoLens AI"

        req = urllib.request.Request(
            endpoint,
            data=json.dumps(payload).encode("utf-8"),
            headers=headers,
            method="POST",
        )
        t0 = time.perf_counter()
        try:
            with urllib.request.urlopen(req, timeout=25) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            LLM_REQUEST_DURATION.observe(time.perf_counter() - t0)
            body = ""
            try:
                body = exc.read().decode("utf-8", errors="ignore").replace(api_key, "***")[:200]
            except Exception:
                pass
            if exc.code == 429:
                LLM_ERRORS_TOTAL.labels(status=f"{provider}_429").inc()
                raise LLMRateLimitError(f"{provider.title()} free-tier rate limit reached.") from exc
            LLM_ERRORS_TOTAL.labels(status=f"{provider}_{exc.code}").inc()
            raise LLMCallError(f"{provider.title()} API error ({exc.code}): {body}") from exc
        except Exception as exc:
            LLM_REQUEST_DURATION.observe(time.perf_counter() - t0)
            LLM_ERRORS_TOTAL.labels(status=f"{provider}_error").inc()
            raise LLMCallError(f"{provider.title()} request failed: {exc}") from exc

        latency = time.perf_counter() - t0
        LLM_REQUEST_DURATION.observe(latency)
        choices = data.get("choices") or []
        text = str((choices[0].get("message") or {}).get("content") or "").strip() if choices else ""
        usage = data.get("usage") or {}
        in_tok = int(usage.get("prompt_tokens") or 0)
        out_tok = int(usage.get("completion_tokens") or 0)
        if in_tok:
            LLM_TOKENS_TOTAL.labels(type="input").inc(in_tok)
        if out_tok:
            LLM_TOKENS_TOTAL.labels(type="output").inc(out_tok)
        self._trace(trace_name, f"{provider}:{model}", str(messages[-1].get("content", ""))[:400], text, in_tok, out_tok, latency)
        return text

    def _run_external_fallbacks(
        self,
        *,
        messages: list[dict[str, Any]],
        prompt: str,
        system_prompt: str,
        image_bytes: bytes | None = None,
        mime_type: str = "image/jpeg",
        temperature: float = 0.2,
        max_tokens: int = 1600,
        json_mode: bool = False,
        trace_name: str = "fallback",
    ) -> str | None:
        """Try free external failover providers in order: Gemini -> Mistral -> OpenRouter."""
        attempts: list[tuple[str, Any]] = []
        if settings.gemini_configured:
            attempts.append(
                (
                    f"gemini:{settings.gemini_model}",
                    lambda: self._gemini_generate(
                        prompt=prompt,
                        system_prompt=system_prompt,
                        image_bytes=image_bytes,
                        mime_type=mime_type,
                        temperature=temperature,
                        max_tokens=max_tokens,
                        json_mode=json_mode,
                        trace_name=f"{trace_name}-gemini",
                    ),
                )
            )
        if settings.mistral_configured:
            attempts.append(
                (
                    f"mistral:{settings.mistral_model}",
                    lambda: self._openai_compat_call(
                        provider="mistral",
                        endpoint="https://api.mistral.ai/v1/chat/completions",
                        api_key=settings.mistral_api_key,
                        model=settings.mistral_model,
                        messages=messages,
                        temperature=temperature,
                        max_tokens=max_tokens,
                        json_mode=json_mode,
                        trace_name=f"{trace_name}-mistral",
                    ),
                )
            )
        if settings.openrouter_configured:
            attempts.append(
                (
                    f"openrouter:{settings.openrouter_model}",
                    lambda: self._openai_compat_call(
                        provider="openrouter",
                        endpoint="https://openrouter.ai/api/v1/chat/completions",
                        api_key=settings.openrouter_api_key,
                        model=settings.openrouter_model,
                        messages=messages,
                        temperature=temperature,
                        max_tokens=max_tokens,
                        json_mode=json_mode,
                        trace_name=f"{trace_name}-openrouter",
                    ),
                )
            )
        if not attempts:
            return None
        from app.services.resilience import get_circuit_breaker

        last_exc: Exception | None = None
        for label, fn in attempts:
            breaker = get_circuit_breaker(f"llm:{label.split(':')[0]}", failure_threshold=5, recovery_timeout=30.0)
            if not breaker.allow():
                logger.warning("Fallback provider '%s' skipped (circuit open).", label)
                continue
            try:
                logger.warning("Failing over to free provider '%s'.", label)
                result = fn()
                breaker.record_success()
                return result
            except Exception as exc:
                breaker.record_failure()
                last_exc = exc
                logger.warning("Fallback provider '%s' failed: %s", label, exc)
                continue
        if last_exc:
            raise last_exc
        return None

    def _gemini_generate(
        self,
        *,
        prompt: str,
        system_prompt: str = "",
        image_bytes: bytes | None = None,
        mime_type: str = "image/jpeg",
        temperature: float = 0.2,
        max_tokens: int = 1600,
        json_mode: bool = False,
        trace_name: str = "gemini-fallback",
    ) -> str:
        """Pure-stdlib Google Gemini API fallback (zero extra packages, 0 MB extra Render RAM)."""
        if not settings.gemini_configured:
            raise LLMNotConfiguredError("GEMINI_API_KEY is not configured.")

        model = settings.gemini_model.strip() or "gemini-2.5-flash"
        key_q = urllib.parse.quote(settings.gemini_api_key, safe="")
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key_q}"

        parts: list[dict[str, Any]] = [{"text": prompt}]
        if image_bytes is not None:
            parts.append(
                {
                    "inline_data": {
                        "mime_type": mime_type or "image/jpeg",
                        "data": base64.b64encode(image_bytes).decode("ascii"),
                    }
                }
            )

        gen_cfg: dict[str, Any] = {
            "temperature": temperature,
            "maxOutputTokens": max(max_tokens, 1400),
        }
        if json_mode:
            gen_cfg["responseMimeType"] = "application/json"

        payload: dict[str, Any] = {
            "contents": [{"role": "user", "parts": parts}],
            "generationConfig": gen_cfg,
        }
        if system_prompt:
            payload["systemInstruction"] = {"parts": [{"text": system_prompt}]}

        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        t0 = time.perf_counter()
        try:
            with urllib.request.urlopen(req, timeout=25) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            LLM_REQUEST_DURATION.observe(time.perf_counter() - t0)
            body = ""
            try:
                body = exc.read().decode("utf-8", errors="ignore").replace(settings.gemini_api_key, "***")[:220]
            except Exception:
                pass
            if exc.code == 429:
                LLM_ERRORS_TOTAL.labels(status="gemini_429").inc()
                raise LLMRateLimitError("Both Groq and Gemini free-tier rate limits were reached. Please retry in a few seconds.") from exc
            LLM_ERRORS_TOTAL.labels(status=f"gemini_{exc.code}").inc()
            raise LLMCallError(f"Gemini API error ({exc.code}): {body}") from exc
        except Exception as exc:
            LLM_REQUEST_DURATION.observe(time.perf_counter() - t0)
            LLM_ERRORS_TOTAL.labels(status="gemini_error").inc()
            raise LLMCallError(f"Gemini request failed: {exc}") from exc

        latency = time.perf_counter() - t0
        LLM_REQUEST_DURATION.observe(latency)
        cands = data.get("candidates") or []
        text = ""
        if cands:
            cparts = (cands[0].get("content") or {}).get("parts") or []
            text = "".join(str(p.get("text") or "") for p in cparts).strip()
        usage = data.get("usageMetadata") or {}
        in_tok = int(usage.get("promptTokenCount") or 0)
        out_tok = int(usage.get("candidatesTokenCount") or 0)
        if in_tok:
            LLM_TOKENS_TOTAL.labels(type="input").inc(in_tok)
        if out_tok:
            LLM_TOKENS_TOTAL.labels(type="output").inc(out_tok)
        self._trace(trace_name, model, prompt[:500], text, in_tok, out_tok, latency)
        return text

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
                if self._is_rate_limit_error(exc) and (
                    settings.gemini_configured
                    or settings.mistral_configured
                    or settings.openrouter_configured
                ):
                    sys_parts = [str(m.get("content", "")) for m in messages if m.get("role") == "system"]
                    user_parts = [
                        f"{m.get('role', 'user').upper()}: {m.get('content', '')}"
                        for m in messages
                        if m.get("role") != "system"
                    ]
                    fb_res = self._run_external_fallbacks(
                        messages=messages,
                        prompt="\n\n".join(user_parts),
                        system_prompt="\n".join(sys_parts),
                        temperature=temperature,
                        max_tokens=max_tokens,
                        json_mode=json_mode,
                        trace_name=trace_name,
                    )
                    if fb_res is not None:
                        return fb_res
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
        prefer_fallback: bool = False,
    ) -> str:
        """Analyze any new, unseen waste photo directly via Groq Multimodal Vision (with external fallback)."""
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

        if prefer_fallback and (
            settings.gemini_configured
            or settings.mistral_configured
            or settings.openrouter_configured
        ):
            fb_res = self._run_external_fallbacks(
                messages=messages,
                prompt=prompt,
                system_prompt=system_prompt,
                image_bytes=image_bytes,
                mime_type=mime_type,
                temperature=0.15,
                max_tokens=max_tokens,
                json_mode=True,
                trace_name=trace_name,
            )
            if fb_res is not None:
                return fb_res

        client = self._get_groq()
        chosen_model = settings.groq_vision_model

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
            if self._is_rate_limit_error(exc) and (
                settings.gemini_configured
                or settings.mistral_configured
                or settings.openrouter_configured
            ):
                fb_res = self._run_external_fallbacks(
                    messages=messages,
                    prompt=prompt,
                    system_prompt=system_prompt,
                    image_bytes=image_bytes,
                    mime_type=mime_type,
                    temperature=0.15,
                    max_tokens=max_tokens,
                    json_mode=True,
                    trace_name=trace_name,
                )
                if fb_res is not None:
                    return fb_res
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
