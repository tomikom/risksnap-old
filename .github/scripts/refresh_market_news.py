import json
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

ET_ZONE = ZoneInfo("America/Toronto")
SECTIONS = (
    "stock markets OR Federal Reserve OR Bank of Canada",
    "Nvidia OR AI chip stocks OR technology earnings",
    "oil prices OR gold prices OR commodity markets",
)


def latest_story(query, now, used):
    params = urlencode({"q": f"{query} when:1d", "hl": "en-CA", "gl": "CA", "ceid": "CA:en"})
    request = Request(f"https://news.google.com/rss/search?{params}", headers={"User-Agent": "RiskSnap market news"})
    with urlopen(request, timeout=15) as response:
        root = ET.parse(response)
    for item in root.findall("./channel/item"):
        source = (item.findtext("source") or "").strip()
        headline = (item.findtext("title") or "").removesuffix(f" - {source}").strip()
        url = (item.findtext("link") or "").strip()
        try:
            published = parsedate_to_datetime(item.findtext("pubDate", "")).astimezone(ET_ZONE)
        except (TypeError, ValueError):
            continue
        if not (now - timedelta(days=1) <= published <= now and headline and source):
            continue
        if urlsplit(url).scheme != "https" or url in used or headline.casefold() in used:
            continue
        return {
            "headline": headline,
            "source": source,
            "time": published.strftime("%b. %-d, %-I:%M %p ET"),
            "url": url,
        }
    return None


def main():
    path = Path("market-news.json")
    previous = json.loads(path.read_text(encoding="utf-8"))
    now = datetime.now(ET_ZONE)
    pinned = previous.get("pinned_story_date") == now.date().isoformat()
    stories = previous["stories"][:1] if pinned else []
    used = {value for story in stories for value in (story["url"], story["headline"].casefold())}
    for query in SECTIONS:
        story = latest_story(query, now, used)
        if story:
            stories.append(story)
            used.update((story["url"], story["headline"].casefold()))
        if len(stories) == 3:
            break
    if len(stories) < 3 or stories == previous["stories"]:
        return
    edition = "Morning" if now.hour < 12 else "Midday" if now.hour < 17 else "Evening"
    feed = {"edition": now.strftime(f"{edition} edition · %B %-d, %Y"), "stories": stories}
    if pinned:
        feed["pinned_story_date"] = previous["pinned_story_date"]
    path.write_text(json.dumps(feed, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
