"""LucasChessCustom-Handoff policy cases adapted for PV recovery (072b9d2)."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import chess
import chess.engine

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "bin/Code/PlayAgainstEngine"))
import SeriousBlunders as policy


def response(board, score, san):
    """Build a legal line from the root, checking mate scores against the terminal board."""
    position = board.copy()
    pv = [position.push_san(token) for token in san.split()]
    if score.is_mate():
        assert position.is_checkmate() and position.turn == board.turn
        assert len(pv) == -2 * score.mate()
    return dict(score=chess.engine.PovScore(score, board.turn), pv=pv, depth=27)


def lines(board):
    white = board.turn == chess.WHITE
    best = response(board, chess.engine.Cp(420), "Nh3 d5 g3" if white else "Nh6 d4 g6")
    played = response(board, chess.engine.Cp(400), "Nf3 d5 g3" if white else "Nf6 d4 g6")
    # Open the opponent's queen diagonal unless their e-pawn has already moved.
    if white:
        reply = "e5" if board.piece_at(chess.E7) else "h6"
        mating_line = f"Nf3 {reply} Ng1 Nc6 f3 d6 g4 Qh4#"
    else:
        reply = "e4" if board.piece_at(chess.E2) else "h3"
        mating_line = f"Nf6 {reply} Ng8 Nc3 f6 d3 g5 Qh5#"
    mate = response(board, chess.engine.Mate(-4), mating_line)
    return best, played, mate


def positions():
    # Retain the two original starts and also test their exact color mirrors.
    initial = chess.Board()
    after_e4 = chess.Board()
    after_e4.push_san("e4")
    for board in (initial, after_e4):
        yield board
        yield board.mirror()


class PolicyV2(unittest.TestCase):
    def assess(self, board, tutor_mates, responses, roots, expected_stop, status, decision):
        best, played = list(board.legal_moves)[:2]
        engine = MagicMock()
        engine.id = {"name": "Stockfish 19"}
        engine.analyse.side_effect = responses
        with tempfile.TemporaryDirectory() as tmp, patch.object(chess.engine.SimpleEngine, "popen_uci") as create:
            create.return_value.__enter__.return_value = engine
            log = Path(tmp) / "audit"
            stop, notice = policy.assess(
                board.fen(), played.uci(),
                SimpleNamespace(mate=tutor_mates[0], puntos=420, movimiento=best.uci),
                SimpleNamespace(mate=tutor_mates[1], puntos=0), 200, 300, log,
            )
            record = json.loads(log.read_text(encoding="utf-8"))
        self.assertEqual(bool(stop), expected_stop)
        self.assertEqual(record["status"], status)
        self.assertEqual(record["decision"], decision)
        self.assertEqual(record["final_decision"], "stop" if expected_stop else decision)
        self.assertEqual(engine.analyse.call_count, len(responses))
        if responses:
            calls = engine.analyse.call_args_list
            self.assertEqual(calls[0].kwargs, {"multipv": 3})
            self.assertEqual([c.kwargs["root_moves"] for c in calls[1:]], [[root] for root in roots])
            self.assertEqual(record["pv_evidence_complete"], status == "completed")
        else:
            create.assert_not_called()
        if decision in ("warning", "inconclusive"):
            self.assertTrue(notice)
        return record

    def test_historical_policy(self):
        for board in positions():
            best, played, mate = lines(board)
            root = played["pv"][0]
            self.assertEqual(list(board.legal_moves)[:2], [best["pv"][0], root])
            for label, tutor, selected, stop in (
                ("avoidable mate", (0, -3), mate, True),
                ("engine disagreement", (0, -3), played, False),
                ("compensated loss", (0, 0), played, False),
            ):
                with self.subTest(fen=board.fen(), case=label):
                    self.assess(board, tutor, [[best], selected], [root], stop,
                                "completed", "mate" if stop else "continue")
            with self.subTest(fen=board.fen(), case="existing mate"):
                # The historical (-5, -3) scores never require a confirmation engine.
                self.assess(board, (-5, -3), [], [], False, "skipped", "continue")

    def test_complete_multipv_warning(self):
        for board in positions():
            with self.subTest(fen=board.fen()):
                best, played, _ = lines(board)
                played["score"] = chess.engine.PovScore(chess.engine.Cp(170), board.turn)
                self.assess(board, (0, 0), [[best, played]], [], False, "completed", "warning")

    def test_recover_both_roots(self):
        for board in positions():
            with self.subTest(fen=board.fen()):
                best, _, mate = lines(board)
                short = [dict(info, pv=info["pv"][:1]) for info in (best, mate)]
                record = self.assess(board, (0, -3), [short, mate, best],
                                     [mate["pv"][0], best["pv"][0]], True, "completed", "mate")
                for role in ("best", "played"):
                    evidence = record["pv_evidence"][role]
                    self.assertEqual(evidence["original_issue"], "truncated_pv")
                    self.assertIsNone(evidence["final_issue"])

    def test_inconclusive_after_recovery(self):
        for board in positions():
            for failed in ("best", "played"):
                with self.subTest(fen=board.fen(), failed=failed):
                    best, _, mate = lines(board)
                    root = mate["pv"][0]
                    if failed == "best":
                        responses = [[dict(best, pv=best["pv"][:1])], mate, dict(best, pv=[])]
                        roots = [root, best["pv"][0]]
                    else:
                        responses = [[best], dict(mate, pv=[root])]
                        roots = [root]
                    record = self.assess(board, (0, -3), responses, roots, False,
                                         "inconclusive", "inconclusive")
                    self.assertEqual(record["reason"], "insufficient_pv")
                    self.assertFalse(record["pv_evidence"][failed]["complete"])


if __name__ == "__main__":
    unittest.main()
