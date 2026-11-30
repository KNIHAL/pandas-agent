"""Cost guards: schema trimming, tool-result cap, usage tracking + budget, preview row clamp."""

from types import SimpleNamespace

import pandas as pd
import pytest
from pydantic import BaseModel, Field

from agent_core.context import ConversationContext
from agent_core.gateway_adapter import _strip_titles, tool_spec_from_contract
from agent_core.llm_provider import LLMProvider
from agent_core.loop import AgentLoop, TokenBudgetExceeded
from agent_core.messages import LLMResponse, ToolCallRequest, Usage
from connectors.csv_connector import CSVConnector
from connectors.gateway_adapter import MAX_PREVIEW_ROWS, make_connector_contracts
from connectors.registry import DatasetRegistry
from tool_gateway import ToolGateway
from tool_gateway.contracts import Permission


class Scripted(LLMProvider):
    def __init__(self, responses):
        self._r = list(responses)

    def complete(self, messages, tools=None, *, system=None, max_tokens=4096, temperature=0.0):
        return self._r.pop(0)


class Exec:
    def __init__(self, payload):
        self.payload = payload

    def invoke(self, name, args):
        return SimpleNamespace(success=True, data=self.payload, error=None)


def _call():
    return ToolCallRequest(id="c1", name="t", arguments={})


def _ctx():
    ctx = ConversationContext(system="s")
    ctx.add_user("q")
    return ctx


# --- schema titles ---------------------------------------------------------

def test_strip_titles_removes_annotations_but_keeps_a_property_named_title():
    class Inp(BaseModel):
        title: str = Field(default="x", description="the chart title")
        other_value: int = 1

    stripped = _strip_titles(Inp.model_json_schema())
    assert "title" not in stripped  # schema-level annotation ("Inp") is gone
    assert "title" in stripped["properties"]  # the real property survives
    assert all("title" not in p for p in stripped["properties"].values())


def test_tool_spec_has_no_title_annotations():
    from agent_core.messages import ToolSpec  # noqa: F401 - import check only
    from tool_gateway.contracts import FailureBehavior, ToolContract

    class In(BaseModel):
        a_value: int

    contract = ToolContract(
        name="t", purpose="p", input_schema=In, output_schema=In, permission=Permission.READ_DATA,
        timeout_seconds=1.0, failure_behavior=FailureBehavior.RETURN_ERROR, handler=lambda i: i,
    )
    spec = tool_spec_from_contract(contract)
    assert "title" not in spec.parameters
    assert "title" not in spec.parameters["properties"]["a_value"]


# --- tool result cap -------------------------------------------------------

def test_oversized_tool_result_is_truncated_with_guidance():
    provider = Scripted([LLMResponse(content=None, tool_calls=[_call()]), LLMResponse(content="done")])
    ctx = _ctx()

    AgentLoop(provider, Exec("x" * 20000), max_tool_result_chars=1000).run(ctx)

    tool_msg = [m for m in ctx.history() if m.role.value == "tool"][0]
    assert len(tool_msg.content) < 1300
    assert "truncated" in tool_msg.content and "19000" in tool_msg.content


def test_small_tool_result_is_untouched():
    provider = Scripted([LLMResponse(content=None, tool_calls=[_call()]), LLMResponse(content="done")])
    ctx = _ctx()

    AgentLoop(provider, Exec("small")).run(ctx)

    tool_msg = [m for m in ctx.history() if m.role.value == "tool"][0]
    assert tool_msg.content == "small"


# --- usage + budget --------------------------------------------------------

def test_usage_is_accumulated_across_calls():
    provider = Scripted([
        LLMResponse(content=None, tool_calls=[_call()], usage=Usage(input_tokens=100, output_tokens=10)),
        LLMResponse(content="done", usage=Usage(input_tokens=150, output_tokens=20)),
    ])
    loop = AgentLoop(provider, Exec("ok"))

    loop.run(_ctx())

    assert loop.usage.input_tokens == 250 and loop.usage.output_tokens == 30


def test_budget_stops_a_run_that_keeps_calling_tools():
    provider = Scripted([
        LLMResponse(content=None, tool_calls=[_call()], usage=Usage(input_tokens=900, output_tokens=200)),
        LLMResponse(content="never reached"),
    ])

    with pytest.raises(TokenBudgetExceeded):
        AgentLoop(provider, Exec("ok"), max_total_tokens=1000).run(_ctx())


def test_budget_does_not_block_a_final_answer():
    provider = Scripted([LLMResponse(content="answer", usage=Usage(input_tokens=5000, output_tokens=500))])

    final = AgentLoop(provider, Exec("ok"), max_total_tokens=1000).run(_ctx())

    assert final.content == "answer"


# --- query_data clamp -----------------------------------------------------

def test_query_data_clamps_rows_to_preview_limit(tmp_path):
    pd.DataFrame({"id": range(MAX_PREVIEW_ROWS + 300)}).to_csv(tmp_path / "big.csv", index=False)
    registry = DatasetRegistry()
    registry.register_connector(CSVConnector(tmp_path))
    gw = ToolGateway(granted_permissions=set(Permission))
    for c in make_connector_contracts(registry):
        gw.register(c)

    result = gw.invoke("query_data", {"source": "csv", "entity": "big.csv", "limit": 100000})

    assert result.success
    assert result.data.row_count == MAX_PREVIEW_ROWS if hasattr(result.data, "row_count") else result.data["row_count"] == MAX_PREVIEW_ROWS
