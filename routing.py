"""Find cardinal routes through a calendar's active cells."""

import collections


Cell = tuple[int, int]
Body = tuple[Cell, ...]
BODY_CELLS = 5
RUNOFF = 6


def _shortest_leg(body: Body, goals: set[Cell], columns: int, rows: int) -> list[Cell]:
    # The body is part of the search state because cells become free as the tail advances.
    queue = collections.deque([body])
    previous: dict[Body, Body | None] = {body: None}
    while queue:
        state = queue.popleft()
        head = state[0]
        if head in goals:
            path = []
            while (parent := previous[state]) is not None:
                path.append(state[0])
                state = parent
            return path[::-1]

        x, y = head
        dx, dy = x - state[1][0], y - state[1][1]
        for step_x, step_y in ((dx, dy), (-dy, dx), (dy, -dx)):
            cell = (x + step_x, y + step_y)
            next_x, next_y = cell
            inside = -1 <= next_x <= columns and -1 <= next_y <= rows
            if cell in state or not (inside or cell in goals):
                continue
            next_state = (cell, *state[:-1])
            if next_state not in previous:
                previous[next_state] = state
                queue.append(next_state)

    raise ValueError("No cardinal route from the snake to a remaining target.")


def find_route(food: set[Cell], columns: int, rows: int) -> list[Cell]:
    """Enter from the left, find the nearest reachable food, then leave."""
    if not food:
        return [(column, rows // 2) for column in range(-RUNOFF, columns + RUNOFF)]

    _, row = min(food)
    route = [(column, row) for column in range(-RUNOFF, 0)]

    remaining = food.copy()
    while remaining:
        leg = _shortest_leg(tuple(reversed(route[-BODY_CELLS:])), remaining, columns, rows)
        route.extend(leg)
        remaining.remove(route[-1])

    exits = {(x, y) for x in range(columns) for y in (-2, rows + 1)}
    exits.update((x, y) for x in (-2, columns + 1) for y in range(rows))
    route.extend(_shortest_leg(tuple(reversed(route[-BODY_CELLS:])), exits, columns, rows))
    x, y = route[-1]
    dx, dy = x - route[-2][0], y - route[-2][1]
    route.extend((x + dx * step, y + dy * step) for step in range(1, RUNOFF - 1))
    return route
