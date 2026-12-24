"""The lists of tools in the docs, and the rules that keep them right."""

from typing import Literal, TypedDict

import pytest
from pipecat.services.llm_service import FunctionCallParams

from tools_page import AGENTS, page, summary


async def dock(params: FunctionCallParams, bay: Literal["a", "b"], wait: int = 5) -> None:
    """Dock the ship.

    Args:
        bay: Where to dock.
        wait: How long to wait.
    """


def test_a_shared_tool_is_listed_once_with_its_arguments() -> None:
    text = page({"Voice": [dock], "Text": [], "Tasks": [dock]})
    assert "| [`dock`](#dock) | Yes |  | Yes |" in text
    assert text.count("## `dock`") == 1
    assert "| `bay` | `a` or `b` | Yes | Where to dock. |" in text
    assert "| `wait` | integer | No, default `5` | How long to wait. |" in text


def test_an_agent_lists_its_own_tools_and_links_to_the_rest() -> None:
    assert "| [`dock`](/agents/tools#dock) | Dock the ship. |" in summary([dock])


def test_an_agent_cannot_list_the_same_tool_twice() -> None:
    with pytest.raises(ValueError, match="Voice lists dock twice"):
        page({"Voice": [dock, dock]})


def test_two_tools_cannot_share_a_name() -> None:
    async def other(params: FunctionCallParams) -> None:
        """Something else."""

    other.__name__ = "dock"
    with pytest.raises(ValueError, match="Two different tools are called dock"):
        page({"Voice": [dock], "Tasks": [other]})


def test_an_argument_needs_a_meaning() -> None:
    async def jump(params: FunctionCallParams, sector: int) -> None:
        """Jump."""

    with pytest.raises(ValueError, match="jump doesn't say what sector is"):
        page({"Voice": [jump]})


def test_a_tool_needs_a_docstring() -> None:
    async def jump(params: FunctionCallParams) -> None: ...

    with pytest.raises(ValueError, match="jump has no docstring"):
        page({"Voice": [jump]})


def test_an_argument_with_fields_is_refused_rather_than_half_shown() -> None:
    class Deal(TypedDict):
        price: int

    async def sell(params: FunctionCallParams, deals: list[Deal]) -> None:
        """Sell.

        Args:
            deals: What to sell.
        """

    with pytest.raises(ValueError, match="sell: deals has fields of its own"):
        page({"Voice": [sell]})


def test_a_docstring_cannot_add_html() -> None:
    async def jump(params: FunctionCallParams) -> None:
        """Jump to <sector>, or `<any>`."""

    assert "Jump to &lt;sector>, or `<any>`." in page({"Voice": [jump]})


def test_every_agent_tool_can_be_documented() -> None:
    assert page(AGENTS)
