import pytest
from mcp.server import MCPServer

from avalon.backend.mcp.web import register_web_tools
from avalon.backend.services.tavily_web import TavilyWebService


class FakeTavilyClient:
    def __init__(self):
        self.calls = []
        self.search_response = {"results": [
            {"title": "One", "url": "https://one", "content": "Snippet", "score": 0.9},
            {"title": "Two", "url": "https://two", "content": "Text", "score": 0.8, "published_date": "2026-01-01"},
        ]}
        self.extract_response = {"results": [{"url": "https://one", "raw_content": "# One"}], "failed_results": []}

    def search(self, **kwargs):
        self.calls.append(("search", kwargs))
        return self.search_response

    def extract(self, **kwargs):
        self.calls.append(("extract", kwargs))
        return self.extract_response


def test_search_forwards_general_topic_and_maps_optional_date():
    client = FakeTavilyClient()
    results = TavilyWebService(client).tavily_search("Avalon", max_results=3)
    assert client.calls == [("search", {"query": "Avalon", "topic": "general", "time_range": None, "max_results": 3, "country": None, "include_domains": None, "exclude_domains": None})]
    assert [result.model_dump() for result in results] == [
        {"title": "One", "url": "https://one", "snippet": "Snippet", "score": 0.9, "published_date": None},
        {"title": "Two", "url": "https://two", "snippet": "Text", "score": 0.8, "published_date": "2026-01-01"},
    ]


def test_extract_forwards_markdown_and_maps_content():
    client = FakeTavilyClient()
    result = TavilyWebService(client).tavily_extract(["https://one"], "Avalon")
    assert client.calls == [("extract", {"urls": ["https://one"], "query": "Avalon", "chunks_per_source": 3, "format": "markdown"})]
    assert [item.model_dump() for item in result] == [{"url": "https://one", "content": "# One"}]


@pytest.mark.parametrize("response", [
    {"results": [], "failed_results": [{"url": "https://one"}]},
    {"results": [], "failed_results": []},
])
def test_extract_rejects_partial_results(response):
    client = FakeTavilyClient()
    client.extract_response = response
    with pytest.raises(ValueError, match="all requested URLs"):
        TavilyWebService(client).tavily_extract(["https://one"], "Avalon")


@pytest.mark.asyncio
async def test_mcp_tools_expose_schemas_and_delegate():
    client = FakeTavilyClient()
    server = MCPServer("test")
    register_web_tools(server, object(), object(), tavily_web_service=TavilyWebService(client))
    tools = {tool.name: tool for tool in await server.list_tools()}
    search = tools["tavily.search"]
    fetch = tools["tavily.extract"]
    assert set(search.input_schema["properties"]) == {"query", "topic", "time_range", "max_results", "country", "include_domains", "exclude_domains"}
    assert set(fetch.input_schema["properties"]) == {"urls", "query"}
    assert set(search.output_schema["$defs"]["AiWebSearchResult"]["properties"]) == {"id", "title", "url", "snippet", "published_date", "score"}
    assert set(fetch.output_schema["$defs"]["AiWebContentResponse"]["properties"]) == {"id", "url", "content", "truncated", "notice"}
    result = await server.call_tool("tavily.search", {"query": "Avalon"})
    assert result.structured_content["result"][0]["published_date"] is None
    result = await server.call_tool("tavily.extract", {"urls": ["https://one"], "query": "Avalon"})
    assert result.structured_content == {"result": [{"url": "https://one", "content": "# One"}]}
    assert client.calls[0] == ("search", {"query": "Avalon", "topic": "general", "time_range": None, "max_results": 10, "country": None, "include_domains": None, "exclude_domains": None})


@pytest.mark.parametrize("domains", [None, []])
def test_web_search_passes_domain_filters(domains):
    client = FakeTavilyClient()
    TavilyWebService(client).tavily_search("Avalon", include_domains=domains, exclude_domains=domains)
    assert client.calls == [("search", {"query": "Avalon", "topic": "general", "time_range": None, "max_results": 10, "country": None, "include_domains": domains, "exclude_domains": domains})]


@pytest.mark.asyncio
async def test_web_mcp_forwards_domains_to_tavily():
    client = FakeTavilyClient()
    server = MCPServer("test")
    register_web_tools(server, object(), object(), tavily_web_service=TavilyWebService(client))
    await server.call_tool("tavily.search", {"query": "Avalon", "include_domains": ["example.com"], "exclude_domains": ["blocked.example"]})
    assert client.calls == [("search", {
        "query": "Avalon", "topic": "general", "time_range": None, "max_results": 10, "country": None,
        "include_domains": ["example.com"], "exclude_domains": ["blocked.example"],
    })]


def test_web_search_excludes_without_including_domains():
    client = FakeTavilyClient()
    TavilyWebService(client).tavily_search("Avalon", exclude_domains=["blocked.example"])
    assert client.calls == [("search", {"query": "Avalon", "topic": "general", "time_range": None, "max_results": 10, "country": None, "include_domains": None, "exclude_domains": ["blocked.example"]})]


@pytest.mark.asyncio
async def test_new_tavily_capabilities_schemas_and_api_arguments():
    client = FakeTavilyClient()
    server = MCPServer("test")
    register_web_tools(server, object(), object(), tavily_web_service=TavilyWebService(client))
    tools = {tool.name: tool for tool in await server.list_tools()}
    search = tools["tavily.search"].input_schema
    extract = tools["tavily.extract"].input_schema
    assert list(search["properties"]) == ["query", "topic", "time_range", "max_results", "country", "include_domains", "exclude_domains"]
    assert search["properties"]["topic"]["enum"] == ["general", "news"]
    assert search["properties"]["topic"]["default"] == "general"
    assert search["properties"]["max_results"]["default"] == 10
    assert extract["properties"]["query"]["default"] is None
    await server.call_tool("tavily.search", {"query": "Avalon", "topic": "news", "time_range": "week", "max_results": 3, "country": "germany", "include_domains": ["example.com"], "exclude_domains": ["blocked.example"]})
    await server.call_tool("tavily.extract", {"urls": ["https://one"]})
    await server.call_tool("tavily.extract", {"urls": ["https://one"], "query": "Avalon"})
    assert client.calls == [
        ("search", {"query": "Avalon", "topic": "news", "time_range": "week", "max_results": 3, "country": "germany", "include_domains": ["example.com"], "exclude_domains": ["blocked.example"]}),
        ("extract", {"urls": ["https://one"], "format": "markdown"}),
        ("extract", {"urls": ["https://one"], "query": "Avalon", "chunks_per_source": 3, "format": "markdown"}),
    ]


@pytest.mark.parametrize("response", [
    {"results": [], "failed_results": [{"url": "https://one"}]},
    {"results": [], "failed_results": []},
])
def test_new_extract_rejects_partial_results(response):
    client = FakeTavilyClient()
    client.extract_response = response
    with pytest.raises(ValueError, match="all requested URLs"):
        TavilyWebService(client).tavily_extract(["https://one"])
