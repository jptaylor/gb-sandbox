"""Tools that more than one agent uses. Each is written once, here, and agents pick from them.

Every tool here is a placeholder: it has a real name, arguments and docstring, but does nothing.
"""

from pipecat.services.llm_service import FunctionCallParams


async def not_built(params: FunctionCallParams) -> None:
    """What every placeholder answers."""
    await params.result_callback({"error": "This tool isn't built yet."})
