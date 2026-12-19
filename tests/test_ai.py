import random

import pytest

from seabattle.ai import (
    BotDifficulty,
    HardBot,
    MediumBot,
    create_bot,
    normalize_heatmap,
    place_fleet_tactically,
)
from seabattle.ai.placement import _score_layout
from seabattle.benchmark import (
    format_results_table,
    run_benchmark,
    run_head_to_head,
    simulate_single_board_game,
)
from seabattle.core import Board, Coord, Orientation, place_fleet_randomly

ALL_DIFFICULTIES = (
    BotDifficulty.EASY,
    BotDifficulty.CLASSIC_V1,
    BotDifficulty.MEDIUM,
    BotDifficulty.HARD,
)


@pytest.mark.parametrize("difficulty", ALL_DIFFICULTIES)
def test_all_bots_complete_games_without_invalid_shots(difficulty: BotDifficulty) -> None:
    board_rng = random.Random(101)
    bot = create_bot(difficulty, rng=random.Random(202))

    for _ in range(10):
        board = Board()
        place_fleet_randomly(board, rng=board_rng)
        shots = simulate_single_board_game(bot, board)
        assert board.all_sunk
        assert 0 < shots <= 100


@pytest.mark.parametrize("difficulty", ALL_DIFFICULTIES)
def test_heatmaps_match_board_dimensions_and_zero_out_known_cells(difficulty: BotDifficulty) -> None:
    board = Board()
    place_fleet_randomly(board, rng=random.Random(303))
    bot = create_bot(difficulty, rng=random.Random(404))

    for _ in range(15):
        if board.all_sunk:
            break
        view = board.public_view()
        heatmap = bot.compute_heatmap(view)
        assert len(heatmap) == board.size
        assert all(len(row) == board.size for row in heatmap)
        for r in range(board.size):
            for c in range(board.size):
                value = heatmap[r][c]
                assert value >= 0.0
                if Coord(r, c) in board.shots:
                    assert value == 0.0

        normalized = normalize_heatmap(heatmap)
        assert all(0.0 <= val <= 1.0 for row in normalized for val in row)
        coord = bot.choose_shot(view)
        board.receive_shot(coord)


def test_normalize_heatmap_handles_all_zeros() -> None:
    zeros = [[0.0, 0.0], [0.0, 0.0]]
    assert normalize_heatmap(zeros) == zeros


def test_hard_bot_locks_axis_on_two_adjacent_hits() -> None:
    board = Board(size=10, fleet_spec=(3,))
    board.place_ship(3, Coord(4, 3), Orientation.HORIZONTAL)
    board.receive_shot(Coord(4, 6))
    board.receive_shot(Coord(4, 4))
    board.receive_shot(Coord(4, 5))

    bot = HardBot(rng=random.Random(1))
    assert bot.choose_shot(board.public_view()) == Coord(4, 3)


def test_hard_bot_fills_gap_between_hits() -> None:
    board = Board(size=10, fleet_spec=(3,))
    board.place_ship(3, Coord(4, 3), Orientation.HORIZONTAL)
    board.receive_shot(Coord(4, 2))
    board.receive_shot(Coord(4, 6))
    board.receive_shot(Coord(4, 3))
    board.receive_shot(Coord(4, 5))

    bot = HardBot(rng=random.Random(1))
    assert bot.choose_shot(board.public_view()) == Coord(4, 4)


def test_medium_and_hard_bot_cover_right_and_bottom_edges() -> None:
    board = Board(size=10, fleet_spec=(4,))
    board.place_ship(4, Coord(0, 9), Orientation.VERTICAL)
    for r in range(10):
        for c in range(10):
            if c == 9 and 0 <= r <= 3:
                continue
            board.receive_shot(Coord(r, c))

    view = board.public_view()
    for bot in (MediumBot(rng=random.Random(1)), HardBot(rng=random.Random(1))):
        heatmap = bot.compute_heatmap(view)
        for r in range(4):
            assert heatmap[r][9] > 0.0


def test_tactical_placement_valid_deterministic_and_edge_biased() -> None:
    first = Board()
    second = Board()
    place_fleet_tactically(first, rng=random.Random(999))
    place_fleet_tactically(second, rng=random.Random(999))
    assert [(s.length, s.origin, s.orientation) for s in first.ships] == [
        (s.length, s.origin, s.orientation) for s in second.ships
    ]

    tactical_scores: list[float] = []
    random_scores: list[float] = []
    t_rng = random.Random(55)
    r_rng = random.Random(55)
    for _ in range(30):
        t_board = Board()
        place_fleet_tactically(t_board, rng=t_rng)
        assert t_board.is_fleet_complete
        tactical_scores.append(_score_layout(t_board))

        r_board = Board()
        place_fleet_randomly(r_board, rng=r_rng)
        random_scores.append(_score_layout(r_board))

    assert sum(tactical_scores) / len(tactical_scores) > sum(random_scores) / len(random_scores)


def test_hard_bot_outperforms_easy_and_classic_v1() -> None:
    easy = run_benchmark(BotDifficulty.EASY, games=100, seed=7)
    classic = run_benchmark(BotDifficulty.CLASSIC_V1, games=100, seed=7)
    medium = run_benchmark(BotDifficulty.MEDIUM, games=100, seed=7)
    hard = run_benchmark(BotDifficulty.HARD, games=100, seed=7)

    assert hard.mean_shots < easy.mean_shots
    assert hard.mean_shots < classic.mean_shots
    assert medium.mean_shots < classic.mean_shots
    assert hard.mean_shots < 57.0


def test_head_to_head_and_table_formatting() -> None:
    first_wins, second_wins = run_head_to_head(
        BotDifficulty.CLASSIC_V1,
        BotDifficulty.HARD,
        games=20,
        seed=11,
    )
    assert first_wins + second_wins == 20

    results = [
        run_benchmark(difficulty, games=5, seed=3)
        for difficulty in ALL_DIFFICULTIES
    ]
    table = format_results_table(results)
    for name in ("Easy", "Classic (v1)", "Medium", "Hard"):
        assert name in table


@pytest.mark.parametrize("difficulty", ALL_DIFFICULTIES)
def test_bots_avoid_sunk_ship_perimeter_without_board_hints(difficulty: BotDifficulty) -> None:
    board = Board(size=10, fleet_spec=(2, 1))
    sunk_target = board.place_ship(2, Coord(4, 4), Orientation.HORIZONTAL)
    board.place_ship(1, Coord(0, 0), Orientation.HORIZONTAL)

    board.receive_shot(Coord(4, 4))
    board.receive_shot(Coord(4, 5))
    view = board.public_view()

    bot = create_bot(difficulty, rng=random.Random(17))
    heatmap = bot.compute_heatmap(view)
    perimeter = sunk_target.perimeter(board.size)

    for cell in perimeter:
        assert heatmap[cell.row][cell.col] == 0.0

    for _ in range(10):
        choice = bot.choose_shot(view)
        assert choice not in perimeter
