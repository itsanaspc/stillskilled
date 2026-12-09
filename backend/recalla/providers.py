import json
from http.client import HTTPException
from time import monotonic
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

MAX_HTTP_BODY = 160_000


class ProviderFailure(Exception):
    """Provider errors carry a safe operational category only."""


class RejectRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def post_json(url, headers, body, timeout):
    request = Request(
        url,
        data=json.dumps(body, ensure_ascii=True).encode(),
        headers={"Accept": "application/json", "Content-Type": "application/json", **headers},
        method="POST",
    )
    deadline = monotonic() + timeout
    try:
        with build_opener(ProxyHandler({}), RejectRedirect()).open(
            request, timeout=timeout
        ) as response:
            data = bytearray()
            while True:
                if monotonic() >= deadline:
                    raise ProviderFailure("timeout")
                chunk = response.read1(min(8192, MAX_HTTP_BODY + 1 - len(data)))
                if not chunk:
                    return json.loads(data)
                data.extend(chunk)
                if len(data) > MAX_HTTP_BODY:
                    raise ProviderFailure("invalid_response")
    except HTTPError as error:
        error.close()
        category = {401: "authentication", 403: "authentication", 429: "quota", 408: "timeout"}.get(
            error.code, "upstream"
        )
        raise ProviderFailure(category) from None
    except (TimeoutError, URLError, OSError, HTTPException) as error:
        timed_out = isinstance(error, TimeoutError) or isinstance(
            getattr(error, "reason", None), TimeoutError
        )
        raise ProviderFailure("timeout" if timed_out else "unreachable") from None
    except (ValueError, RecursionError):
        raise ProviderFailure("invalid_response") from None


def gemini(provider, instruction, prompt, tokens, timeout):
    model = provider.model
    options = {
        "maxOutputTokens": tokens,
        "responseMimeType": "application/json",
        "temperature": 0.3,
    }
    result = post_json(
        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
        {"x-goog-api-key": provider.key},
        {
            "systemInstruction": {"parts": [{"text": instruction}]},
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": options,
        },
        timeout,
    )
    return "".join(
        part.get("text", "")
        for part in result["candidates"][0]["content"]["parts"]
        if not part.get("thought")
    )


def chat_messages(instruction, prompt):
    return [{"role": "system", "content": instruction}, {"role": "user", "content": prompt}]


def groq(provider, instruction, prompt, tokens, timeout):
    body = {
        "model": provider.model,
        "messages": chat_messages(instruction, prompt),
        "max_completion_tokens": tokens,
        "response_format": {"type": "json_object"},
        "stream": False,
    }
    if provider.model.startswith("openai/gpt-oss-"):
        body["reasoning_effort"] = "low"
    result = post_json(
        "https://api.groq.com/openai/v1/chat/completions",
        {"Authorization": f"Bearer {provider.key}"},
        body,
        timeout,
    )
    return result["choices"][0]["message"]["content"]


def ollama(provider, instruction, prompt, tokens, timeout):
    result = post_json(
        provider.base_url.rstrip("/") + "/api/chat",
        {},
        {
            "model": provider.model,
            "messages": chat_messages(instruction, prompt),
            "stream": False,
            "format": "json",
            "options": {"num_predict": tokens, "temperature": 0.3},
        },
        timeout,
    )
    return result["message"]["content"]


ADAPTERS = {"gemini": gemini, "groq": groq, "ollama": ollama}


def clean_text(value, maximum):
    if not isinstance(value, str):
        return ""
    value = value.replace("\r\n", "\n").replace("\r", "\n")
    return "".join(
        char
        for char in value
        if char in "\n\t"
        or (ord(char) >= 32 and not 0xD800 <= ord(char) <= 0xDFFF and not 0x7F <= ord(char) <= 0x9F)
    ).strip()[:maximum]


def generate(provider, instruction, prompt, tokens, timeout, *, challenge=False):
    try:
        raw = ADAPTERS[provider.name](provider, instruction, prompt, tokens, timeout)
        decoded = json.loads(raw)
        text = clean_text(decoded["text"], 6000)
        if not text:
            raise ProviderFailure("invalid_response")
        if not challenge:
            return {"text": text}
        exercise = clean_text(decoded["exercise"], 1800)
        explanation = clean_text(decoded["explanation"], 2500)
        if not exercise or not explanation:
            raise ProviderFailure("invalid_response")
        return {
            "text": "Try this informal exercise before revealing the suggested explanation.",
            "exercise": exercise,
            "explanation": explanation,
        }
    except (KeyError, IndexError, TypeError, ValueError, AttributeError, RecursionError):
        raise ProviderFailure("invalid_response") from None
