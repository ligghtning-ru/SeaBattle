from __future__ import annotations

import random

from seabattle.core import BoardView, CellState, Coord

from .base import BotDifficulty, BotStrategy, Heatmap


class ClassicV1Bot(BotStrategy):
    name = "Classic (v1)"
    difficulty = BotDifficulty.CLASSIC_V1

    def __init__(self, rng: random.Random | None = None) -> None:
        super().__init__(rng)
        self._mode = "random"
        self._prev_sunk_count = 0
        self._prev_hits: set[Coord] = set()
        self._hunt_anchor: Coord | None = None
        self._chess_queue: list[Coord] = []
        self._chess_size = 0

    def reset(self) -> None:
        self._mode = "random"
        self._prev_sunk_count = 0
        self._prev_hits = set()
        self._hunt_anchor = None
        self._chess_queue = []
        self._chess_size = 0

    def _ensure_chess_queue(self, size: int) -> None:
        if self._chess_size != size:
            self._chess_queue = [
                Coord(r, c)
                for r in range(size)
                for c in range(size)
                if (r + c) % 2 == 0
            ]
            self._rng.shuffle(self._chess_queue)
            self._chess_size = size

    def _resolve_mode(self, view: BoardView) -> tuple[str, Coord | None]:
        mode = self._mode
        anchor = self._hunt_anchor
        current_sunk = len(view.sunk_ships)
        current_hits = set(view.unresolved_hits())

        if current_sunk > self._prev_sunk_count:
            mode = "probability"
            anchor = None
        else:
            new_hits = current_hits - self._prev_hits
            if new_hits:
                mode = "hunt"
                anchor = sorted(new_hits, key=lambda c: (c.row, c.col))[-1]
            elif mode == "hunt" and not current_hits:
                mode = "probability"
                anchor = None
        return mode, anchor

    def _sync_mode(self, view: BoardView) -> None:
        self._mode, self._hunt_anchor = self._resolve_mode(view)
        self._prev_sunk_count = len(view.sunk_ships)
        self._prev_hits = set(view.unresolved_hits())

    def _v1_probability_map(self, view: BoardView) -> Heatmap:
        size = view.size
        cells = view.cells
        unknown = CellState.UNKNOWN
        grid = [[0.0 for _ in range(size)] for _ in range(size)]
        if not view.remaining_lengths:
            return grid

        if max(view.remaining_lengths) <= 2:
            for r in range(size):
                r_min = r - 1 if r > 0 else 0
                r_max = r + 2 if r + 2 < size else size
                row_cells = cells[r]
                row_grid = grid[r]
                for c in range(size):
                    if row_cells[c] is not unknown:
                        continue
                    c_min = c - 1 if c > 0 else 0
                    c_max = c + 2 if c + 2 < size else size
                    checked_around = 0
                    for rr in range(r_min, r_max):
                        n_row = cells[rr]
                        for cc in range(c_min, c_max):
                            if (rr != r or cc != c) and n_row[cc] is not unknown:
                                checked_around += 1
                    row_grid[c] = float(checked_around * 10)
            return grid

        for length in view.remaining_lengths:
            weight = float(length * 2)
            for r in range(size):
                row_cells = cells[r]
                row_grid = grid[r]
                for c in range(size):
                    if c + length < size:
                        valid = True
                        for i in range(length):
                            if row_cells[c + i] is not unknown:
                                valid = False
                                break
                        if valid:
                            for i in range(length):
                                row_grid[c + i] += weight
                    if r + length < size:
                        valid = True
                        for i in range(length):
                            if cells[r + i][c] is not unknown:
                                valid = False
                                break
                        if valid:
                            for i in range(length):
                                grid[r + i][c] += weight
        return grid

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
                if cells[nr][nc] is unknown:
                    score += 1
        return score

    def _hunt_targets(self, view: BoardView, anchor: Coord | None) -> list[Coord]:
        if anchor is None:
            return []
        return [
            neighbor
            for neighbor in anchor.neighbors(include_diagonals=False, size=view.size)
            if view.state_at(neighbor) is CellState.UNKNOWN
        ]

    def compute_heatmap(self, view: BoardView) -> Heatmap:
        size = view.size
        grid = [[0.0 for _ in range(size)] for _ in range(size)]
        mode, anchor = self._resolve_mode(view)

        if mode == "hunt":
            targets = self._hunt_targets(view, anchor)
            if targets:
                for coord in targets:
                    grid[coord.row][coord.col] = 1.0
                return grid
            mode = "chessboard"

        if mode == "probability":
            return self._v1_probability_map(view)

        if mode == "chessboard":
            for coord in view.unknown_cells():
                if (coord.row + coord.col) % 2 == 0:
                    grid[coord.row][coord.col] = 1.0
            return grid

        for coord in view.unknown_cells():
            grid[coord.row][coord.col] = 1.0
        return grid

    def choose_shot(self, view: BoardView) -> Coord:
        unknown = view.unknown_cells()
        if not unknown:
            raise ValueError("No available targets")

        self._sync_mode(view)

        if self._mode == "hunt":
            targets = self._hunt_targets(view, self._hunt_anchor)
            if targets:
                return self._rng.choice(targets)
            self._mode = "chessboard"

        if self._mode == "probability":
            pmap = self._v1_probability_map(view)
            peak = max(pmap[c.row][c.col] for c in unknown)
            targets = [c for c in unknown if pmap[c.row][c.col] == peak]
            if len(targets) > 1:
                scored = [(self._open_ray_score(c, view), c) for c in targets]
                best_score = max(s for s, _ in scored)
                return self._rng.choice([c for s, c in scored if s == best_score])
            return targets[0]

        if self._mode == "chessboard":
            self._ensure_chess_queue(view.size)
            for coord in self._chess_queue:
                if view.state_at(coord) is CellState.UNKNOWN:
                    return coord
            return self._rng.choice(unknown)

        return self._rng.choice(unknown)
