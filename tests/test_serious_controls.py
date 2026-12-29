"""Exercise the actual Help tab without opening engines or loading a user profile."""
import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

BIN = Path(__file__).resolve().parents[1] / "bin"
sys.path[:0] = [str(BIN), str(BIN / "OS" / sys.platform)]

from PySide6 import QtCore, QtTest, QtWidgets
import Code.Procesador
from Code.PlayAgainstEngine import WPlayAgainstEngine as settings


class SeriousControls(unittest.TestCase):
    def setUp(self):
        self.app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
        self.enterContext(patch.object(settings, "_", lambda text: text, create=True))
        dialog = settings.WPlayAgainstEngine
        w = self.w = dialog.__new__(dialog)
        QtWidgets.QDialog.__init__(w)
        w.configuration = MagicMock()
        w.font_dialog = w.font()
        w.tab = settings.Controles.Tab()
        w._init_tab_help()
        self.addCleanup(w.deleteLater)

    def check_state(self, parent, serious):
        w = self.w
        self.assertEqual(w.gb_pww.isChecked(), parent)
        self.assertEqual(w.serious.isEnabled(), parent)
        self.assertEqual(w.serious.isChecked(), serious)
        self.assertEqual(w.warn_cp.isEnabled(), serious)
        self.assertEqual(w.check_cp.isEnabled(), serious)

    def test_transitions(self):
        w = self.w
        self.check_state(False, False)
        QtTest.QTest.keyClick(w.gb_pww, QtCore.Qt.Key_Space)
        self.check_state(True, False)
        w.serious.click()
        self.check_state(True, True)
        w.warn_cp.setValue(225)
        w.check_cp.setValue(325)
        w.serious.click()
        self.check_state(True, False)
        w.serious.setChecked(True)
        w.gb_pww.setChecked(False)
        self.check_state(False, False)
        w.gb_pww.setChecked(True)
        self.check_state(True, False)
        self.assertEqual((w.warn_cp.value(), w.check_cp.value()), (225, 325))

    def test_tutor_exclusion(self):
        w = self.w
        w.gb_pww.setChecked(True)
        w.serious.setChecked(True)
        w.gb_tutor.setChecked(True)
        self.check_state(False, False)
        w.gb_pww.setChecked(True)
        self.assertFalse(w.gb_tutor.isChecked())
        self.check_state(True, False)

    def test_restore_and_save(self):
        w = self.w
        config = dict(WITH_LIMIT_PWW=True, SERIOUS_ONLY=True, SERIOUS_WARN=225,
                      SERIOUS_CHECK=325, LIMIT_PWW=90)
        w._restore_pww(config)
        self.check_state(True, True)
        saved = {}
        w._save_pww(saved)
        self.assertEqual(saved, config)
        w._restore_pww(dict(config, WITH_LIMIT_PWW=False))
        self.check_state(False, False)
        w.serious.setChecked(True)
        self.check_state(False, False)
        inactive = {}
        w._save_pww(inactive)
        self.assertFalse(inactive["SERIOUS_ONLY"])
        w._restore_pww(saved)
        self.check_state(True, True)
        w._restore_pww({})
        self.check_state(False, False)
        self.assertEqual((w.warn_cp.value(), w.check_cp.value()), (200, 300))


if __name__ == "__main__":
    unittest.main()
