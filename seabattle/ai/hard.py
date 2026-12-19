from __future__ import annotations

from collections import Counter

from seabattle.core import Board, BoardView, CellState, Coord

from .base import BotDifficulty, BotStrategy, Heatmap
from .placement import place_fleet_tactically


class HardBot(BotStrategy):
    name = "Hard"
    difficulty = BotDifficulty.HARD

    def place_fleet(self, board: Board) -> None:
        place_fleet_tactically(board, rng=self._rng)

    def compute_heatmap(self, view: BoardView) -> Heatmap:
        size = view.size
        grid = [[0.0 for _ in range(size)] for _ in range(size)]
        if not view.remaining_lengths:
            return grid

        cells = view.cells
        hit_state = CellState.HIT
        hit_set = {
            (r, c)
            for r in range(size)
            for c in range(size)
            if cells[r][c] is hit_state
        }
        if hit_set:
            return self._compute_target_heatmap(cells, size, view.remaining_lengths, grid, hit_set)
        return self._compute_search_heatmap(cells, size, view.remaining_lengths, grid)

    def _compute_target_heatmap(
        self,
        cells: tuple[tuple[CellState, ...], ...],
        size: int,
        remaining_lengths: tuple[int, ...],
        grid: Heatmap,
        hit_set: set[tuple[int, int]],
    ) -> Heatmap:
        unknown = CellState.UNKNOWN
        hit_state = CellState.HIT
        multi_counts = Counter(length for length in remaining_lengths if length >= 2)
        candidates: list[tuple[int, int, int, int, int, int]] = []
        max_overlap = 0

        for length, ship_count in multi_counts.items():
            for r in range(size):
                row_cells = cells[r]
                for c in range(size - length + 1):
                    overlap = 0
                    valid = True
                    for i in range(length):
                        state = row_cells[c + i]
                        if state is hit_state:
                            overlap += 1
                        elif state is not unknown:
                            valid = False
                            break
                    if not valid or overlap == 0:
                        continue
                    if self._touches_external_hit_rect(r, c, r + 1, c + length, hit_set, size):
                        continue
                    if overlap > max_overlap:
                        max_overlap = overlap
                    candidates.append((r, c, length, 0, overlap, ship_count))

            for r in range(size - length + 1):
                for c in range(size):
                    overlap = 0
                    valid = True
                    for i in range(length):
                        state = cells[r + i][c]
                        if state is hit_state:
                            overlap += 1
                        elif state is not unknown:
                            valid = False
                            break
                    if not valid or overlap == 0:
                        continue
                    if self._touches_external_hit_rect(r, c, r + length, c + 1, hit_set, size):
                        continue
                    if overlap > max_overlap:
                        max_overlap = overlap
                    candidates.append((r, c, length, 1, overlap, ship_count))

        for r, c, length, orientation, overlap, ship_count in candidates:
            if overlap != max_overlap:
                continue
            weight = float(ship_count)
            if orientation == 0:
                for i in range(length):
                    if cells[r][c + i] is unknown:
                        grid[r][c + i] += weight
            else:
                for i in range(length):
                    if cells[r + i][c] is unknown:
                        grid[r + i][c] += weight

        has_target = False
        for r in range(size):
            row_cells = cells[r]
            row_grid = grid[r]
            for c in range(size):
                if row_cells[c] is unknown and row_grid[c] > 0.0:
                    has_target = True
                    break
            if has_target:
                break

        if not has_target:
            for hr, hc in hit_set:
                for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                    nr, nc = hr + dr, hc + dc
                    if 0 <= nr < size and 0 <= nc < size and cells[nr][nc] is unknown:
                        grid[nr][nc] = 1.0
        return grid

    def _compute_search_heatmap(
        self,
        cells: tuple[tuple[CellState, ...], ...],
        size: int,
        remaining_lengths: tuple[int, ...],
        grid: Heatmap,
    ) -> Heatmap:
        unknown = CellState.UNKNOWN
        multi_lengths = [length for length in remaining_lengths if length >= 2]
        if multi_lengths:
            counts = Counter(multi_lengths)
            for length, ship_count in counts.items():
                weight = float(ship_count * length)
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
                open_neighbors = 0
                for rr in range(r_min, r_max):
                    n_row = cells[rr]
                    for cc in range(c_min, c_max):
                        if (rr != r or cc != c) and n_row[cc] is unknown:
                            open_neighbors += 1
                row_grid[c] = 1.0 + 0.15 * open_neighbors
        return grid

    @staticmethod
    def _touches_external_hit_rect(
        r_start: int,
        c_start: int,
        r_end: int,
        c_end: int,
        hit_set: set[tuple[int, int]],
        size: int,
    ) -> bool:
        rr_min = r_start - 1 if r_start > 0 else 0
        rr_max = r_end + 1 if r_end + 1 < size else size
        cc_min = c_start - 1 if c_start > 0 else 0
        cc_max = c_end + 1 if c_end + 1 < size else size
        for rr in range(rr_min, rr_max):
            for cc in range(cc_min, cc_max):
                if r_start <= rr < r_end and c_start <= cc < c_end:
                    continue
                if (rr, cc) in hit_set:
                    return True
        return False

    def choose_shot(self, view: BoardView) -> Coord:
        size = view.size
        cells = view.cells
        unknown = CellState.UNKNOWN
        heatmap = self.compute_heatmap(view)
        peak = -1.0
        best: list[Coord] = []
        for r in range(size):
            row_cells = cells[r]
            row_heat = heatmap[r]
            for c in range(size):
                if row_cells[c] is unknown:
                    value = row_heat[c]
                    if value > peak + 1e-9:
                        peak = value
                        best = [Coord(r, c)]
                    elif abs(value - peak) <= 1e-9:
                        best.append(Coord(r, c))
        if not best:
            raise ValueError("No available targets")
        return self._rng.choice(best)
