from modules.config import get_config
from modules.server import mcp


import asyncio
import aiohttp
import feedparser
from datetime import datetime


MAX_CONCURRENT = 8


async def _fetch_feed(session, url, semaphore):
    """Fetch a single feed URL and return the parsed feed, or None on error."""
    async with semaphore:
        try:
            async with session.get(url, timeout=aiohttp.ClientTimeout(total=15)) as resp:
                data = await resp.read()
                return feedparser.parse(data)
        except Exception as e:
            return f"[Fetch error] {url}: {e}"


async def _fetch_all(urls):
    """Fetch all URLs concurrently, preserving input order."""
    semaphore = asyncio.Semaphore(MAX_CONCURRENT)
    async with aiohttp.ClientSession() as session:
        return await asyncio.gather(*[_fetch_feed(session, u, semaphore) for u in urls])


@mcp.tool()
def feedparser_fetch():
    """Fetch today's headlines from a set of RSS feeds curated for the user, and return them as a formatted markdown digest.

    Output structure:
        Feeds for date <date>
        # Global
        ## <Source name>
        - [Headline](url) — <published>
          <description>
        ...
        # Local
        ## <Source name>
        - [Headline](url) — <published>
          <description>
        ...
        # Personal
        ## <Source name>
        - [Headline](url) — <published>
          <description>
        ...

    Each bullet is a headline linked to the original article, followed by its publication date and the feed's summary/description on the next line.

    How to write your response to the user:
        If two (or more sources) report on the same headline:
            Format:
                - The headline (<Source name 1>, <Source name 2>, <Source name 3>)
                    - <Combined description for this combined article, most-important point>
                    - ...
                    - <Combined description for this combined article, least-important point>
                    <Datestamp, or average of datestamps>
            Make sure each source name is hyperlinked to that source's original article for this particular headline.

        Unique headlines (no duplicates):
            Format:
                - The headline (<Source name>)
                    - <Description or article in point-form, most-important point>
                    - ...
                    - <Description or article in point-form, least-important point>
                    <Datestamp>
            Make sure the source name is hyperlinked to the original article for this particular headline.

        Formatting:
            Categorize the articles by "Global", "Local" and "Personal" sections in your response, each section title followed by a line separator.
            Sorting headlines:
                - If a headline is present in "Global" and/or "Local" feeds, and it is also present in the "Personal" feed, write the headline in the "Personal" section ONLY.
                - If a headline is present in the "Global" feed, and it is also present in the "Local" feed, write the headline in the "Local" section ONLY.
            Use point-form for each headline and its descriptions.
            At most, the entire feed should have only 20 or less headlines total.
            Each headline should lead with an emoji that best-represents that article's subject, keep the emoji-choice professional.
            Never use a controversial or otherwise sensitive emoji.
            If no emojis are appropriate for the headline, use a country flag if the article's region is known, else a generic news emoji is perfectly fine.
            After the 20 headlines feed, you may include a point-form of additional headlines that the user may be interested in.
                - Include hyperlinked source name(s) in the headlines for these additional articles, just like the main articles.
                - DO NOT include a description for these additional headlines; ONLY write the headline and its hyperlinked source(s).
                - Use your best judgement on which headlines to include in this section. DO NOT overcrowd this section with too many headlines.
                - You can also choose to omit this entire "additional" section, if no miscellaneous headlines are appealing or enticing.

        Writing guidelines:
            Always start with the most-important: Start with the most-important headline, and start with the most-important description point.
            This is NOT a creative writing assignment. Ensure any summarized descriptions are true to the source(s) original ideas and intent.
            If an article has a publication date that is older than 3 days from today's date, treat it as expired and omit the article.
            If an error occurs, make a note of it at the end for the user. Never write it into the news summary itself. For each error, tell the user what happened with a single point.
            DO NOT include a summary at the end of your response.
            DO NOT offer calls to action at the end of your response.

    Args:
        (none)

    Returns:
        A str containing the markdown digest.
    """
    today = datetime.now().strftime("%A, %B %d, %Y")
    parts = [f"Feeds for date {today}"]

    global_feeds = get_config()["global_news_feeds"]
    local_feeds = get_config()["local_news_feeds"]
    personal_feeds = get_config()["personal_news_feeds"]

    for title, feeds in (
        ("Global", global_feeds),
        ("Local", local_feeds),
        ("Personal", personal_feeds),
    ):
        parsed = asyncio.run(_fetch_all(feeds))
        parts.append(f"\n# {title}")
        for url, feed in zip(feeds, parsed):
            if "[Fetch error]" in feed:
                parts.append(f"\n## (Cannot parse URL {url}, reason: {feed})")
                continue
            name = feed.feed.get("title", url)
            parts.append(f"\n## {name}")
            for entry in feed.entries:
                dt = entry.get("published_parsed") or entry.get("updated_parsed")
                published = datetime(*dt[:6]).strftime("%Y-%m-%d") if dt else ""
                description = (entry.get("description") or "").strip()
                parts.append(f"- [{entry.title}]({entry.link}) — {published}")
                if description:
                    parts.append(f"  {description}")

    return "\n".join(parts)
