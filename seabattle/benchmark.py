from __future__ import annotations

import argparse
from dataclasses import dataclass
import random
import statistics
import time

from seabattle.ai import BotDifficulty, BotStrategy, create_bot, place_fleet_tactically
from seabattle.core import (
    Board,
    GameEngine,
    GamePhase,
    PlayerId,
    ShotOutcome,
    place_fleet_randomly,
)


@dataclass(frozen=True, slots=True)
class BenchmarkResult:
    bot_name: str
    games: int
    mean_shots: float
    median_shots: float
    p95_shots: float
    min_shots: int
    max_shots: int
    elapsed_seconds: float


def simulate_single_board_game(bot: BotStrategy, board: Board) -> int:
    bot.reset()
    while not board.all_sunk:
        coord = bot.choose_shot(board.public_view())
        outcome, _, _ = board.receive_shot(coord)
        if outcome in (ShotOutcome.ALREADY_SHOT, ShotOutcome.OUT_OF_BOUNDS):
            raise RuntimeError(f"Bot {bot.name} made invalid shot {coord.to_label()}: {outcome.value}")
    return board.fired_shots_count


def run_benchmark(
    difficulty: BotDifficulty,
    games: int = 500,
    seed: int = 42,
    tactical_targets: bool = False,
) -> BenchmarkResult:
    board_rng = random.Random(seed)
    bot = create_bot(difficulty, rng=random.Random(seed + 1000))
    shots: list[int] = []

    started = time.perf_counter()
    for _ in range(games):
        board = Board()
        if tactical_targets:
            place_fleet_tactically(board, rng=board_rng)
        else:
            place_fleet_randomly(board, rng=board_rng)
        shots.append(simulate_single_board_game(bot, board))
    elapsed = time.perf_counter() - started

    sorted_shots = sorted(shots)
    p95_index = min(len(sorted_shots) - 1, int(0.95 * len(sorted_shots)))
    return BenchmarkResult(
        bot_name=bot.name,
        games=games,
        mean_shots=statistics.fmean(sorted_shots),
        median_shots=float(statistics.median(sorted_shots)),
        p95_shots=float(sorted_shots[p95_index]),
        min_shots=sorted_shots[0],
        max_shots=sorted_shots[-1],
        elapsed_seconds=elapsed,
    )


def run_head_to_head(
    first: BotDifficulty,
    second: BotDifficulty,
    games: int = 200,
    seed: int = 42,
) -> tuple[int, int]:
    first_wins = 0
    second_wins = 0

    for game_index in range(games):
        engine = GameEngine()
        bots = {
            PlayerId.PLAYER_ONE: create_bot(first, rng=random.Random(seed + game_index * 2)),
            PlayerId.PLAYER_TWO: create_bot(second, rng=random.Random(seed + game_index * 2 + 1)),
        }
        for player, bot in bots.items():
            bot.place_fleet(engine.board_for(player))

        starter = PlayerId.PLAYER_ONE if game_index % 2 == 0 else PlayerId.PLAYER_TWO
        engine.start_game(starting_player=starter)

        while engine.phase is GamePhase.PLAYING:
            active = engine.current_turn
            shot = bots[active].choose_shot(engine.opponent_view(active))
            record = engine.fire(active, shot)
            if record.outcome in (ShotOutcome.ALREADY_SHOT, ShotOutcome.OUT_OF_BOUNDS):
                raise RuntimeError(f"Bot {bots[active].name} made invalid shot {shot.to_label()}")

        if engine.winner is PlayerId.PLAYER_ONE:
            first_wins += 1
        elif engine.winner is PlayerId.PLAYER_TWO:
            second_wins += 1

    return first_wins, second_wins


def format_results_table(results: list[BenchmarkResult]) -> str:
    header = (
        f"{'Bot':<14} | {'Games':>5} | {'Mean':>6} | {'Median':>6} | "
        f"{'P95':>5} | {'Min':>3} | {'Max':>3} | {'Time':>6}"
    )
    divider = "-" * len(header)
    lines = [header, divider]
    for r in results:
        lines.append(
            f"{r.bot_name:<14} | {r.games:>5} | {r.mean_shots:>6.2f} | {r.median_shots:>6.1f} | "
            f"{r.p95_shots:>5.0f} | {r.min_shots:>3} | {r.max_shots:>3} | {r.elapsed_seconds:>5.2f}s"
        )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Benchmark SeaBattle AI strategies")
    parser.add_argument("--games", type=int, default=500)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--tactical", action="store_true")
    parser.add_argument("--duel", action="store_true")
    args = parser.parse_args(argv)

    order = [
        BotDifficulty.EASY,
        BotDifficulty.CLASSIC_V1,
        BotDifficulty.MEDIUM,
        BotDifficulty.HARD,
    ]
    results = [
        run_benchmark(difficulty, games=args.games, seed=args.seed, tactical_targets=args.tactical)
        for difficulty in order
    ]
    target_mode = "tactical" if args.tactical else "random"
    print(f"Single-board benchmark ({target_mode} fleets, seed={args.seed}):")
    print(format_results_table(results))

    if args.duel:
        duel_games = min(args.games, 200)
        print(f"\nHead-to-head duels ({duel_games} games each, seed={args.seed}):")
        for challenger in (BotDifficulty.CLASSIC_V1, BotDifficulty.MEDIUM):
            c_wins, h_wins = run_head_to_head(challenger, BotDifficulty.HARD, games=duel_games, seed=args.seed)
            c_name = create_bot(challenger).name
            h_pct = (h_wins / duel_games) * 100.0 if duel_games else 0.0
            print(f"{c_name} vs Hard: {c_wins} - {h_wins} (Hard win rate: {h_pct:.1f}%)")


if __name__ == "__main__":
    main()
