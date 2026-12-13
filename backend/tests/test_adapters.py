"""S3-09, S3-11: the same checks for every adapter, and Gemini's details and key safety.

Gemini is replaced by recorded answers with made-up data; nothing here uses the network.
"""

import json
import logging

import httpx
import pytest

from app.config import BACKEND_DIR, build_config
from app.gateway.adapters import get_adapter
from app.gateway.adapters.fake import FakeAdapter, fill
from app.gateway.adapters.gemini import GeminiAdapter
from app.gateway.adapters.lm_studio import LMStudioAdapter
from app.gateway.routes import Route, load_routes
from app.gateway.types import (
    InvalidRequest,
    ModelError,
    ModelGone,
    ModelRequest,
    ModelTurn,
    QuotaUsedUp,
    RateLimited,
    Refused,
    ToolCall,
    ToolResult,
    ToolSpec,
    Transient,
    UserText,
)

KEY = "test-key-that-must-never-show"
TOOL = ToolSpec(
    "stock_level",
    "Stock of one item",
    {"type": "object", "properties": {"item": {"type": "string"}}, "required": ["item"]},
)
SCHEMA = {
    "type": "object",
    "properties": {"pieces": {"type": "integer"}, "sentence": {"type": "string"}},
    "required": ["pieces", "sentence"],
}
QUESTION = UserText("How many toy blocks are there?")
ANSWER = {"pieces": 37, "sentence": "There are 37 toy blocks."}

USAGE = {
    "total_input_tokens": 120,
    "total_cached_tokens": 20,
    "total_output_tokens": 30,
    "total_thought_tokens": 12,
    "total_tokens": 162,
}
THOUGHT = {"type": "thought", "signature": "c2lnbmVk", "summary": []}
CALL = {
    "type": "function_call",
    "id": "fc_1",
    "name": "stock_level",
    "arguments": {"item": "toy blocks"},
    "signature": "YWxzbyBzaWduZWQ=",
}


def recorded(status: str, *steps: dict) -> dict:
    return {"id": "", "status": status, "steps": [THOUGHT, *steps], "usage": USAGE}


def said(text: str) -> dict:
    return {"type": "model_output", "content": [{"type": "text", "text": text}]}


def local(finish: str = "stop", **message) -> dict:
    """An answer as LM Studio writes it."""
    said = {"role": "assistant", "content": ""} | message
    return {
        "id": "chatcmpl-1",
        "object": "chat.completion",
        "choices": [{"index": 0, "finish_reason": finish, "message": said}],
        "usage": {"prompt_tokens": 120, "completion_tokens": 42, "total_tokens": 162},
    }


LOCAL_CALL = {
    "id": "365174485",
    "type": "function",
    "function": {"name": "stock_level", "arguments": '{"item": "toy blocks"}'},
}
LOCAL = {
    "text": local(content="There are 37."),
    "tool": local("tool_calls", tool_calls=[LOCAL_CALL]),
    "structured": local(content=json.dumps(ANSWER)),
}
RECORDED = {
    "text": recorded("completed", said("There are 37.")),
    "tool": recorded("requires_action", CALL),
    "structured": recorded("completed", said(json.dumps(ANSWER))),
}


def route(provider: str, model: str | None = None) -> Route:
    names = {"gemini": "routes.json", "local_lm_studio": "lm_studio_routes.json"}
    data = load_routes(BACKEND_DIR / "models_data" / names.get(provider, "fake_routes.json"))
    entry = next(r for r in data.tiers["standard"] if model in (None, r.model))
    return Route(
        provider_key=provider,
        provider=data.providers[provider],
        model=entry.model,
        thinking=entry.thinking,
        prices=data.models[entry.model],
    )


class Google:
    """Answers like the real service, or like LM Studio, and keeps what it was sent."""

    def __init__(self) -> None:
        self.answers: list = []
        self.requests: list[httpx.Request] = []

    def handle(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        status, body = answer
        if isinstance(body, dict):
            return httpx.Response(status, json=body)
        return httpx.Response(status, text=body)

    def body(self, index: int = -1) -> dict:
        return json.loads(self.requests[index].content)


@pytest.fixture
def google(app, ctx, monkeypatch) -> Google:
    server = Google()
    monkeypatch.setitem(app.config, "GEMINI_API_KEY", KEY)
    monkeypatch.setattr(
        GeminiAdapter,
        "_client",
        lambda self, seconds: httpx.Client(transport=httpx.MockTransport(server.handle)),
    )
    return server


@pytest.fixture
def lm_studio(app, ctx, monkeypatch) -> Google:
    server = Google()
    monkeypatch.setattr(
        LMStudioAdapter,
        "_client",
        lambda self, seconds: httpx.Client(transport=httpx.MockTransport(server.handle)),
    )
    return server


@pytest.fixture(params=["fake", "gemini", "local_lm_studio"])
def provider(request, google, lm_studio, monkeypatch):
    """An adapter that will answer in the way the test asks for."""

    def prepare(kind: str):
        if request.param == "gemini":
            google.answers = [(200, RECORDED[kind])]
        elif request.param == "local_lm_studio":
            lm_studio.answers = [(200, LOCAL[kind])]
        else:
            answers = {
                "text": "There are 37.",
                "tool": [("stock_level", {"item": "toy blocks"})],
                "structured": ANSWER,
            }
            monkeypatch.setattr(FakeAdapter, "script", staticmethod(lambda r, _: answers[kind]))
        to = route(request.param)
        return get_adapter(to.provider.adapter), to

    return prepare


def ask(**changes) -> ModelRequest:
    base = {"tier": "standard", "system": "You keep a toy shop.", "messages": (QUESTION,)}
    return ModelRequest(**(base | changes))


# --- The same for every adapter ----------------------------------------------------------------


def test_text(provider):
    adapter, to = provider("text")

    answer = adapter.answer(ask(), to, seconds=5)

    assert (answer.turn.text, answer.turn.tool_calls, answer.output) == ("There are 37.", (), None)
    assert answer.turn.model == to.model


def test_tool_call(provider):
    adapter, to = provider("tool")

    answer = adapter.answer(ask(tools=(TOOL,), output_schema=SCHEMA), to, seconds=5)

    [call] = answer.turn.tool_calls
    assert (call.name, call.arguments) == ("stock_level", {"item": "toy blocks"})
    assert call.id
    assert answer.output is None


def test_structured_answer_after_a_tool(provider):
    adapter, to = provider("tool")
    request = ask(tools=(TOOL,), output_schema=SCHEMA)
    turn = adapter.answer(request, to, seconds=5).turn
    adapter, to = provider("structured")
    result = ToolResult(turn.model, turn.tool_calls[0], {"pieces": 37})

    answer = adapter.answer(
        ask(tools=(TOOL,), output_schema=SCHEMA, messages=(QUESTION, turn, result)), to, seconds=5
    )

    assert answer.output == ANSWER
    assert answer.turn.tool_calls == ()


def test_usage_is_reported(provider):
    adapter, to = provider("text")

    usage = adapter.answer(ask(), to, seconds=5).usage

    assert usage.tokens_in > 0
    assert usage.tokens_out > 0


# --- Gemini ------------------------------------------------------------------------------------


def test_gemini_gets_the_documented_request(google):
    google.answers = [(200, RECORDED["structured"])]
    to = route("gemini")

    GeminiAdapter().answer(
        ask(tools=(TOOL,), output_schema=SCHEMA, max_output_tokens=500), to, seconds=5
    )

    [request] = google.requests
    assert request.method == "POST"
    assert request.url.path == "/v1beta/interactions"
    assert request.headers["x-goog-api-key"] == KEY
    assert KEY not in str(request.url)
    assert google.body() == {
        "model": to.model,
        "store": False,
        "system_instruction": "You keep a toy shop.",
        "generation_config": {"max_output_tokens": 500, "thinking_level": "low"},
        "input": [{"type": "user_input", "content": QUESTION.text}],
        "tools": [
            {
                "type": "function",
                "name": "stock_level",
                "description": "Stock of one item",
                "parameters": TOOL.parameters,
            }
        ],
        "response_format": {"type": "text", "mime_type": "application/json", "schema": SCHEMA},
    }


def test_geminis_own_steps_go_back_unchanged(google):
    google.answers = [(200, RECORDED["tool"]), (200, RECORDED["structured"])]
    adapter, to = GeminiAdapter(), route("gemini")
    turn = adapter.answer(ask(tools=(TOOL,)), to, seconds=5).turn
    result = ToolResult(turn.model, turn.tool_calls[0], {"pieces": 37})

    adapter.answer(ask(tools=(TOOL,), messages=(QUESTION, turn, result)), to, seconds=5)

    assert google.body()["input"] == [
        {"type": "user_input", "content": QUESTION.text},
        THOUGHT,
        CALL,
        {
            "type": "function_result",
            "name": "stock_level",
            "call_id": "fc_1",
            "result": [{"type": "text", "text": '{"pieces": 37}'}],
        },
    ]


def test_another_models_steps_are_told_as_text(google):
    """A signature counts only for the model that made it."""
    google.answers = [(200, RECORDED["text"])]
    call = ToolCall("x", "stock_level", {"item": "toy blocks"})
    turn = ModelTurn("another-model", None, (call,), raw=[THOUGHT, CALL])
    messages = (QUESTION, turn, ToolResult("another-model", call, {"pieces": 37}))

    GeminiAdapter().answer(ask(messages=messages), route("gemini"), seconds=5)

    assert google.body()["input"] == [
        {"type": "user_input", "content": QUESTION.text},
        {"type": "user_input", "content": 'You used stock_level({"item": "toy blocks"}).'},
        {"type": "user_input", "content": 'Result of stock_level: {"pieces": 37}'},
    ]


def test_thinking_is_counted_as_output(google):
    google.answers = [(200, RECORDED["text"])]

    usage = GeminiAdapter().answer(ask(), route("gemini"), seconds=5).usage

    assert (usage.tokens_in, usage.tokens_cached, usage.tokens_out) == (120, 20, 42)


def problem(code: str, message: str = "made-up message") -> dict:
    return {"error": {"code": code, "message": message}}


@pytest.mark.parametrize(
    ("status", "body", "expected"),
    [
        (400, problem("invalid_request"), InvalidRequest),
        (400, problem("safety"), Refused),
        (400, problem("malformed_function_call"), Transient),
        (401, problem("authentication"), InvalidRequest),
        (402, problem("payment_required"), InvalidRequest),
        (403, problem("permission_denied"), InvalidRequest),
        (404, problem("model_not_found"), ModelGone),
        (429, problem("rate_limit_exceeded"), RateLimited),
        (429, problem("quota_exceeded"), QuotaUsedUp),
        (429, problem("too_many_requests", "limit: 20 requests per day on Free"), QuotaUsedUp),
        (429, problem("too_many_requests", "limit: 5 requests per minute on Free"), RateLimited),
        (500, problem("api_error"), Transient),
        (503, problem("service_unavailable"), Transient),
        (504, problem("deadline_exceeded"), Transient),
        (502, "<html>Bad gateway</html>", Transient),
        (200, "", Transient),
        (200, {"status": "incomplete", "steps": [said("There a")]}, Transient),
        (200, recorded("failed"), Transient),
        (200, recorded("completed"), Transient),
    ],
)
def test_every_error_gets_its_kind_after_one_try(google, status, body, expected):
    google.answers = [(status, body)]

    with pytest.raises(ModelError) as raised:
        GeminiAdapter().answer(ask(), route("gemini"), seconds=5)

    assert type(raised.value) is expected
    assert len(google.requests) == 1


@pytest.mark.parametrize("error", [httpx.ConnectError("no network"), httpx.ReadTimeout("slow")])
def test_no_connection_is_temporary(google, error):
    google.answers = [error]

    with pytest.raises(Transient, match=type(error).__name__):
        GeminiAdapter().answer(ask(), route("gemini"), seconds=5)


@pytest.mark.parametrize("text", ["There are 37.", "[1, 2]", '{"pieces": 3'])
def test_an_answer_that_is_not_the_asked_json_is_temporary_and_paid(google, text):
    google.answers = [(200, recorded("completed", said(text)))]

    with pytest.raises(Transient) as raised:
        GeminiAdapter().answer(ask(output_schema=SCHEMA), route("gemini"), seconds=5)

    assert raised.value.usage.tokens_out == 42


# --- The key -----------------------------------------------------------------------------------


def test_the_testing_environment_never_reads_the_key(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", KEY)

    assert build_config("testing")["GEMINI_API_KEY"] is None


def test_tests_cannot_reach_gemini(app, ctx):
    """Without a key the adapter stops before it opens a connection."""
    with pytest.raises(InvalidRequest, match="GEMINI_API_KEY is not set"):
        GeminiAdapter().answer(ask(), route("gemini"), seconds=5)


@pytest.mark.parametrize(
    "answer",
    [
        (400, problem("invalid_request", f"API key {KEY} is not valid")),
        httpx.ConnectError(f"could not send {KEY}"),
    ],
)
def test_the_key_never_shows_in_an_error_or_a_log(google, caplog, answer):
    google.answers = [answer]

    with caplog.at_level(logging.DEBUG), pytest.raises(ModelError) as raised:
        GeminiAdapter().answer(ask(), route("gemini"), seconds=5)

    logging.getLogger("test").error("failed", exc_info=raised.value)
    shown = f"{raised.value!r} {raised.value.detail} {raised.value.reason} {caplog.text}"
    assert KEY not in shown
    # Neither does an error page that prints the original error
    assert raised.value.__suppress_context__ or raised.value.__context__ is None


# --- LM Studio ---------------------------------------------------------------------------------


def test_lm_studio_gets_a_schema_it_can_force(lm_studio):
    lm_studio.answers = [(200, LOCAL["structured"])]
    to = route("local_lm_studio")

    LMStudioAdapter().answer(ask(output_schema=SCHEMA, max_output_tokens=500), to, seconds=5)

    [request] = lm_studio.requests
    assert str(request.url) == f"{to.provider.url}/chat/completions"
    assert lm_studio.body() == {
        "model": to.model,
        "max_tokens": 500,
        "stream": False,
        "response_format": {
            "type": "json_schema",
            "json_schema": {"name": "answer", "strict": True, "schema": SCHEMA},
        },
        "messages": [
            {"role": "system", "content": "You keep a toy shop."},
            {"role": "user", "content": QUESTION.text},
        ],
    }


def test_with_tools_the_schema_is_told_instead(lm_studio):
    """A forced schema would leave the model no way to ask for a tool."""
    lm_studio.answers = [(200, LOCAL["tool"]), (200, LOCAL["structured"])]
    adapter, to = LMStudioAdapter(), route("local_lm_studio")
    asked = ask(tools=(TOOL,), output_schema=SCHEMA)
    turn = adapter.answer(asked, to, seconds=5).turn
    result = ToolResult(turn.model, turn.tool_calls[0], {"pieces": 37})

    answer = adapter.answer(
        ask(tools=(TOOL,), output_schema=SCHEMA, messages=(QUESTION, turn, result)), to, seconds=5
    )

    assert answer.output == ANSWER
    body = lm_studio.body()
    assert "response_format" not in body
    assert body["tools"][0]["function"]["parameters"] == TOOL.parameters
    assert body["messages"][0]["content"].endswith(json.dumps(SCHEMA))
    assert body["messages"][2:] == [
        {"role": "assistant", "content": None, "tool_calls": [LOCAL_CALL]},
        {"role": "tool", "tool_call_id": "365174485", "content": '{"pieces": 37}'},
    ]


def test_what_the_local_model_thinks_is_left_out(lm_studio):
    text = f"<think>\nHow many? 12?\n</think>\n\n{json.dumps(ANSWER)}"
    lm_studio.answers = [(200, local(content=text))]

    answer = LMStudioAdapter().answer(
        ask(output_schema=SCHEMA), route("local_lm_studio"), seconds=5
    )

    assert answer.output == ANSWER
    assert "think" not in answer.turn.raw["content"]


@pytest.mark.parametrize(
    ("status", "body", "expected"),
    [
        # LM Studio is closed, or the model is still thinking when the time is over
        (0, httpx.ConnectError("refused"), Transient),
        (0, httpx.ReadTimeout("slow"), Transient),
        (404, problem("model_not_found"), ModelGone),
        (400, problem("model_not_found"), ModelGone),
        (400, {"error": "bad schema"}, InvalidRequest),
        (500, problem("crashed"), Transient),
        (200, {"error": "Model was unloaded"}, Transient),
        (200, "", Transient),
        (200, "<html>", Transient),
        (200, local("length", content="There a"), Transient),
        (200, local(content="There are 37."), Transient),
        (200, local(content="[1, 2]"), Transient),
        (
            200,
            local(tool_calls=[{"id": "1", "function": {"name": "stock_level", "arguments": "{"}}]),
            Transient,
        ),
    ],
)
def test_every_local_error_gets_its_kind_after_one_try(lm_studio, status, body, expected):
    lm_studio.answers = [body if isinstance(body, Exception) else (status, body)]

    with pytest.raises(ModelError) as raised:
        LMStudioAdapter().answer(ask(output_schema=SCHEMA), route("local_lm_studio"), seconds=5)

    assert type(raised.value) is expected
    assert len(lm_studio.requests) == 1


def test_tests_cannot_reach_lm_studio(ctx):
    with pytest.raises(InvalidRequest, match="never call a real model"):
        LMStudioAdapter().answer(ask(), route("local_lm_studio"), seconds=5)


# --- The stand-in --------------------------------------------------------------------------------


def test_the_stand_in_asks_every_simple_tool_once_and_then_answers(ctx):
    simple = ToolSpec("all_stock", "All stock", {"type": "object", "properties": {}})
    schema = {
        "type": "object",
        "properties": {
            "headline": {"type": "string"},
            "items": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {"name": {"enum": ["wax", "wick"]}, "why": {"type": "string"}},
                },
            },
        },
    }
    request = ask(tools=(simple, TOOL), output_schema=schema)
    to = route("fake")
    turn = FakeAdapter().answer(request, to, seconds=1).turn
    assert [call.name for call in turn.tool_calls] == ["all_stock"]

    messages = (QUESTION, turn, ToolResult(turn.model, turn.tool_calls[0], {}))
    output = (
        FakeAdapter()
        .answer(ask(messages=messages, tools=(simple,), output_schema=schema), to, seconds=1)
        .output
    )
    assert [entry["name"] for entry in output["items"]] == ["wax", "wick"]
    assert output == fill(schema)
