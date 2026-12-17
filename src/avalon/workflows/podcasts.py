import asyncio
from pathlib import Path

import yaml

from avalon.workflows.podcasts_base import start_creation

DEBUG_MODE = False


async def main() -> None:
    with Path("~/.avalon/workflows/podcasts.yaml").expanduser().open() as config_file:
        workflow_config = yaml.safe_load(config_file)
    await start_creation(workflow_config, debug_mode=DEBUG_MODE)


def debug_run():
    from avalon.client import AvalonClient
    from avalon.workflows.execution_manager import WorkflowExecutionManager

    wfe = WorkflowExecutionManager(AvalonClient(agent_key="podcast"))
    wfe.run_workflow(callback=main, chat_title="Boulevard Podcasts", workflow_key="podcasts", payload=None)

# DEBUG_MODE = True
if __name__ == "__main__":
    debug_run()
    # if DEBUG_MODE:
    #     debug_run()
    # else:
    #     asyncio.run(main())
