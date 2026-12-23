"""Draw the last year of GitHub contributions as a Game of Life animation.

Usage: GITHUB_TOKEN=... python living_graph.py <github-login> <output.svg>

Standard library only. The same contributions always produce the same file.
"""

import json
import os
import sys
import urllib.request

QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      contributionCalendar {
        weeks { contributionDays { weekday contributionCount contributionLevel } }
      }
    }
  }
}
"""

ROWS = 19  # board height; the 7 rows of the graph sit in the middle
TOP = 6
PITCH, CELL, MARGIN = 16, 14, 20
GENERATIONS = 90
HOLD, STEP, END = 2.6, 0.16, 1.4  # seconds: opening graph, each generation, last board
TOTAL = HOLD + GENERATIONS * STEP + END

BACKGROUND, EMPTY = "#0a1216", "#0e181d"
LEVELS = {
    "FIRST_QUARTILE": "#142",
    "SECOND_QUARTILE": "#063",
    "THIRD_QUARTILE": "#2a4",
    "FOURTH_QUARTILE": "#3d5",
}
AGES = ["#efc", "#ae7", "#4d7", "#2a7", "#187", "#155"]  # newborn to old
TRAIL = ["#133", "#122"]  # just died
CAPTION = "my last year of contributions, left to run as Conway's Game of Life"


def fetch_weeks(login, token):
    request = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": login}}).encode(),
        headers={"Authorization": f"Bearer {token}", "User-Agent": "living-graph"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        body = json.load(response)
    if body.get("errors") or not (body.get("data") or {}).get("user"):
        raise SystemExit(f"GitHub API error: {body.get('errors') or 'user not found'}")
    collection = body["data"]["user"]["contributionsCollection"]
    return collection["contributionCalendar"]["weeks"]


def starting_board(weeks):
    return {
        (column, day["weekday"] + TOP): LEVELS[day["contributionLevel"]]
        for column, week in enumerate(weeks)
        for day in week["contributionDays"]
        if day["contributionCount"]
    }


def next_generation(alive, columns):
    neighbours = {}
    for x, y in alive:
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                if dx or dy:
                    cell = ((x + dx) % columns, (y + dy) % ROWS)
                    neighbours[cell] = neighbours.get(cell, 0) + 1
    return {c for c, n in neighbours.items() if n == 3 or (n == 2 and c in alive)}


def start_time(generation):
    """When a generation appears, as a fraction of the loop."""
    if generation == 0:
        return "0"
    return f"{(HOLD + (generation - 1) * STEP) / TOTAL:.3f}".lstrip("0")


def animate(attribute, times, values):
    return (
        f'<animate attributeName="{attribute}" calcMode="discrete" dur="{TOTAL:g}s" '
        f'repeatCount="indefinite" keyTimes="{";".join(times)}" values="{";".join(values)}"/>'
    )


def cell_colours(cell, history, seed):
    """The (generation, colour) changes for one cell."""
    changes, age, dead_for = [], 0, len(TRAIL)
    for generation, alive in enumerate(history):
        if cell in alive:
            colour = seed[cell] if generation == 0 else AGES[min(age, len(AGES) - 1)]
            age, dead_for = age + 1, 0
        else:
            colour = TRAIL[dead_for] if dead_for < len(TRAIL) else EMPTY
            age, dead_for = 0, dead_for + 1
        if not changes or changes[-1][1] != colour:
            changes.append((generation, colour))
    return changes


def draw(weeks):
    seed = starting_board(weeks)
    if not seed:
        raise SystemExit("No contributions found, keeping the existing image.")
    columns = max(53, len(weeks))
    history = [set(seed)]
    for _ in range(GENERATIONS):
        history.append(next_generation(history[-1], columns))

    width = columns * PITCH + 2 * MARGIN - (PITCH - CELL)
    height = ROWS * PITCH + MARGIN + 48

    def rect(cell):
        x, y = MARGIN + cell[0] * PITCH, MARGIN + cell[1] * PITCH
        return f'<rect x="{x}" y="{y}" width="{CELL}" height="{CELL}" rx="3"'

    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-label="{CAPTION}">',
        '<style>text{font:14px ui-monospace,Consolas,Menlo,"DejaVu Sans Mono",monospace;'
        "fill:#7fa39b}.still{display:none}@media(prefers-reduced-motion:reduce)"
        "{.moving{display:none}.still{display:inline}}</style>",
        f'<rect width="{width}" height="{height}" rx="14" fill="{BACKGROUND}"/>',
        f'<g fill="{EMPTY}">',
        *(f"{rect((x, y))}/>" for y in range(ROWS) for x in range(columns)),
        '</g><g class="still">',
        *(f'{rect(cell)} fill="{colour}"/>' for cell, colour in sorted(seed.items())),
        '</g><g class="moving">',
    ]
    for cell in sorted(set().union(*history)):
        changes = cell_colours(cell, history, seed)
        out.append(f'{rect(cell)} fill="{changes[0][1]}">')
        if len(changes) > 1:
            times = [start_time(generation) for generation, _ in changes]
            out.append(animate("fill", times, [colour for _, colour in changes]))
        out.append("</rect>")

    baseline = height - 18
    for generation in range(GENERATIONS + 1):
        times, values = ["0"], ["1" if generation == 0 else "0"]
        if generation:
            times.append(start_time(generation))
            values.append("1")
        if generation < GENERATIONS:
            times.append(start_time(generation + 1))
            values.append("0")
        out.append(
            f'<text text-anchor="end" x="{width - MARGIN}" y="{baseline}" opacity="{values[0]}">'
            f'gen {generation}{animate("opacity", times, values)}</text>'
        )
    out.append(f'</g><text x="{MARGIN}" y="{baseline}">{CAPTION}</text></svg>\n')
    return "".join(out)


def main():
    login, path = sys.argv[1:3]
    svg = draw(fetch_weeks(login, os.environ["GITHUB_TOKEN"]))
    with open(path, "w", encoding="utf-8", newline="\n") as file:
        file.write(svg)
    print(f"Wrote {path} ({len(svg) // 1024} KB)")


if __name__ == "__main__":
    main()
