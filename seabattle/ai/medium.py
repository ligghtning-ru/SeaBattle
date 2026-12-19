from __future__ import annotations

from collections import Counter

from seabattle.core import BoardView, Coord

from .base import BotDifficulty, BotStrategy, Heatmap, open_cell_grid


class MediumBot(BotStrategy):
    name = "Medium"
    difficulty = BotDifficulty.MEDIUM

    def compute_heatmap(self, view: BoardView) -> Heatmap:
        size = view.size
        open_grid = open_cell_grid(view)
        grid = [[0.0 for _ in range(size)] for _ in range(size)]
        hits = view.unresolved_hits()
        if hits:
            candidates = self._hunt_candidates(size, open_grid, hits)
            if candidates:
                for coord in candidates:
                    grid[coord.row][coord.col] = 1.0
                return grid

        if not view.remaining_lengths:
            return grid

        counts = Counter(view.remaining_lengths)
        for length, count in counts.items():
            weight = float(length * 2 * count)
            if length == 1:
                for r in range(size):
                    row_open = open_grid[r]
                    row_grid = grid[r]
                    for c in range(size):
                        if row_open[c]:
                            row_grid[c] += weight
                continue

            for r in range(size):
                row_open = open_grid[r]
                row_grid = grid[r]
                for c in range(size - length + 1):
                    valid = True
                    for i in range(length):
                        if not row_open[c + i]:
                            valid = False
                            break
                    if valid:
                        for i in range(length):
                            row_grid[c + i] += weight

            for r in range(size - length + 1):
                for c in range(size):
                    valid = True
                    for i in range(length):
                        if not open_grid[r + i][c]:
                            valid = False
                            break
                    if valid:
                        for i in range(length):
                            grid[r + i][c] += weight

        return grid

    def _hunt_candidates(
        self,
        size: int,
        open_grid: list[list[bool]],
        hits: tuple[Coord, ...],
    ) -> set[Coord]:
        candidates: set[Coord] = set()
        if len(hits) >= 2:
            if all(h.row == hits[0].row for h in hits):
                offsets = ((0, -1), (0, 1))
            elif all(h.col == hits[0].col for h in hits):
                offsets = ((-1, 0), (1, 0))
            else:
                offsets = ((-1, 0), (1, 0), (0, -1), (0, 1))
            for hit in hits:
                for dr, dc in offsets:
                    candidate = Coord(hit.row + dr, hit.col + dc)
                    if candidate.in_bounds(size) and open_grid[candidate.row][candidate.col]:
                        candidates.add(candidate)

        if not candidates:
            for hit in hits:
                for neighbor in hit.neighbors(include_diagonals=False, size=size):
                    if open_grid[neighbor.row][neighbor.col]:
                        candidates.add(neighbor)
        return candidates

    def _open_ray_score(self, coord: Coord, size: int, open_grid: list[list[bool]]) -> int:
        score = 0
        for dr, dc in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            for step in range(1, 5):
                nr, nc = coord.row + dr * step, coord.col + dc * step
                if not (0 <= nr < size and 0 <= nc < size):
                    break
                if not open_grid[nr][nc]:
                    break
                score += 1
        return score

    def choose_shot(self, view: BoardView) -> Coord:
        unknown = view.unknown_cells()
        if not unknown:
            raise ValueError("No available targets")

        size = view.size
        open_grid = open_cell_grid(view)
        pool = [Coord(r, c) for r in range(size) for c in range(size) if open_grid[r][c]]
        if not pool:
            pool = list(unknown)

        heatmap = self.compute_heatmap(view)
        peak = max(heatmap[c.row][c.col] for c in pool)
        best = [c for c in pool if abs(heatmap[c.row][c.col] - peak) < 1e-9]
        if len(best) > 1:
            scored = [(self._open_ray_score(c, size, open_grid), c) for c in best]
            top_score = max(s for s, _ in scored)
            best = [c for s, c in scored if s == top_score]
        return self._rng.choice(best)
