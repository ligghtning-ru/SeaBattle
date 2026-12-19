from __future__ import annotations

from collections import Counter

from seabattle.core import BoardView, CellState, Coord

from .base import BotDifficulty, BotStrategy, Heatmap


class MediumBot(BotStrategy):
    name = "Medium"
    difficulty = BotDifficulty.MEDIUM

    def compute_heatmap(self, view: BoardView) -> Heatmap:
        size = view.size
        grid = [[0.0 for _ in range(size)] for _ in range(size)]
        hits = view.unresolved_hits()
        if hits:
            candidates = self._hunt_candidates(view, hits)
            if candidates:
                for coord in candidates:
                    grid[coord.row][coord.col] = 1.0
                return grid

        if not view.remaining_lengths:
            return grid

        counts = Counter(view.remaining_lengths)
        cells = view.cells
        unknown = CellState.UNKNOWN
        for length, count in counts.items():
            weight = float(length * 2 * count)
            if length == 1:
                for r in range(size):
                    row_cells = cells[r]
                    row_grid = grid[r]
                    for c in range(size):
                        if row_cells[c] is unknown:
                            row_grid[c] += weight
                continue

            for r in range(size):
                row_cells = cells[r]
                row_grid = grid[r]
                for c in range(size - length + 1):
                    valid = True
                    for i in range(length):
                        if row_cells[c + i] is not unknown:
                            valid = False
                            break
                    if valid:
                        for i in range(length):
                            row_grid[c + i] += weight

            for r in range(size - length + 1):
                for c in range(size):
                    valid = True
                    for i in range(length):
                        if cells[r + i][c] is not unknown:
                            valid = False
                            break
                    if valid:
                        for i in range(length):
                            grid[r + i][c] += weight

        return grid

    def _hunt_candidates(self, view: BoardView, hits: tuple[Coord, ...]) -> set[Coord]:
        size = view.size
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
                    if candidate.in_bounds(size) and view.state_at(candidate) is CellState.UNKNOWN:
                        candidates.add(candidate)

        if not candidates:
            for hit in hits:
                for neighbor in hit.neighbors(include_diagonals=False, size=size):
                    if view.state_at(neighbor) is CellState.UNKNOWN:
                        candidates.add(neighbor)
        return candidates

    def _open_ray_score(self, coord: Coord, view: BoardView) -> int:
        size = view.size
        cells = view.cells
        unknown = CellState.UNKNOWN
        score = 0
        for dr, dc in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            for step in range(1, 5):
                nr, nc = coord.row + dr * step, coord.col + dc * step
                if not (0 <= nr < size and 0 <= nc < size):
                    break
                if cells[nr][nc] is not unknown:
                    break
                score += 1
        return score

    def choose_shot(self, view: BoardView) -> Coord:
        unknown = view.unknown_cells()
        if not unknown:
            raise ValueError("No available targets")

        heatmap = self.compute_heatmap(view)
        peak = max(heatmap[c.row][c.col] for c in unknown)
        best = [c for c in unknown if abs(heatmap[c.row][c.col] - peak) < 1e-9]
        if len(best) > 1:
            scored = [(self._open_ray_score(c, view), c) for c in best]
            top_score = max(s for s, _ in scored)
            best = [c for s, c in scored if s == top_score]
        return self._rng.choice(best)
