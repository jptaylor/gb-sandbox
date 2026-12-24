"""Playing the game. The player's agent and its task agents both use these."""

from typing import Literal

from pipecat.services.llm_service import FunctionCallParams

from gb_agents.tools import not_built


async def ship_status(params: FunctionCallParams) -> None:
    """Look up the ship's sector, warp power, cargo, fighters and shields."""
    await not_built(params)


async def plot_route(
    params: FunctionCallParams, destination: int, avoid: list[int] | None = None
) -> None:
    """Find the shortest route from the ship's sector to another one. The ship doesn't move.

    Args:
        destination: The sector to reach.
        avoid: Sectors the route must not pass through.
    """
    await not_built(params)


# region trade
async def trade(
    params: FunctionCallParams,
    side: Literal["buy", "sell"],
    commodity: str,
    quantity: int,
    price_limit: int | None = None,
) -> None:
    """Buy a commodity from the port in the ship's sector, or sell one to it.

    Args:
        side: Whether to buy or sell.
        commodity: The commodity's name, such as "quantum foam".
        quantity: How many units to trade.
        price_limit: The worst price to accept for each unit. Without one, any price will do.
    """
    await not_built(params)


# endregion trade
