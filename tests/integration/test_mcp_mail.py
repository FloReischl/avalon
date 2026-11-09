
"""Manueller Integrationstest gegen den laufenden Avalon-MCP-Server."""

import asyncio
import json
import os

import pytest

from app.mcp.security import bearer_token_for_agent
from avalon_client import AvalonClient

BASE_URL = "http://192.168.178.60:8095"
MESSAGE_ID = "1878841908482608973"

pytestmark = pytest.mark.integration


def test_get_mail_body_over_real_mcp_backend():
    if os.getenv("AVALON_RUN_MAIL_MCP_TEST") != "1":
        pytest.skip("Set AVALON_RUN_MAIL_MCP_TEST=1 to enable")

    async def run():
        bearer_token = bearer_token_for_agent(agent_id=1)

        async with AvalonClient(bearer_token=bearer_token, base_url=BASE_URL) as client:
            await client.mcp.mail.set_provider("gmail")
            mail = await client.mcp.mail.get_mail(MESSAGE_ID)

        print("\n=== RAW MCP RESPONSE ===")
        print(json.dumps(mail.model_dump(mode="json", exclude_none=True), ensure_ascii=False, indent=2))
        print("\n=== MAIL BODY ===")
        print(f"\n--- Body: {mail.body_mime_type} ---")
        print(mail.body_content)

        assert mail.message_id == MESSAGE_ID
        assert "body" not in mail.model_dump()

    asyncio.run(run())



if __name__ == "__main__":
    os.environ["AVALON_RUN_MAIL_MCP_TEST"] = "1"
    pytest.main([__file__, "-v", "-s", "--capture=no"])
