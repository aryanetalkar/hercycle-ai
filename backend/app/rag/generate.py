"""Prompt construction, Gemini/Groq generation, and backend citation verification."""

from pathlib import Path
import re

from google import genai
from google.genai import errors as genai_errors
from google.genai import types

from groq import Groq, APIStatusError, APITimeoutError, APIConnectionError


INSUFFICIENT_INFO_MESSAGE = (
    "The medical knowledge library does not cover this question well enough to give a "
    "reliable answer. Please consult a qualified healthcare professional for guidance."
)

OUT_OF_DOMAIN_MESSAGE = (
    "I'm HerCycle, a menstrual and reproductive health assistant. "
    "I can help with questions about periods, menstrual health, symptoms, "
    "and reproductive wellness."
)

CITATION_PATTERN = re.compile(r"\[S(\d+)\]")


class GenerationError(Exception):
    """Raised when text generation fails."""


def load_system_prompt(language: str = "en") -> str:
    """Load system prompt template for the given language, falling back to English."""
    prompts_root = Path(__file__).resolve().parent / "prompts"
    target = prompts_root / language / "system.txt"

    if not target.exists():
        target = prompts_root / "en" / "system.txt"

    return target.read_text(encoding="utf-8").format(language=language)


def build_user_prompt(
    kept_chunks: list[dict],
    question: str,
    user_records_text: str = "",
    chat_history: list[dict] | None = None,
) -> str:
    """Assemble strictly separated prompt blocks: MEDICAL_SOURCES, USER_RECORDS, QUESTION."""

    source_lines = []

    for chunk in kept_chunks:
        meta = chunk["metadata"]
        label = chunk["label"]
        title = meta.get("title", "Unknown")
        page = meta.get("page", "?")

        source_lines.append(
            f"[{label}] (Title: {title}, Page: {page})\n{chunk['text']}"
        )

    blocks = [
        "MEDICAL_SOURCES:\n"
        + ("\n\n".join(source_lines) if source_lines else "None")
    ]

    if user_records_text.strip():
        blocks.append("USER_RECORDS:\n" + user_records_text.strip())

    if chat_history:
        history_lines = [
            f"{m['role'].upper()}: {m['content']}"
            for m in chat_history
        ]

        blocks.append("RECENT_HISTORY:\n" + "\n".join(history_lines))

    blocks.append("QUESTION:\n" + question.strip())

    return "\n\n---\n\n".join(blocks)


def verify_citations(
    answer_text: str,
    kept_chunks: list[dict],
    allow_records_only: bool = False,
) -> tuple[str, list[dict], str]:
    """Strip unmatched [Sn] markers and build source cards from stored metadata."""

    valid_by_num = {
        str(i): c
        for i, c in enumerate(kept_chunks, start=1)
    }

    cited_nums: list[str] = []

    def _replace_marker(match: re.Match) -> str:
        num = match.group(1)

        if num in valid_by_num:
            if num not in cited_nums:
                cited_nums.append(num)

            return f"[S{num}]"

        return ""

    cleaned = CITATION_PATTERN.sub(
        _replace_marker,
        answer_text or "",
    ).strip()

    cleaned = re.sub(r" {2,}", " ", cleaned)

    if not cited_nums and not allow_records_only:
        return INSUFFICIENT_INFO_MESSAGE, [], "insufficient"

    sources: list[dict] = []

    for num in cited_nums:
        chunk = valid_by_num[num]
        meta = chunk["metadata"]

        sources.append(
            {
                "label": f"S{num}",
                "document_id": meta.get("document_id"),
                "title": meta.get("title") or "Untitled Document",
                "publisher": meta.get("publisher") or "Unknown Publisher",
                "source_url": meta.get("source_url") or "",
                "publication_year": meta.get("publication_year"),
                "page": meta.get("page"),
            }
        )

    return cleaned, sources, "ok"


def generate_grounded_answer(
    api_key: str,
    model: str,
    system_prompt: str,
    user_prompt: str,
    client=None,
    timeout_seconds: float = 60.0,
    provider: str = "gemini",
    groq_api_key: str = "",
) -> str:
    """Generate a grounded answer using Gemini or Groq."""

    selected_provider = (provider or "gemini").strip().lower()

    # --------------------------------------------------
    # GROQ GENERATION
    # --------------------------------------------------

    if selected_provider == "groq":

        if not (groq_api_key or "").strip() and client is None:
            raise GenerationError("GROQ_API_KEY is not configured.")

        ai_client = client or Groq(
            api_key=groq_api_key,
            timeout=timeout_seconds,
        )

        try:
            response = ai_client.chat.completions.create(
                model=model,
                messages=[
                    {
                        "role": "system",
                        "content": system_prompt,
                    },
                    {
                        "role": "user",
                        "content": user_prompt,
                    },
                ],
                max_completion_tokens=1200,
            )

            answer = (
                response.choices[0].message.content or ""
            ).strip()

            if not answer:
                raise GenerationError(
                    "Groq returned an empty response."
                )

            return answer

        except APIStatusError as exc:
            status = getattr(exc, "status_code", None)

            if status in (401, 403):
                raise GenerationError(
                    "Invalid or unauthorized GROQ_API_KEY."
                ) from exc

            if status == 404:
                raise GenerationError(
                    f"Chat model '{model}' not found on Groq."
                ) from exc

            if status == 429:
                raise GenerationError(
                    "Groq quota or rate limit exceeded. Please try again later."
                ) from exc

            raise GenerationError(
                f"Groq request failed ({status})."
            ) from exc

        except APITimeoutError as exc:
            raise GenerationError(
                "Groq request timed out. Please try again."
            ) from exc

        except APIConnectionError as exc:
            raise GenerationError(
                "Groq generation service is unavailable."
            ) from exc

        except GenerationError:
            raise

        except Exception as exc:
            if (
                "timed out" in str(exc).lower()
                or "timeout" in type(exc).__name__.lower()
            ):
                raise GenerationError(
                    "Groq request timed out. Please try again."
                ) from exc

            raise GenerationError(
                "Groq generation service unavailable."
            ) from exc

    # --------------------------------------------------
    # VALIDATE PROVIDER
    # --------------------------------------------------

    if selected_provider != "gemini":
        raise GenerationError(
            "Unsupported LLM_PROVIDER. Choose 'gemini' or 'groq'."
        )

    # --------------------------------------------------
    # EXISTING GEMINI GENERATION
    # --------------------------------------------------

    if not (api_key or "").strip() and client is None:
        raise GenerationError(
            "GEMINI_API_KEY is not configured."
        )

    ai_client = client or genai.Client(
        api_key=api_key,
        http_options=types.HttpOptions(
            timeout=int(timeout_seconds * 1000)
        ),
    )

    try:
        response = ai_client.models.generate_content(
            model=model,
            contents=user_prompt,
            config=types.GenerateContentConfig(
                system_instruction=system_prompt,
                temperature=0.2,
            ),
        )

        text = (response.text or "").strip()

        if not text:
            raise GenerationError(
                "Gemini returned an empty response."
            )

        return text

    except genai_errors.APIError as exc:
        status = getattr(exc, "code", None)

        if status in (401, 403):
            raise GenerationError(
                "Invalid or unauthorized GEMINI_API_KEY."
            ) from exc

        if status == 404:
            raise GenerationError(
                f"Chat model '{model}' not found."
            ) from exc

        if status == 429:
            raise GenerationError(
                "Gemini quota exceeded. Please try again later."
            ) from exc

        raise GenerationError(
            f"Gemini request failed ({status})."
        ) from exc

    except TimeoutError as exc:
        raise GenerationError(
            "Gemini request timed out. Please try again."
        ) from exc

    except GenerationError:
        raise

    except Exception as exc:
        if (
            "timed out" in str(exc).lower()
            or "timeout" in type(exc).__name__.lower()
        ):
            raise GenerationError(
                "Gemini request timed out. Please try again."
            ) from exc

        raise GenerationError(
            "Gemini generation service unavailable."
        ) from exc
