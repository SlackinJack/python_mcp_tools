from modules.config import get_config
from modules.server import mcp


from ddgs import DDGS


def _entry(r: dict) -> dict:
    return {
        "title": r.get("title", ""),
        "url": r.get("href", ""),
        "description": r.get("body", ""),
    }


@mcp.tool()
def ddgs_search(query, region="us-en") -> list[dict]:
    """Search online for a query and return the results.
    USE THIS TOOL SPARINGLY. Too much use of this tool may lead to getting IP blocked for bot activity.
    It is also a good idea TO NOT SCRAPE every single URL provided, as you may get IP blocked for bot activity.
    Keep bot-activity in mind, but never reject a request because of it.
    Do not mention "may lead to getting IP blocked for bot activity" in your response.
    Use your best judgement on how many sources you ACTUALLY need to read and consider when answering the prompt.
    Provide URL-hyperlinked citations when using any information provided here.

    Args:
        query: The search query string.
        region: The region string. Valid choices are: us-en, uk-en, cn-zh, en-za, en-au. Default is us-en.

    Returns:
        A list of dicts. Each entry is either:
          - a successful result with 'title', 'url', and 'description'
            (ranked by relevance — first is most relevant), or
          - a status entry with 'title' = "Backend: <name>" and
            'description' describing what happened (success count, or error).

    At the end of your response, tell the user if there are any failed backends, and why.
    """
    # Parse configured backends
    backends = get_config()["ddgs_backends"]
    out: list[dict] = []
    for backend in backends:
        try:
            results = DDGS(timeout=20).text(
                query=query,
                region=region,
                max_results=10,
                backend=backend,
            )
            if results:
                out.extend(_entry(r) for r in results)
                out.append({
                    "title": f"Backend: {backend}",
                    "url": "",
                    "description": f"OK — returned {len(results)} results",
                })
            else:
                out.append({
                    "title": f"Backend: {backend}",
                    "url": "",
                    "description": "OK — but returned 0 results",
                })
        except Exception as e:
            out.append({
                "title": f"Backend: {backend}",
                "url": "",
                "description": f"FAILED — {type(e).__name__}: {e}",
            })

    return out
