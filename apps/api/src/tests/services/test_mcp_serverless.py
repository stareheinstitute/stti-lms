"""On Vercel nothing starts the MCP session manager at boot."""

import httpx

from src.services.mcp.server import MCPASGIApp, build_mcp_session_manager


async def test_requests_are_answered_without_a_startup_run(monkeypatch):
    monkeypatch.setenv("STTIHUB_SERVERLESS", "true")
    app = MCPASGIApp(build_mcp_session_manager())
    ping = {"jsonrpc": "2.0", "id": 1, "method": "ping"}
    headers = {"Accept": "application/json, text/event-stream"}

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://localhost") as client:
        first = await client.post("/mcp", json=ping, headers=headers)
        second = await client.post("/mcp", json=ping, headers=headers)

    assert (first.status_code, second.status_code) == (200, 200)
    assert second.json()["result"] == {}
