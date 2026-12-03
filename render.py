"""Draw an animated contribution calendar as a self-contained SVG."""

import collections.abc
import datetime
import html
import math

import routing


ROWS = 7
PITCH = 14
TILE = 12
MARGIN = 4
BODY = 62
BODY_WIDTH = 9
TAIL_LENGTH = 22
TAIL_TIP_WIDTH = 1.5
TAIL_CURVATURE = 2.5
TAIL_STEPS = 32
TURN_TRIM = 6

LIGHT = ("#ebedf0", "#9be9a8", "#40c463", "#30a14e", "#216e39")
DARK = ("#161b22", "#0e4429", "#006d32", "#26a641", "#39d353")
Point = tuple[float, float]


def palette(colors: tuple[str, ...]) -> str:
    return " ".join(f".level-{level} {{ fill: {color}; }}" for level, color in enumerate(colors))


def center_of(cell: tuple[int, int]) -> Point:
    column, row = cell
    center = MARGIN + TILE / 2
    return center + column * PITCH, center + row * PITCH


def coordinates(point: Point) -> str:
    return f"{point[0]:.4f} {point[1]:.4f}"


def rounded_path(route: list[Point]) -> tuple[str, float, dict[Point, float]]:
    position = route[0]
    commands = [f"M{coordinates(position)}"]
    length = 0.0
    visits = {}
    for previous, point, following in zip(route, route[1:], route[2:]):
        x, y = point
        dx_in, dy_in = x - previous[0], y - previous[1]
        dx_out, dy_out = following[0] - x, following[1] - y
        cross = dx_in * dy_out - dy_in * dx_out
        if not cross:
            commands.append(f"L{coordinates(point)}")
            length += math.dist(position, point)
            visits.setdefault(point, length)
            position = point
            continue

        # Round the corner inside its tile without changing the grid moves.
        scale = TURN_TRIM / PITCH
        entry = (x - dx_in * scale, y - dy_in * scale)
        exit = (x + dx_out * scale, y + dy_out * scale)
        arc_length = TURN_TRIM * math.pi / 2
        commands.append(
            f"L{coordinates(entry)} A{TURN_TRIM} {TURN_TRIM} 0 0 {int(cross > 0)} {coordinates(exit)}"
        )
        length += math.dist(position, entry)
        visits.setdefault(point, length + arc_length / 2)
        length += arc_length
        position = exit

    commands.append(f"L{coordinates(route[-1])}")
    return " ".join(commands), length + math.dist(position, route[-1]), visits


def snake(length: float, duration: str) -> str:
    travel = length - BODY
    strokes = []
    angle = math.atan(TAIL_CURVATURE)
    # Invert the arccotangent profile to keep each width change subpixel.
    for step in range(TAIL_STEPS + 1):
        fraction = step / TAIL_STEPS
        position = (1 + math.tan(angle * (2 * fraction - 1)) / TAIL_CURVATURE) / 2
        inset = TAIL_LENGTH * position
        width = TAIL_TIP_WIDTH + (BODY_WIDTH - TAIL_TIP_WIDTH) * fraction
        strokes.append(
            f'<use href="#route" fill="none" stroke="#8957e5" stroke-width="{width:.5f}" '
            f'stroke-linecap="round" stroke-dasharray="{BODY - inset:.5f} {length:.5f}">'
            f'<animate attributeName="stroke-dashoffset" from="{-inset:.5f}" to="{-inset - travel:.5f}" '
            f'dur="{duration}" repeatCount="indefinite"/></use>'
        )
    head = (
        '<g fill="#8957e5">'
        '<ellipse rx="8" ry="5.5"/>'
        '<circle cx="3" cy="-2.2" r="1.15" fill="#fff"/>'
        '<circle cx="3" cy="2.2" r="1.15" fill="#fff"/>'
        f'<animateMotion dur="{duration}" repeatCount="indefinite" rotate="auto" '
        f'calcMode="linear" keyTimes="0;1" keyPoints="{BODY / length:.8f};1">'
        '<mpath href="#route"/></animateMotion></g>'
    )
    return "\n".join([*strokes, head])


def render_svg(
    organization: str,
    counts: collections.abc.Mapping[datetime.date, int],
    start: datetime.date,
    end: datetime.date,
    *,
    theme: str = "auto",
) -> str:
    """Render inclusive UTC dates on a Sunday-first calendar."""
    days = (end - start).days + 1
    if days < 1:
        raise ValueError("The end date must be on or after the start date.")

    offset = (start.weekday() + 1) % ROWS
    columns = (offset + days + ROWS - 1) // ROWS
    width = 2 * MARGIN + (columns - 1) * PITCH + TILE
    height = 2 * MARGIN + (ROWS - 1) * PITCH + TILE

    tiles = []
    active: dict[tuple[int, int], str] = {}
    for index in range(days):
        column, row = divmod(offset + index, ROWS)
        x, y = MARGIN + column * PITCH, MARGIN + row * PITCH
        tile = f'<rect x="{x}" y="{y}" width="{TILE}" height="{TILE}" rx="2"'
        tiles.append(f'{tile} class="level-0"/>')

        count = counts.get(start + datetime.timedelta(days=index), 0)
        if count > 0:
            level = min(count.bit_length(), 4)
            active[column, row] = f'{tile} class="level-{level}"'

    route = [center_of(cell) for cell in routing.find_route(set(active), columns, ROWS)]
    path, length, visits = rounded_path(route)
    duration = f"{max(3, (length - BODY) / 160):.2f}s"
    food = []
    for cell, tile in active.items():
        eaten = (visits[center_of(cell)] - BODY) / (length - BODY)
        food.append(
            f'{tile}><animate attributeName="opacity" dur="{duration}" repeatCount="indefinite" '
            f'calcMode="discrete" values="1;0" keyTimes="0;{eaten:.8f}"/></rect>'
        )

    colors = [palette(DARK if theme == "dark" else LIGHT)]
    if theme == "auto":
        colors.append(f"@media (prefers-color-scheme: dark) {{ {palette(DARK)} }}")

    return "\n".join([
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" overflow="hidden" role="img" aria-labelledby="title desc">',
        f'<title id="title">{html.escape(organization)} contribution snake</title>',
        f'<desc id="desc">Daily commits from {start} through {end} (UTC).</desc>',
        "<style>",
        *colors,
        ".still { display: none; }",
        "@media (prefers-reduced-motion: reduce) { .motion { display: none; } .still { display: inline; } }",
        "</style>",
        f'<defs><path id="route" d="{path}" pathLength="{length:.5f}"/></defs>',
        *tiles,
        '<g class="still">',
        *(f"{tile}/>" for tile in active.values()),
        "</g>",
        '<g class="motion">',
        *food,
        snake(length, duration),
        "</g>",
        "</svg>",
        "",
    ])
