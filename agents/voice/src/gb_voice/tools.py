"""What the voice agent can do."""

from typing import Literal

from pipecat.services.llm_service import FunctionCallParams

from gb_agents.tools import not_built
from gb_agents.tools.conversation import cancel_task, start_task
from gb_agents.tools.game import plot_route, ship_status, trade


async def set_volume(
    params: FunctionCallParams, volume: Literal["quieter", "louder", "mute", "unmute"]
) -> None:
    """Change how loud the agent's voice is.

    Args:
        volume: What to change it to.
    """
    await not_built(params)


TOOLS = [ship_status, plot_route, trade, start_task, cancel_task, set_volume]
