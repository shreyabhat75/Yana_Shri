"""Exercise the chat API without downloading a model or contacting an external API."""
import io
import json
from collections import OrderedDict

import pytest

import api
from chat_faqs import catalog, find_faq


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setattr(api.limiter, "enabled", False)
    monkeypatch.setattr(api, "_CHAT_CACHE", OrderedDict())
    chunks = [{
        "book": "Lesson", "page": 2, "source": "Lesson, p. 2",
        "text": "The tanpura provides a steady drone for a singer. The tanpura sets a pitch reference.",
    }]
    monkeypatch.setattr(api, "chat_state", dict(chunks=chunks, ready=True, building=False, error=None))
    with api.app.test_client() as test_client:
        yield test_client


def test_all_questions_and_aliases_have_distinct_answers(client, monkeypatch):
    def unexpected(*args, **kwargs):
        pytest.fail("An instant answer should bypass all retrieval and generation")

    monkeypatch.setenv("GEMINI_API_KEY", "test")
    monkeypatch.setitem(api.chat_state, "ready", False)
    monkeypatch.setattr(api, "start_chat_build", unexpected)
    monkeypatch.setattr(api.chatbot, "generate_gemini_answer", unexpected)
    monkeypatch.setattr(api.chatbot, "retrieve", unexpected)
    for item in catalog["faqs"]:
        for phrase in [item["question"], *item["aliases"]]:
            assert find_faq(phrase) is item, phrase
        result = client.post("/chat", json={"question": item["question"]}).get_json()
        assert result["response"] == item["answer"]
        assert result["kind"] == "faq" and not result["used_gemini"]
        assert result["sources"] == item["sources"]


def test_match_complete_question_only():
    assert find_faq("PLEASE explain the RAAGAM!!!") == find_faq("What’s a raga?")
    assert find_faq("Sa′") != find_faq("Sa")
    assert find_faq("What is tala in this recording?") is None
    assert find_faq("Why does my bow bounce?") is None


def test_book_excerpt_with_page_and_no_arbitrary_fallback(client):
    answer = client.post("/chat", json={"message": "What is the tanpura?"}).get_json()
    assert answer["kind"] == "book"
    assert "\n\n- The tanpura" in answer["response"]
    assert answer["sources"][0]["page"] == 2
    for question in ["What is the capital of France?", "What is the tanpura battery life?"]:
        missing = client.post("/chat", json={"message": question}).get_json()
        assert missing["no_context"] and not missing["sources"]
        assert "tanpura" not in missing["response"]


def test_generation_preserves_markdown_and_caches_success(client, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test")
    calls = []

    def generate(request, timeout):
        calls.append(timeout)
        assert "test" not in request.full_url
        answer = "```markdown\r\n**Drone**\r\n\r\n1. Tune\r\n2. Listen\r\n\r\n• Match Sa\r\n```"
        candidate = {"content": {"parts": [{"text": answer}]}}
        return io.BytesIO(json.dumps({"candidates": [candidate]}).encode())

    monkeypatch.setattr(api.chatbot.urllib.request, "urlopen", generate)
    for q in ["What is the tanpura?", " WHAT is the   tanpura? "]:
        result = client.post("/chat", json={"message": q}).get_json()
        assert result["used_gemini"]
        assert result["response"] == "**Drone**\n\n1. Tune\n2. Listen\n\n- Match Sa"
    assert calls == [5]


def test_model_timeout_uses_book_once_without_caching_failure(client, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test")
    calls = []

    def timeout_error(*args, **kwargs):
        calls.append(kwargs["timeout"])
        raise TimeoutError

    monkeypatch.setattr(api.chatbot.urllib.request, "urlopen", timeout_error)
    result = client.post("/chat", json={"message": "Describe a tanpura."}).get_json()
    assert calls == [5]
    assert result["kind"] == "book" and not result["used_gemini"]
    assert not api._CHAT_CACHE


@pytest.mark.parametrize("payload", [{}, ["x"], {"message": 5}, {"message": " \t"}, {"message": "x" * 2001}])
def test_invalid_chat_input(client, payload):
    assert client.post("/chat", json=payload).status_code == 400
