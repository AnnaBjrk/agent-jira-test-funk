#!/usr/bin/env python
"""
Startup script for Support Automation with MCP.

This script starts both the MCP server (for JIRA tools) and the main
support automation polling service.

Usage:
    python start.py              # Start both MCP server and main service
    python start.py --mcp        # Start only the MCP server
    python start.py --agent      # Start only the agent (assumes MCP server is running)
    python start.py --docker     # Start MCP server in Docker, then agent locally
"""

import logging
import shutil
import signal
import subprocess
import sys
import time

from support_automation.logging_config import configure_logging

configure_logging()
logger = logging.getLogger(__name__)

# Track subprocesses for cleanup
processes = []


def signal_handler(sig, frame):
    """Handle Ctrl+C gracefully."""
    logger.info("\nShutting down...")
    for proc in processes:
        if proc.poll() is None:  # Process is still running
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
    sys.exit(0)


def is_docker_available() -> bool:
    """Check if Docker is available on this system."""
    return shutil.which("docker") is not None


def is_container_running(name: str) -> bool:
    """Check if a Docker container is running."""
    try:
        result = subprocess.run(
            ["docker", "inspect", "-f", "{{.State.Running}}", name],
            capture_output=True,
            text=True,
        )
        return result.stdout.strip() == "true"
    except Exception:
        return False


def start_mcp_server_docker():
    """Start the MCP server using Docker Compose."""
    logger.info("Starting MCP server in Docker...")

    if not is_docker_available():
        logger.error("Docker is not installed or not in PATH")
        return None

    # Check if already running
    if is_container_running("jira-mcp-server"):
        logger.info("MCP server container already running")
        return "existing"

    # Build and start with docker compose
    proc = subprocess.run(
        ["docker", "compose", "up", "-d", "--build"],
        capture_output=True,
        text=True,
    )

    if proc.returncode != 0:
        logger.error(f"Failed to start Docker container:\n{proc.stderr}")
        return None

    # Wait for container to be healthy
    logger.info("Waiting for container to be ready...")
    for _ in range(30):
        if is_container_running("jira-mcp-server"):
            logger.info("MCP server container started on port 8081")
            return "started"
        time.sleep(1)

    logger.error("Container did not become ready in time")
    return None


def stop_mcp_server_docker():
    """Stop the Docker MCP server."""
    logger.info("Stopping MCP server container...")
    subprocess.run(["docker", "compose", "down"], capture_output=True)


def start_mcp_server():
    """Start the MCP server as a subprocess."""
    logger.info("Starting MCP server...")

    proc = subprocess.Popen(
        [sys.executable, "-m", "support_automation.mcp_server"],
        stdout=None,  # Inherit stdout for live output
        stderr=None,  # Inherit stderr for live output
    )
    processes.append(proc)

    # Give it a moment to start
    time.sleep(2)

    if proc.poll() is not None:
        # Process died
        logger.error("MCP server failed to start")
        return None

    logger.info("MCP server started on port 8081")
    return proc


def start_agent():
    """Start the main support automation agent."""
    logger.info("Starting support automation agent...")

    proc = subprocess.Popen(
        [sys.executable, "-m", "support_automation"],
        stdout=None,  # Inherit stdout for live output
        stderr=None,  # Inherit stderr for live output
    )
    processes.append(proc)
    return proc


def main():
    """Main entry point."""
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)

    # Parse simple command line args
    args = sys.argv[1:]

    mcp_only = "--mcp" in args
    agent_only = "--agent" in args
    use_docker = "--docker" in args

    print("=" * 60)
    print("  SUPPORT AUTOMATION WITH MCP")
    print("=" * 60)
    print()

    if mcp_only:
        # Just run MCP server (blocking)
        logger.info("Starting MCP server only...")
        from support_automation.mcp_server import main as mcp_main

        mcp_main()
        return

    if agent_only:
        # Just run agent (assumes MCP server is already running)
        logger.info("Starting agent only (MCP server should be running)...")
        from support_automation.__main__ import main as agent_main

        agent_main()
        return

    # Start MCP server (Docker or subprocess)
    if use_docker:
        result = start_mcp_server_docker()
        if not result:
            logger.error("Failed to start MCP server in Docker. Exiting.")
            sys.exit(1)
        mcp_proc = None  # No subprocess to track in Docker mode
    else:
        mcp_proc = start_mcp_server()
        if not mcp_proc:
            logger.error("Failed to start MCP server. Exiting.")
            sys.exit(1)

    # Wait a bit for MCP server to be fully ready
    time.sleep(1)

    # Start the agent
    agent_proc = start_agent()

    print()
    print("=" * 60)
    if use_docker:
        print("  MCP server (Docker) + Agent running. Press Ctrl+C to stop.")
    else:
        print("  Both services running. Press Ctrl+C to stop.")
    print("=" * 60)
    print()

    # Wait for either process to exit
    try:
        while True:
            # Check if MCP server died (only if running as subprocess)
            if mcp_proc is not None and mcp_proc.poll() is not None:
                logger.error("MCP server stopped unexpectedly")
                break

            # Check if agent died
            if agent_proc.poll() is not None:
                logger.info("Agent stopped")
                break

            time.sleep(1)
    except KeyboardInterrupt:
        pass

    # Cleanup
    if use_docker:
        stop_mcp_server_docker()
    signal_handler(None, None)


if __name__ == "__main__":
    main()
