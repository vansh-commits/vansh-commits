"""Build compact profile statistics around the existing Platane contribution snake."""
import json
import os
from datetime import date
from pathlib import Path
import subprocess
from xml.etree import ElementTree


QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      contributionCalendar { weeks { contributionDays { date contributionCount } } }
    }
    repositories(privacy: PUBLIC, ownerAffiliations: [OWNER]) { totalCount }
  }
}
"""


def activity(user):
    weeks = user["contributionsCollection"]["contributionCalendar"]["weeks"]
    days = [day for week in weeks for day in week["contributionDays"]][-365:]
    if not days:
        raise ValueError("GitHub did not return a contribution calendar")
    start, end = (date.fromisoformat(d["date"]) for d in (days[0], days[-1]))
    counts = [day["contributionCount"] for day in days]
    best = streak = 0
    for count in counts:
        streak = streak + 1 if count else 0
        best = max(best, streak)
    metrics = [
        (f"{sum(counts):,}", "Contributions"),
        (sum(c > 0 for c in counts), "Active days"),
        (f"{best}d", "Best streak"),
        (user["repositories"]["totalCount"], "Public repos"),
    ]
    return metrics, start, end


def render(user, snake, compact=False):
    metrics, start, end = activity(user)
    interval = f"{start:%d %b %Y} – {end:%d %b %Y}"
    description = ", ".join(f"{value} {label.lower()}" for value, label in metrics)
    width, height, columns = (570, 390, 2) if compact else (880, 330, 4)
    gap = 32 if compact else 40

    # Keep the snake's viewBox, styles and animation timeline intact.
    ElementTree.register_namespace("", "http://www.w3.org/2000/svg")
    graph = ElementTree.fromstring(snake)
    graph.set("width", str(width - 2 * gap + 26))
    graph.set("height", "116" if compact else "180")
    graph.set("x", str(gap - 13))
    graph.set("y", "226" if compact else "109")

    items = [f'''<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}"
  viewBox="0 0 {width} {height}" font-family="Arial, Helvetica, sans-serif" fill="#f6f6f6">
<title>GitHub activity · {interval}</title>
<desc>{description}. An animated snake moves across the contribution calendar.</desc>
<style>
  .label {{fill:#bebebe; font-size:{21 if compact else 16}px}}
  .value {{font-weight:600; font-size:{52 if compact else 48}px; letter-spacing:-2px}}
  .dates {{fill:#ababab; font-family:ui-monospace,monospace; font-size:{16 if compact else 13}px; letter-spacing:1px}}
  @media (prefers-reduced-motion:no-preference) {{
    .stat {{animation:appear .7s ease-out backwards}}
    @keyframes appear {{from {{opacity:.45;transform:translateY(5px)}}}}
  }}
</style>
<rect width="100%" height="100%" fill="#070707"/>''']
    for i, (value, label) in enumerate(metrics):
        row, col = divmod(i, columns)
        x = gap + col * (width - gap) / columns
        y = (68 if compact else 66) + 104 * row
        items.append(f'<g class="stat" style="animation-delay:{i * .09:.2f}s">')
        items.append(f'<text class="value" x="{x}" y="{y}">{value}</text>')
        items.append(f'<text class="label" x="{x}" y="{y+29}">{label}</text></g>')

    # Neutralize the default border and fallback color in older snake exports.
    drawing = ElementTree.tostring(graph, encoding="unicode")
    items.append(drawing.replace("#1b1f230a", "#2020200a").replace("#161B22", "#222222"))
    items.append(f'<text class="dates" x="{gap}" y="{height-23}">{start:%d %b %Y}</text>')
    items.append(f'<text class="dates" x="{width-gap}" y="{height-23}" text-anchor="end">{end:%d %b %Y}</text>')
    items.append('</svg>')
    return "\n".join(items) + "\n"


def build(profile, output):
    snake = (output / "github-snake-dark.svg").read_text(encoding="utf-8")
    for name, compact in (("github-stats", False), ("github-stats-mobile", True)):
        svg = render(profile, snake, compact)
        (output / f"{name}.svg").write_text(svg, encoding="utf-8")
        # The browser's motion preference may not propagate into embedded SVGs.
        still = svg.replace("<style>", "<style>*{animation:none!important}", 1)
        (output / f"{name}-still.svg").write_text(still, encoding="utf-8")


if __name__ == "__main__":
    owner = os.environ["GITHUB_REPOSITORY_OWNER"]
    result = subprocess.check_output([
        "gh", "api", "graphql", "-f", f"query={QUERY}", "-f", f"login={owner}", "--jq", ".data.user"
    ], text=True)
    build(json.loads(result), Path("dist"))
