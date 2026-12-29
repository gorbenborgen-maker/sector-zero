"""Быстрый A* поиск пути по тайловой 2D-карте с учётом закрытых/заклиненных дверей."""
from __future__ import annotations

import heapq
from typing import Callable, List, Optional, Tuple

Coord = Tuple[int, int]


def astar(
    start: Coord,
    goal: Coord,
    width: int,
    height: int,
    is_walkable: Callable[[int, int], bool],
    max_expansions: int = 1800,
) -> List[Coord]:
    sx, sy = start
    gx, gy = goal
    if not (0 <= gx < width and 0 <= gy < height):
        return []
    if start == goal:
        return []

    if not is_walkable(gx, gy):
        # Ищем ближайший проходимый соседний тайл
        best = None
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, ny = gx + dx, gy + dy
            if 0 <= nx < width and 0 <= ny < height and is_walkable(nx, ny):
                best = (nx, ny)
                break
        if best is None:
            return []
        gx, gy = best
        goal = best

    open_heap: List[Tuple[int, int, Coord]] = []
    heapq.heappush(open_heap, (abs(gx - sx) + abs(gy - sy), 0, start))
    came_from: dict[Coord, Optional[Coord]] = {start: None}
    g_score: dict[Coord, int] = {start: 0}
    expansions = 0

    while open_heap and expansions < max_expansions:
        _, current_g, cur = heapq.heappop(open_heap)
        if cur == goal:
            path: List[Coord] = []
            node: Optional[Coord] = cur
            while node is not None and node != start:
                path.append(node)
                node = came_from[node]
            path.reverse()
            return path

        expansions += 1
        cx, cy = cur
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, ny = cx + dx, cy + dy
            if not (0 <= nx < width and 0 <= ny < height):
                continue
            if (nx, ny) != goal and not is_walkable(nx, ny):
                continue
            ng = current_g + 1
            if ng < g_score.get((nx, ny), 10**9):
                g_score[(nx, ny)] = ng
                came_from[(nx, ny)] = cur
                h = abs(gx - nx) + abs(gy - ny)
                heapq.heappush(open_heap, (ng + h, ng, (nx, ny)))

    return []
