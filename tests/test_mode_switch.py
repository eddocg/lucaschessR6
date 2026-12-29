"""Two real games in one Qt session. Requires the platform runtime and Stockfish."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
FEN = "rnbqkbnr/pppp1ppp/8/4p3/8/5P2/PPPPP1PP/RNBQKBNR w KQkq e6 0 2"


class ModeSwitch(unittest.TestCase):
    def test_restore_ordinary_tutor(self):
        # Keep QApplication, Lucas Chess globals, and all settings in a disposable process.
        with tempfile.TemporaryDirectory() as home:
            subprocess.run(
                [sys.executable, "-B", str(Path(__file__).resolve()), "--session"],
                cwd=ROOT / "bin", env=dict(os.environ, LUCASCHESS_HOME=home),
                check=True, timeout=120,
            )


def run_session():
    sys.argv = [str(ROOT / "bin" / "LucasR.py")]
    sys.path.insert(0, str(ROOT / "bin"))
    import Code
    from Code import Procesador
    from Code.Config.ConfigPaths import ConfigPaths
    from Code.Main import LucasChessGui
    from Code.PlayAgainstEngine import ManagerPlayAgainstEngine as play
    from Code.PlayAgainstEngine.WPlayAgainstEngine import WPlayAgainstEngine
    from PySide6 import QtTest, QtWidgets

    processor = Procesador.Procesador()
    processor.set_version(Code.VERSION)
    home = os.environ["LUCASCHESS_HOME"]
    with patch.object(ConfigPaths, "_get_userdata_folder", return_value=home):
        # Skip only first-run prompts, updates and the startup puzzle.
        def initialize():
            Code.configuration.paths.is_first_time = False
            Code.configuration.x_check_for_update = False
            Code.configuration.x_show_puzzles_on_startup = False
            Procesador.Procesador.iniciar_gui(processor)

        def exercise(*args):
            try:
                for serious in (True, False):
                    dialog = WPlayAgainstEngine(processor, "Mode switch", True)
                    if serious:
                        dialog.gb_pww.setChecked(True)
                        dialog.serious.setChecked(True)
                        dialog.fen = FEN
                    else:
                        assert dialog.gb_pww.isChecked() and dialog.serious.isChecked()
                        dialog.gb_tutor.setChecked(True)
                        assert not dialog.gb_pww.isChecked() and not dialog.serious.isChecked()
                        assert dialog.cbAyudas.valor() > 0
                        dialog.chbChance.setChecked(True)
                    dialog.aceptar()
                    settings = dialog.dic_saved
                    assert settings["SERIOUS_ONLY"] == serious
                    assert settings["WITH_LIMIT_PWW"] == serious
                    assert (settings["HINTS"] > 0) == (not serious)
                    settings["ISWHITE"] = True
                    processor.manager = manager = play.ManagerPlayAgainstEngine(processor)
                    manager.start(settings)
                    assert manager.serious_only == serious
                    assert manager.is_tutor_enabled == (not serious)
                    assert manager.hints == settings["HINTS"]
                    deadline = time.monotonic() + 20
                    while manager.is_tutor_analysing and time.monotonic() < deadline:
                        QtTest.QTest.qWait(50)
                    assert not manager.is_tutor_analysing and manager.mrm_tutor.li_rm
                    if not serious:
                        # 2.g4 allows Qh4#. Inspect the real menu and simulate Try again.
                        def retry(menu):
                            keys = [a.key for a in menu.actions() if a.isEnabled() and not a.isSeparator()]
                            assert keys == ["tutor", "try", "user"], keys
                            return "try"

                        with patch.object(play.QTDialogs.LCMenu, "lanza", autospec=True, side_effect=retry) as menu:
                            manager.player_has_moved_dispatcher("g2", "g4")
                            menu.assert_called_once()
                        assert manager.human_is_playing and len(manager.game) == 0
                    closed = manager.finalizar()
                    assert closed
                    assert processor.manager is None
            finally:
                processor.close_engines()
            return 0

        with (
            patch.object(LucasChessGui.WSelectLanguage, "menu_select_language"),
            patch.object(processor, "iniciar_gui", initialize),
            patch.object(QtWidgets.QApplication, "exec", side_effect=exercise) as session,
        ):
            stderr = sys.stderr
            try:
                LucasChessGui.run_gui(processor)
                session.assert_called_once()
            finally:
                sys.stderr = stderr


if __name__ == "__main__":
    if sys.argv[1:] == ["--session"]:
        run_session()
    else:
        unittest.main()
