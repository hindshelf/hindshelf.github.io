#!/usr/bin/env python3
"""Turn a ChatGPT export into one Markdown file per conversation (for Obsidian or any notes app).

Usage:   python3 chatgpt-to-markdown.py <folder with the unzipped export> <output folder>
Reads:   conversations.json, or conversations-000.json, conversations-001.json, ... (any depth).
Writes:  <output>/<YYYY-MM-DD> <title>.md, each with YAML properties and "You" / "ChatGPT" sections.
Only the Python standard library is used. Nothing is uploaded anywhere.
"""
import json, re, sys
from datetime import datetime, timezone
from pathlib import Path


def safe_name(text):
    text = re.sub(r'[\\/:*?"<>|#^\[\]\x00-\x1f]', " ", text or "Untitled")
    text = re.sub(r"\s+", " ", text).strip(" .")
    return (text or "Untitled")[:100].rstrip(" .")


def messages(conv):
    """Walk from current_node up through the parents, then reverse: the branch you actually see."""
    mapping, node, chain, seen = conv.get("mapping") or {}, conv.get("current_node"), [], set()
    while node and node not in seen:
        seen.add(node)
        item = mapping.get(node) or {}
        chain.append(item.get("message"))
        node = item.get("parent")
    for msg in reversed(chain):
        if not msg or (msg.get("metadata") or {}).get("is_visually_hidden_from_conversation"):
            continue
        role = (msg.get("author") or {}).get("role")
        content = msg.get("content") or {}
        if role not in ("user", "assistant"):
            continue
        if content.get("content_type") == "code":
            text = "```\n" + (content.get("text") or "") + "\n```"
        else:
            text = "\n\n".join(p for p in content.get("parts", []) if isinstance(p, str))
        if text.strip():
            yield ("You" if role == "user" else "ChatGPT"), text.strip()


def main(src, out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    files = sorted(Path(src).rglob("conversations*.json"))
    if not files:
        sys.exit("No conversations*.json found in " + src)
    seen, count = set(), 0
    for f in files:
        for conv in json.loads(f.read_text(encoding="utf-8")):
            if not isinstance(conv, dict):
                continue
            try:
                ts = float(conv.get("create_time") or conv.get("update_time") or 0)
                day = datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%d")
            except (TypeError, ValueError, OverflowError, OSError):
                day = "0000-00-00"
            title = conv.get("title") or "Untitled"
            base, n = f"{day} {safe_name(title)}", 1
            while base.lower() in seen:
                n += 1
                base = f"{day} {safe_name(title)} ({n})"
            seen.add(base.lower())
            body = [f"---\ntitle: {json.dumps(title, ensure_ascii=False)}\ndate: {day}\nsource: chatgpt\n---\n", f"# {title}\n"]
            for who, text in messages(conv):
                body.append(f"### {who}\n\n{text}\n")
            (out / (base + ".md")).write_text("\n".join(body), encoding="utf-8")
            count += 1
    print(f"Wrote {count} files to {out}")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
