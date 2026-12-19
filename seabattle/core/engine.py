from __future__ import annotations

from .board import Board
from .models import (
    BOARD_SIZE,
    FLEET_SPEC,
    BoardView,
    Coord,
    GamePhase,
    PlayerId,
    ShotOutcome,
    ShotRecord,
)


class GameEngine:
    def __init__(
        self,
        size: int = BOARD_SIZE,
        fleet_spec: tuple[int, ...] = FLEET_SPEC,
        extra_turn_on_hit: bool = True,
        auto_reveal_perimeter: bool = False,
    ) -> None:
        self.size = size
        self.fleet_spec = tuple(fleet_spec)
        self.extra_turn_on_hit = extra_turn_on_hit
        self.auto_reveal_perimeter = auto_reveal_perimeter
        self._boards: dict[PlayerId, Board] = {
            PlayerId.PLAYER_ONE: Board(
                size=self.size,
                fleet_spec=self.fleet_spec,
                auto_reveal_perimeter=self.auto_reveal_perimeter,
            ),
            PlayerId.PLAYER_TWO: Board(
                size=self.size,
                fleet_spec=self.fleet_spec,
                auto_reveal_perimeter=self.auto_reveal_perimeter,
            ),
        }
        self._phase = GamePhase.SETUP
        self._current_turn = PlayerId.PLAYER_ONE
        self._winner: PlayerId | None = None
        self._history: list[ShotRecord] = []

    @property
    def phase(self) -> GamePhase:
        return self._phase

    @property
    def current_turn(self) -> PlayerId:
        return self._current_turn

    @property
    def winner(self) -> PlayerId | None:
        return self._winner

    @property
    def history(self) -> tuple[ShotRecord, ...]:
        return tuple(self._history)

    @property
    def turn_count(self) -> int:
        return len(self._history)

    def board_for(self, player: PlayerId) -> Board:
        return self._boards[player]

    def opponent_view(self, player: PlayerId) -> BoardView:
        return self._boards[player.opponent()].public_view()

    def start_game(self, starting_player: PlayerId = PlayerId.PLAYER_ONE) -> None:
        for player, board in self._boards.items():
            if not board.is_fleet_complete:
                raise ValueError(f"Fleet is incomplete for {player.value}")
        self._phase = GamePhase.PLAYING
        self._current_turn = starting_player
        self._winner = None
        self._history.clear()

    def fire(self, shooter: PlayerId, coord: Coord) -> ShotRecord:
        if self._phase is not GamePhase.PLAYING:
            raise RuntimeError("Game is not in progress")
        if shooter is not self._current_turn:
            raise ValueError(f"It is not {shooter.value}'s turn")

        target_board = self._boards[shooter.opponent()]
        outcome, sunk_ship, revealed_misses = target_board.receive_shot(coord)
        if outcome in (ShotOutcome.ALREADY_SHOT, ShotOutcome.OUT_OF_BOUNDS):
            return ShotRecord(
                turn=len(self._history),
                shooter=shooter,
                coord=coord,
                outcome=outcome,
            )

        record = ShotRecord(
            turn=len(self._history) + 1,
            shooter=shooter,
            coord=coord,
            outcome=outcome,
            sunk_ship=sunk_ship,
            revealed_misses=revealed_misses,
        )
        self._history.append(record)

        if target_board.all_sunk:
            self._phase = GamePhase.FINISHED
            self._winner = shooter
        elif outcome is ShotOutcome.MISS or not self.extra_turn_on_hit:
            self._current_turn = shooter.opponent()

        return record

    def reset(self) -> None:
        for board in self._boards.values():
            board.clear()
        self._phase = GamePhase.SETUP
        self._current_turn = PlayerId.PLAYER_ONE
        self._winner = None
        self._history.clear()

    def to_dict(self, viewer: PlayerId | None = None) -> dict[str, object]:
        reveal_all = viewer is None or self._phase is GamePhase.FINISHED
        boards_data = {
            player.value: board.to_dict(reveal_ships=(reveal_all or player is viewer))
            for player, board in self._boards.items()
        }
        return {
            "size": self.size,
            "fleet_spec": list(self.fleet_spec),
            "extra_turn_on_hit": self.extra_turn_on_hit,
            "phase": self._phase.value,
            "current_turn": self._current_turn.value,
            "winner": self._winner.value if self._winner is not None else None,
            "turn_count": self.turn_count,
            "boards": boards_data,
            "history": [record.to_dict() for record in self._history],
        }
