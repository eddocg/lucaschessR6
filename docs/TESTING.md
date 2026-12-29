# Testing & Validation

## R6.3.3 release validation and accepted limitations

Windows manual gameplay validation and the repository regression suites passed.
The original external Stockfish 19 tactical script **failed its exact classification
assertion on both final runs**. The release accepts the following limitations.

- On the first run, `8...Bg4` produced the expected warning (228 cp loss).
  `11...Nxe4` stopped play for `material` instead of the expected `tactical_swing`.
  Black's resulting score was −1.93, seven centipawns above the −2.00 cutoff.
- On the repeat, the recovered `8...Bg4` line was still truncated. The result was
  `inconclusive` instead of `warning`, and the script exited before `11...Nxe4`.
  Insufficient principal-variation evidence permits continuation without a
  confirmed stop. Keep recording exact classification failures separately from
  the gameplay decision.
- The previously reported intermittent opponent handoff stall remains unconfirmed.
  For a diagnostic session, set `$env:LUCASCHESS_TRACE_OPPONENT_HANDOFF = "1"`
  before launch. Inspect `opponent-handoff.jsonl` in the active disposable profile
  for Qt heartbeats, engine events and reply dispatch. Tracing is off by default.
- The two-game test can emit upstream Qt disconnect warnings for `bestmove_found`
  and `engine_terminated` during analysis cleanup. The test completed successfully
  and ordinary Tutor intervention worked in the second game.

## Policy regression v2 for R6.3.3

Run from the repository root with the project's Python environment. The versioned
suite uses python-chess and the standard library. It needs no external files,
engine executable, GUI, or user profile. Audit files live in a temporary directory.

Windows PowerShell

```powershell
.\.venv\Scripts\python.exe -B tests\test_policy_v2.py -v
```

macOS

```bash
.venv/bin/python -B tests/test_policy_v2.py -v
```

### Provenance and compatibility

The original is `LucasChessCustom-Handoff/tests/test_policy.py` (SHA-256
`e016b3f452b76b38257127b1e4dacdae3addd18d0748b85ea87ba48a7341ac2c`).
The recovered script matched the original ZIP entry byte for byte. Its mock
returns only two one-ply lines. Since commit `072b9d2`, validation checks PV
legality and requires three plies, or six for a first-reply fork, unless the
game ends sooner. The old mock runs out of responses on the third search.
The unchanged original remains a historical baseline for revisions such as
`17f1e2b`. Record its result separately from the current compatibility suite.

`test_historical_policy` retains the original White start and Black after 1.e4,
the first two legal moves, mover-relative scores, 200/300 cp thresholds and
stop assertions. It also exercises the color mirror of each position. The
new continuations are synthetic legal test lines. The mate line ends in actual
checkmate on the opponent's fourth move. Scores are controlled mock inputs.

| Tutor mates (best, played) | Confirmation evidence | Required outcome |
|---|---|---|
| 0, −3 | +420 cp versus mate against the mover in four | Stop for avoidable mate |
| 0, −3 | +420 versus +400 cp | Continue after engine disagreement |
| −5, −3 | Mate already present in both Tutor scores | Continue without starting the engine |
| 0, 0 | +420 versus +400 cp | Continue despite the preliminary 420 cp loss |

For each historical search the final call must still be restricted to the
played move. Additional cases check a 250 cp confirmed warning without a
retry, successful recovery of both truncated lines in played-then-best order,
and inconclusive outcomes when either line remains insufficient. The tests
assert exact search counts, restricted roots, and audit status so an engine
error cannot masquerade as a successful non-stop decision.

The external tactical script and its original fixtures remain separate checks.
Keep both fast and real-engine runs. Record any exact classification mismatch
even when the stop decision agrees with the fixture.

## Automated Test Commands

### macOS (Development Machine)

```bash
HANDOFF="<path-to-LucasChessCustom-Handoff>"

# Current policy and original tactical fixtures
.venv/bin/python -B tests/test_policy_v2.py -v
# Historical comparison only (expected to fail with PV recovery)
# LUCAS_CHESS_ROOT="$PWD" .venv/bin/python "$HANDOFF/tests/test_policy.py"
LUCAS_CHESS_ROOT="$PWD" .venv/bin/python "$HANDOFF/tests/test_tactical_swing.py"

# Async Qt worker, lifecycle, concurrency, audit schema, and 8...Bg4 / 11...Nxe4 / 16...Bxe5 tests (~2s)
.venv/bin/python tests/test_serious_blunders_async.py

# Fabian vs Zkr regression suite (10...c6 through 17...Be6, Tutor underestimation, NAG preservation)
.venv/bin/python tests/test_fabian_zkr_regressions.py
.venv/bin/python tests/test_fabian_zkr_regressions.py --real --engine /opt/homebrew/bin/stockfish

# Real Stockfish 19 regression tests (~2 minutes)
LUCAS_CHESS_ROOT="$PWD" STOCKFISH19="/opt/homebrew/bin/stockfish" \
  .venv/bin/python "$HANDOFF/tests/test_tactical_swing.py" --real
```

### Windows (Validation & Training Desktop)

```powershell
$env:LUCAS_CHESS_ROOT = (Get-Location).Path
$handoff = "<path-to-LucasChessCustom-Handoff>"

$py = ".\.venv\Scripts\python.exe"
& $py -B tests\test_policy_v2.py -v
# Historical comparison only (expected to fail with PV recovery)
# & $py -B "$handoff\tests\test_policy.py"
& $py -B "$handoff\tests\test_tactical_swing.py"
& $py -B tests\test_serious_controls.py -v
& $py -B tests\test_tutor_intervention.py -v
& $py -B tests\test_mode_switch.py -v
& $py -B tests\test_serious_blunders_async.py
& $py -B tests\test_fabian_zkr_regressions.py

# Real Stockfish 19 regression tests (~3 minutes total)
$env:STOCKFISH19 = "$PWD\bin\OS\win32\Engines\stockfish\stockfish-windows-x86-64-universal.exe"
& $py -B "$handoff\tests\test_tactical_swing.py" --real
& $py -B tests\test_fabian_zkr_regressions.py --real --engine "$env:STOCKFISH19"
```

## Validation Status: macOS vs. Windows

### Completed on macOS (`feature/serious-blunders`)

| Check | Status | Notes |
|---|---|---|
| Baseline R6.2.4 startup (`9b1c1d0`) | Passed | `bin/LucasR.py -healthcheck` and full GUI launch verified in isolated `.venv` + `UserData/` using local `bin/OS/darwin/` runtime. |
| `tests/test_policy.py` | Passed | Mirrored UCI scores, compensated position, avoidable vs. existing mate, engine disagreement, and restricted `root_moves` search. |
| `tests/test_tactical_swing.py` (fast) | Passed | PGN/FEN fixture integrity, boundary thresholds (`199/200/299/300`, `400 cp` swing), color mirroring, and consecutive inaccuracies. |
| `tests/test_serious_blunders_async.py` | Passed | Verified `8...Bg4` (continue), `11...Nxe4` (`tactical_swing` stop), `16...Bxe5` (`material` stop), White/Black symmetry, normal moves skipping deep search, Qt event-loop responsiveness (14 main-thread ticks during worker execution), indeterminate progress dialog, duplicate-request guard, stale-result rejection, at-most-once move commit, engine error/timeout recovery, subprocess reaping, and extended JSONL audit schema. |
| `tests/test_tactical_swing.py --real` (`8...Bg4`) | Passed | Stockfish 19: `Nxd4` (`+2.51`) vs. `Bg4` (`+0.14`), loss `237 cp` -> `warning` (continue). |
| `tests/test_tactical_swing.py --real` (`11...Nxe4`) | Stopped (variance noted) | Stockfish 19: `c5` (`+3.43`, d25) vs. `Nxe4` (`-1.93`, d29), loss `536 cp`, `durable_loss=3`, `reply_capture=12.Nxe4`. Game **stopped**, classified as `material` rather than `tactical_swing` because `-1.93` was 7 cp above the `-2.00` cutoff due to multi-threaded search variance. |
| Customized GUI `Help configuration` & progress dialog | Passed | Visually confirmed **Stop only on confirmed serious blunders**, `Aviso cp = 200`, `Validar cp = 300`, persistence/clamping/legacy fallback, and the non-blocking **Validating potential serious blunder...** indeterminate progress dialog. |

### Still Requires Windows Validation

| Check | Procedure |
|---|---|
| Windows async GUI responsiveness | Play `11...Nxe4` and `16...Bxe5` on Windows against Fabian; verify the window stays responsive (no "Not Responding" title bar), the indeterminate progress dialog updates stage + elapsed time, conflicting clicks/moves are blocked, and the final stop dialog appears cleanly. |
| Windows cancel & reset during confirmation | Trigger deep validation on Windows and click **Cancel** (confirm graceful continuation + `status: "cancelled"` in `UserData\serious-blunders.jsonl`) and also test **Reinit** / **Close** mid-validation (confirm Stockfish process terminates cleanly in Task Manager and no stale dialog appears). |
| Windows fast + async + `--real` test suite | Run `test_policy.py`, `test_tactical_swing.py`, `tests\test_serious_blunders_async.py`, and `test_tactical_swing.py --real` against `stockfish-windows-x86-64-universal.exe`. |
| Live GUI regression: `11...Nxe4` | Open **Play -> Play against an engine -> Fabian -> Help configuration**, enable **Play as long as you make no mistakes** + **Stop only on confirmed serious blunders** (`200`/`300`), load the `11...Nxe4` FEN from `fixtures/positions.json` as Black, play `Nxe4`, and verify the stop dialog and `UserData\serious-blunders.jsonl`. |
| Live GUI regression: `8...Bg4` | Same setup with the `8...Bg4` FEN as Black; verify warning/continuation without stopping. |
| Original PWW mode fallback | Uncheck **Stop only on confirmed serious blunders** while keeping **Play as long as you make no mistakes** checked; verify original behavior. |
| White-side GUI check & Analysis Bar | Verify equivalent behavior playing as White and confirm Analysis Bar remains responsive after a stop dialog. |
| Reversible `UserData` migration | Only after all checks above pass, execute the SHA-256 verified migration in [docs/WINDOWS_BUILD.md](WINDOWS_BUILD.md). |
