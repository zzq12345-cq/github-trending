from datetime import datetime, timezone


def generate_markdown(trending: list, vibe: list, updated_at: str = "") -> str:
    now = updated_at or datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    lines = [
        "# GitHub 一周热门项目报告",
        "",
        f"> 生成时间：{now}",
        "",
        "---",
        "",
        "## 🔥 全站一周 Star Top 10",
        "",
    ]

    for i, r in enumerate(trending, 1):
        lines.append(f"### {i}. [{r['name']}]({r['url']})")
        lines.append("")
        lines.append(f"> {r['description']}")
        lines.append("")
        lines.append(f"- ⭐ Stars: **{r['stars']:,}** | 🍴 Forks: {r['forks']:,}")
        lines.append(f"- 💻 语言: {r['language']} | 📅 创建: {r['created_at']}")
        lines.append("")

    lines.extend([
        "---",
        "",
        "## 🤖 Vibe Coding / Claude Code 相关 Top 10",
        "",
    ])

    for i, r in enumerate(vibe, 1):
        kw = r.get("matched_keyword", "")
        lines.append(f"### {i}. [{r['name']}]({r['url']})")
        lines.append("")
        lines.append(f"> {r['description']}")
        lines.append("")
        lines.append(f"- ⭐ Stars: **{r['stars']:,}** | 🍴 Forks: {r['forks']:,}")
        kw_part = f" | 🏷️ 关键词: {kw}" if kw else ""
        lines.append(f"- 💻 语言: {r['language']} | 📅 创建: {r['created_at']}{kw_part}")
        lines.append("")

    if not vibe:
        lines.append("暂无相关项目\n")

    return "\n".join(lines)
