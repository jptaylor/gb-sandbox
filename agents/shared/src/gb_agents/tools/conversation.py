"""Running tasks for the player. Only agents that talk to a player use these, never a task agent."""

from pipecat.services.llm_service import FunctionCallParams

from gb_agents.tools import not_built


async def start_task(params: FunctionCallParams, job: str, ship: str | None = None) -> None:
    """Start a task that works through a longer job while the conversation carries on.

    Args:
        job: What to do and when to stop, in full. The task agent can't hear the conversation.
        ship: The corp ship to use, by name. Without one, it uses the player's own ship.
    """
    await not_built(params)


async def cancel_task(params: FunctionCallParams, ship: str | None = None) -> None:
    """Cancel a running task.

    Args:
        ship: The corp ship whose task to cancel, by name. Without one, it's the player's own ship.
    """
    await not_built(params)
