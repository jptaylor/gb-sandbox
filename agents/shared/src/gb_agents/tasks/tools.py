"""What a task agent can do. The voice and text agents run the same tasks, so they share this."""

from typing import Literal

from pipecat.services.llm_service import FunctionCallParams

from gb_agents.tools import not_built
from gb_agents.tools.game import plot_route, ship_status, trade


async def finish(
    params: FunctionCallParams, outcome: Literal["completed", "failed"], summary: str
) -> None:
    """End this task and report back to the player's agent.

    Args:
        outcome: Whether the job was done.
        summary: What happened, in a sentence or two.
    """
    await not_built(params)


TOOLS = [ship_status, plot_route, trade, finish]
