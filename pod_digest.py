"""pod-digest-feishu: Monitor Xiaoyuzhou & YouTube channels and push concise digests to Feishu."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

from bs4 import BeautifulSoup

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/131.0.0.0 Safari/537.36"
}


def fetch_text(url: str) -> str:
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=20) as resp:
        return resp.read().decode("utf-8", errors="ignore")


def poll_youtube(channel_id: str, channel_name: str, limit: int = 3) -> list[dict]:
    feed_url = f"https://www.youtube.com/feeds/videos.xml?channel_id={channel_id}"
    xml_text = fetch_text(feed_url)
    root = ET.fromstring(xml_text)
    ns = {
        "atom": "http://www.w3.org/2005/Atom",
        "yt": "http://www.youtube.com/xml/schemas/2015",
        "media": "http://search.yahoo.com/mrss/",
    }
    episodes = []
    for entry in root.findall("atom:entry", ns)[:limit]:
        vid = entry.findtext("yt:videoId", "", ns)
        title = entry.findtext("atom:title", "", ns).strip()
        pub = entry.findtext("atom:published", "", ns)[:10]
        desc = entry.findtext("media:group/media:description", "", ns).strip()
        episodes.append(
            {
                "id": f"yt:{vid}",
                "platform": "YouTube",
                "channel": channel_name,
                "title": title,
                "date": pub,
                "url": f"https://www.youtube.com/watch?v={vid}",
                "notes": desc[:3000],
            }
        )
    return episodes


def poll_xiaoyuzhou(podcast_url: str, channel_name: str, limit: int = 3) -> list[dict]:
    html = fetch_text(podcast_url)
    soup = BeautifulSoup(html, "html.parser")
    script = soup.find("script", id="__NEXT_DATA__")
    if not script or not script.string:
        return []
    data = json.loads(script.string)
    props = data.get("props", {}).get("pageProps", {})
    podcast = props.get("podcast") or {}
    eps = podcast.get("episodes") or []
    episodes = []
    for ep in eps[:limit]:
        eid = ep.get("eid") or ep.get("id") or ""
        episodes.append(
            {
                "id": f"xyz:{eid}",
                "platform": "小宇宙",
                "channel": channel_name or podcast.get("title", ""),
                "title": (ep.get("title") or "").strip(),
                "date": str(ep.get("pubDate", ""))[:10],
                "url": f"https://www.xiaoyuzhoufm.com/episode/{eid}",
                "notes": re.sub(r"\s+", " ", (ep.get("shownotes") or ep.get("description") or "")).strip()[:3000],
            }
        )
    return episodes


def summarize_episode(ep: dict) -> str:
    api_key = os.environ.get("LLM_API_KEY", "").strip()
    base_url = os.environ.get("LLM_BASE_URL", "https://api.openai.com/v1").strip().rstrip("/")
    model = os.environ.get("LLM_MODEL", "gpt-4.1-mini").strip()
    if not api_key:
        return ep["notes"][:400] or "（未配置 LLM_API_KEY，保留原始简介）"

    payload = {
        "model": model,
        "temperature": 0.3,
        "messages": [
            {
                "role": "system",
                "content": (
                    "提炼本期播客/访谈最值钱的 3 条『半手观点』和 1 个反常识细节。"
                    "要求：用自然克制的中文，禁止使用『赋能、颠覆、值得注意的是、总而言之』等 AI 套话，控制在 260 字以内。"
                ),
            },
            {
                "role": "user",
                "content": f"频道：{ep['channel']}\n标题：{ep['title']}\n简介/内容：\n{ep['notes']}",
            },
        ],
    }
    req = urllib.request.Request(
        f"{base_url}/chat/completions",
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {api_key}"},
    )
    with urllib.request.urlopen(req, timeout=45) as resp:
        res = json.loads(resp.read().decode("utf-8"))
    return res["choices"][0]["message"]["content"].strip()


def push_feishu(webhook_url: str, title: str, markdown_body: str) -> None:
    payload = {
        "msg_type": "interactive",
        "card": {
            "header": {"title": {"tag": "plain_text", "content": title}, "template": "wathet"},
            "elements": [{"tag": "markdown", "content": markdown_body}],
        },
    }
    req = urllib.request.Request(
        webhook_url,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        resp.read()


def main() -> int:
    parser = argparse.ArgumentParser(description="Daily Xiaoyuzhou & YouTube podcast digest to Feishu")
    parser.add_argument("--config", default="channels.example.json")
    parser.add_argument("--state", default="state.json")
    parser.add_argument("--out", default="output")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    cfg = json.loads(Path(args.config).read_text(encoding="utf-8"))
    state_path = Path(args.state)
    seen: set[str] = set(json.loads(state_path.read_text(encoding="utf-8"))) if state_path.exists() else set()

    discovered: list[dict] = []
    for ch in cfg.get("xiaoyuzhou", []):
        try:
            discovered.extend(poll_xiaoyuzhou(ch["url"], ch.get("name", "")))
        except Exception as e:
            print(f"[warn] xiaoyuzhou {ch.get('name')}: {e}")

    for ch in cfg.get("youtube", []):
        try:
            discovered.extend(poll_youtube(ch["channel_id"], ch.get("name", "")))
        except Exception as e:
            print(f"[warn] youtube {ch.get('name')}: {e}")

    fresh = [ep for ep in discovered if ep["id"] not in seen]
    print(f"Discovered {len(discovered)} recent episodes, {len(fresh)} new.")
    if args.dry_run or not fresh:
        return 0

    lines = [f"# 播客与访谈每日速递（{dt.date.today().isoformat()}）\n"]
    for ep in fresh:
        summary = summarize_episode(ep)
        lines.append(f"## [{ep['platform']}] {ep['channel']} · {ep['title']}\n")
        lines.append(f"- 日期：{ep['date']} | 原链接：{ep['url']}\n")
        lines.append(summary + "\n")
        seen.add(ep["id"])

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    md_path = out_dir / f"digest-{dt.date.today().isoformat()}.md"
    body = "\n".join(lines)
    md_path.write_text(body, encoding="utf-8")
    state_path.write_text(json.dumps(sorted(seen), ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Saved digest: {md_path}")

    webhook = os.environ.get("FEISHU_WEBHOOK_URL", "").strip()
    if webhook:
        push_feishu(webhook, f"播客每日速递 · {len(fresh)} 期新更", body[:3800])
        print("Pushed digest card to Feishu.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
