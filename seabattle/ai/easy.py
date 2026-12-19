from __future__ import annotations

from seabattle.core import BoardView, Coord

from .base import BotDifficulty, BotStrategy, Heatmap, open_cell_grid


class EasyBot(BotStrategy):
    name = "Easy"
    difficulty = BotDifficulty.EASY

    def compute_heatmap(self, view: BoardView) -> Heatmap:
        size = view.size
        open_grid = open_cell_grid(view)
        grid = [[0.0 for _ in range(size)] for _ in range(size)]
        hits = view.unresolved_hits()
        if hits:
            targets: set[Coord] = set()
            for hit in hits:
                for neighbor in hit.neighbors(include_diagonals=False, size=size):
                    if open_grid[neighbor.row][neighbor.col]:
                        targets.add(neighbor)
            if targets:
                for coord in targets:
                    grid[coord.row][coord.col] = 1.0
                return grid

        for r in range(size):
            row_open = open_grid[r]
            row_grid = grid[r]
            for c in range(size):
                if row_open[c]:
                    row_grid[c] = 1.0
        return grid

    def choose_shot(self, view: BoardView) -> Coord:
        unknown = view.unknown_cells()
        if not unknown:
            raise ValueError("No available targets")
        heatmap = self.compute_heatmap(view)
        peak = max(heatmap[c.row][c.col] for c in unknown)
        best = [c for c in unknown if heatmap[c.row][c.col] == peak and peak > 0.0]
        if not best:
            best = list(unknown)
        return self._rng.choice(best)
