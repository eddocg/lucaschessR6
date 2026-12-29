"""Ordinary Tutor regression for 7.Bxf6 against Pavel."""
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

BIN = Path(__file__).resolve().parents[1] / "bin"
sys.path.insert(0, str(BIN))
sys.path.insert(0, str(BIN / "OS" / sys.platform))

from PySide6 import QtWidgets
import Code
import Code.Procesador
from Code.Analysis.AnalysisEval import AnalysisEval
from Code.Base import Game, Move
from Code.Base.Constantes import INACCURACY, ST_PLAYING
from Code.PlayAgainstEngine import ManagerPlayAgainstEngine as play

FEN = "r2qkb1r/ppp1pp2/2n2np1/3p1bBp/3P4/5NP1/PPP1PPBP/RN1Q1RK1 w kq - 2 7"


class TutorIntervention(unittest.TestCase):
    def setUp(self):
        self.app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
        config = SimpleNamespace(
            x_menu_points=10, x_menu_bold=False, x_save_tutor_variations=False,
            x_tutor_diftype=INACCURACY, x_eval_curve_degree=30, x_eval_limit_score=2000,
            x_eval_blunder=15.5, x_eval_mistake=7.5, x_eval_inaccuracy=3.3,
        )
        self.enterContext(patch.object(Code, "configuration", config, create=True))
        self.enterContext(patch.object(Code, "analysis_eval", AnalysisEval(), create=True))
        self.enterContext(patch.object(play, "_", lambda text: text, create=True))
        self.enterContext(patch.object(play.Iconos, "iget", return_value=None))
        self.enterContext(patch.object(play.OpponentHandoffTrace, "start", return_value=None))
        self.tutor = self.enterContext(patch.object(play.Tutor, "Tutor"))
        self.tutor.return_value.elegir.return_value = False
        self.choices = []

        def select(menu):
            self.choices.extend(a.text() for a in menu.actions() if not a.isSeparator())
            return self.choice

        self.enterContext(patch.object(play.QTDialogs.LCMenu, "lanza", select))
        m = self.manager = object.__new__(play.ManagerPlayAgainstEngine)
        m.configuration = config
        m.game = Game.Game(fen=FEN)
        ok, error, self.move = Move.get_game_move(m.game, m.game.last_position, "g5", "f6", "")
        self.assertTrue(ok, error)
        m.state = ST_PLAYING
        m.is_tutor_enabled = m.chance = m.disable_user_time = True
        m.serious_only = m.play_while_win = m.timed = m.is_tutor_analysing = False
        m.human_is_playing = m.is_engine_side_white = False
        m.hints = 999
        m.game_over_message_pww = None
        m.cache_analysis = {}
        m.summary = {}
        m.time_used_user = 1.0
        m.main_window = QtWidgets.QWidget()
        m.main_window.pensando_tutor = MagicMock()
        m.main_window.cursor_out_board = MagicMock()
        for attr in (
            "board", "tc_player", "tutor_book", "manager_tutor", "listaOpeningsStd",
            "beep_error", "beep_extended", "move_the_pieces", "enable_toolbar",
            "activate_side", "play_human", "play_rival", "goto_end", "set_side_indicator",
            "refresh", "pon_toolbar", "set_label2",
        ):
            setattr(m, attr, MagicMock())
        m.add_move = m.game.add_move
        m.tutor_book.si_esta.return_value = False
        best = MagicMock(puntos=110, mate=0)
        user = MagicMock(puntos=19, mate=0)
        best.abbrev_text_base.return_value = "+1.10"
        user.abbrev_text_base.return_value = "+0.19"
        r = m.mrm_tutor = MagicMock()
        r.rm_best.return_value = r.best_rm_ordered.return_value = best
        r.search_rm.return_value = (user, 8)
        r.dif_points_best.return_value = (110, 19)
        r.num_better_move_than.return_value = 8
        r.set_nag_color.return_value = (INACCURACY, 0)

    def choose(self, choice):
        self.choice = choice
        result = self.manager.player_has_moved(self.move)
        self.assertEqual(self.choices, [
            "There are 8 best movements", "&1. Show tutor (+1.10)",
            "&2. Try again", "&3. Select my move (+0.19)",
        ])
        self.app.processEvents()
        return result

    def test_original_move(self):
        self.assertTrue(self.choose("user"))
        self.tutor.assert_not_called()
        self.assertEqual(len(self.manager.game), 1)
        self.assertEqual(self.manager.game.move(0).movimiento(), "g5f6")
        self.manager.play_rival.assert_called_once_with()

    def test_retry(self):
        self.assertFalse(self.choose("try"))
        self.assert_restored()
        self.manager.play_human.assert_called_once_with()

    def assert_restored(self):
        m = self.manager
        self.assertTrue(m.human_is_playing)
        m.activate_side.assert_called_once_with(True)
        m.tc_player.restart.assert_called_once_with()
        self.assertEqual(len(m.game), 0)
        m.play_rival.assert_not_called()

    def test_show_tutor(self):
        self.assertTrue(self.choose("tutor"))
        self.tutor.return_value.elegir.assert_called_once()
        self.manager.play_rival.assert_called_once_with()

    def run_serious_move(self, loss):
        """Deliver a simulated engine result through the real manager callback."""
        m = self.manager
        m._init_vars(dict(ISWHITE=False, WITH_LIMIT_PWW=True, SERIOUS_ONLY=True))
        m.is_tutor_enabled = m.tutor_con_flechas = False
        m.hints = m.ayudas_iniciales = 0
        m.game = Game.Game(fen="r1bqkb1r/1ppp1ppp/p1n2n2/4p3/B3P3/5N2/PPPP1PPP/RNBQ1RK1 b kq - 3 5")
        ok, error, move = Move.get_game_move(m.game, m.game.last_position, "c6", "b4", "")
        self.assertTrue(ok, error)
        m.configuration.paths = MagicMock()
        m.configuration.paths.folder_userdata.return_value = "."
        m.is_finished = MagicMock(return_value=False)
        m._start_serious_validation = MagicMock()
        m._finish_player_move = MagicMock(return_value=True)
        response = m.mrm_tutor
        best = response.best_rm_ordered()
        best.movimiento.return_value = "f8e7"
        best.from_sq, best.to_sq, best.puntos = "f8", "e7", -34
        response.search_rm.return_value[0].puntos = -34 - loss
        response.dif_points_best.return_value = (-34, -34 - loss)
        m.manager_tutor.get_current_mrm.return_value = response
        m.analyze_begin()
        m.manager_tutor.analyze_tutor.assert_called_once()
        m.player_has_moved_a1h8 = move
        with patch("Code.PlayAgainstEngine.SeriousBlunders._append_audit", return_value=True):
            m.manager_tutor.analyze_tutor.call_args.args[1]("f8e7")
        self.tutor.assert_not_called()

    def test_independent_warning(self):
        self.run_serious_move(256)
        m = self.manager
        m._start_serious_validation.assert_not_called()
        m.set_label2.assert_called_once()
        self.assertIn("256 cp", m.set_label2.call_args.args[0])
        m._finish_player_move.assert_called_once()

    def test_independent_confirmation(self):
        self.run_serious_move(350)
        m = self.manager
        m._start_serious_validation.assert_called_once()
        request = m._start_serious_validation.call_args.args[0]
        self.assertEqual(request.played_uci, "c6b4")
        self.assertEqual((request.warn_cp, request.investigate_cp), (200, 300))
        m._finish_player_move.assert_not_called()

    def test_missing_analysis(self):
        m = self.manager
        m.serious_only = m.play_while_win = True
        m.is_tutor_enabled = False
        m.mrm_tutor = None
        m.manager_tutor.analyze_move.return_value = (None, -1)
        self.assertFalse(m.player_has_moved(self.move))
        m.set_label2.assert_called_once_with("Automatic evaluation is unavailable. Try the move again.")
        m.enable_toolbar.assert_called_once_with()
        self.assertEqual(m.state, ST_PLAYING)
        self.assert_restored()


if __name__ == "__main__":
    unittest.main()
