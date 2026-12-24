"""What the text agent can do."""

from gb_agents.tools.conversation import cancel_task, start_task
from gb_agents.tools.game import plot_route, ship_status, trade

TOOLS = [ship_status, plot_route, trade, start_task, cancel_task]
