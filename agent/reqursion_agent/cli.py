import argparse
import asyncio
import json
import logging
import os
from pathlib import Path

import httpx

from reqursion_agent.client import ReqursionAgentClient
from reqursion_agent.executor import execute

log = logging.getLogger("reqursion-agent")

async def run(config, interval):
    client = ReqursionAgentClient.from_env()
    targets = json.loads(Path(config).read_text())["targets"]
    await client.heartbeat()
    while True:
        try:
            job = await client.poll_next_job()
            if not job:
                await asyncio.sleep(interval)
                continue
            await client.mark_running(job["id"], job["attempt_count"])
            try:
                result = await execute(job, targets)
            except (ValueError, httpx.HTTPError) as exc:
                await client.mark_failed(job["id"], job["attempt_count"], type(exc).__name__ + ": replay could not complete")
                continue
            await client.submit_result(job["id"], result)
            log.info("Completed job %s", job["id"])
        except (httpx.HTTPError, ValueError, KeyError) as exc:
            log.warning("Agent request failed (%s)", type(exc).__name__)
            await asyncio.sleep(interval)

def main():
    parser = argparse.ArgumentParser(prog="reqursion-agent")
    sub = parser.add_subparsers(dest="command", required=True)
    start = sub.add_parser("start")
    start.add_argument("--config", required=True, help="Local JSON file containing approved targets")
    start.add_argument("--interval", type=float, default=3)
    sub.add_parser("login", help="Check the token supplied in REQURSION_AGENT_TOKEN")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO)
    if args.command == "login":
        print(asyncio.run(ReqursionAgentClient.from_env().heartbeat()))
    else:
        if args.interval <= 0:
            parser.error("interval must be positive")
        try:
            asyncio.run(run(args.config, args.interval))
        except KeyboardInterrupt:
            pass

if __name__ == "__main__":
    main()
