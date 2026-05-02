"""
eRx Platform — Orchestrator entry point.

Watches MongoDB Change Streams for inbound eRx orders and
routes them through the LangGraph StateGraph.
"""

from __future__ import annotations

import asyncio

from shared.db import init_db, close_db
from shared.logging import configure_logging

log = configure_logging("orchestrator")


async def main() -> None:
    db = await init_db()
    log.info("orchestrator.started")

    try:
        # TODO: Watch orders collection Change Stream for new orders
        # async with db["orders"].watch([{"$match": {"operationType": "insert"}}]) as stream:
        #     async for change in stream:
        #         order_id = str(change["documentKey"]["_id"])
        #         log.info("orchestrator.order_received", order_id=order_id)
        #         asyncio.create_task(run_workflow(order_id))
        log.info("orchestrator.waiting", note="Change Stream watcher not yet implemented")
        await asyncio.sleep(3600)  # placeholder
    finally:
        await close_db()


if __name__ == "__main__":
    asyncio.run(main())
