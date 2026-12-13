"""Read a public GitHub issue's structured HTML via a minimal stdio MCP server."""
import json
import re
from urllib.request import HTTPRedirectHandler, build_opener

import anyio
import mcp.types as types
from mcp.server import Server
from mcp.server.stdio import stdio_server


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def read_issue(owner, repo, issue_number, method):
    if (method != "get" or type(issue_number) is not int or issue_number < 1
            or not all(re.fullmatch(r"[a-zA-Z0-9_-][a-zA-Z0-9_.-]{0,99}", p) for p in (owner, repo))):
        raise ValueError("Invalid GitHub issue")
    url = f"https://github.com/{owner}/{repo}/issues/{issue_number}"
    with build_opener(NoRedirect()).open(url, timeout=20) as response:
        page = response.read(3_000_000).decode("utf-8")
    for raw in re.findall(r'<script[^>]*application/ld\+json[^>]*>(.*?)</script>', page, re.S):
        data = json.loads(raw)
        if data.get("@type") == "DiscussionForumPosting":
            return json.dumps(dict(url=url, title=data["headline"], body=data["articleBody"]))
    raise ValueError("Missing structured issue")


async def list_tools(_ctx, _params):
    fields = {"owner": {"type": "string"}, "repo": {"type": "string"},
              "issue_number": {"type": "integer"}, "method": {"const": "get"}}
    return types.ListToolsResult(tools=[types.Tool(name="issue_read", input_schema={
        "type": "object", "properties": fields, "required": list(fields), "additionalProperties": False})])


async def call_tool(_ctx, params):
    if params.name != "issue_read":
        raise ValueError("Only issue_read supported")
    try:
        text = await anyio.to_thread.run_sync(lambda: read_issue(**params.arguments))
    except Exception as exc:
        return types.CallToolResult(is_error=True, content=[
            types.TextContent(type="text", text=f"{type(exc).__name__}: {getattr(exc, 'code', '')}")])
    return types.CallToolResult(content=[types.TextContent(type="text", text=text)])


async def main():
    server = Server("public-github", on_list_tools=list_tools, on_call_tool=call_tool)
    async with stdio_server() as (read, write):
        await server.run(read, write, server.create_initialization_options())


if __name__ == "__main__":
    anyio.run(main)
