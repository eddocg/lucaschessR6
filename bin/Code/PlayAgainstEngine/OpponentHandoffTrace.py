import json
import os
import threading
import time
import uuid
from datetime import datetime
from pathlib import Path

from PySide6 import QtCore


class OpponentHandoffTrace:
    @classmethod
    def start(cls, manager, move):
        if os.environ.get("LUCASCHESS_TRACE_OPPONENT_HANDOFF") != "1":
            return None
        try:
            session = getattr(manager, "_handoff_session", None)
            if session is None:
                session = manager._handoff_session = uuid.uuid4().hex
            path = Path(manager.configuration.paths.folder_userdata()) / "opponent-handoff.jsonl"
            return cls(path, session, len(manager.game), move.movimiento())
        except Exception:
            return None

    def __init__(self, path, session, ply, move):
        self.path = path
        self.identity = dict(session=session, ply_index=ply, move=move, handoff=uuid.uuid4().hex)
        self.timer = QtCore.QTimer()
        self.timer.setInterval(2000)
        self.timer.timeout.connect(self.heartbeat)
        self.remaining_beats = 150
        self.timer.start()

    def heartbeat(self):
        self.record("qt.heartbeat")
        self.remaining_beats -= 1
        if self.remaining_beats == 0:
            self.close()

    def close(self):
        self.timer.stop()

    def record(self, event, **fields):
        try:
            entry = dict(self.identity, event=event, timestamp=datetime.now().astimezone().isoformat(),
                         monotonic_ns=time.monotonic_ns(), thread_id=threading.get_native_id(), **fields)
            with self.path.open("a", encoding="utf-8") as stream:
                stream.write(json.dumps(entry) + "\n")
        except OSError:
            pass
