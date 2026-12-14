# The Python engine (archived)

histsim's history engine was written in Python with NumPy and moved to Rust (`../core`), a stage at a time, each part held
against the Python on the same inputs. The Python engine was archived on 13 December 2026 (decision in
`docs/rust-plan.md`). It is kept as the reference the Rust engine was checked against, and is not developed further: new
rules are written in Rust only.

| Folder | Holds |
|---|---|
| `python/histsim` | The package: bundle and scenario readers, the simulation (`sim`), the old local server, exports and the command line (`python -m histsim ...`) |
| `python/tests` | Its unit tests |
| `python/tools` | `history_check.py` (golden runs), `history_stats.py` (the first statistical record), `baseline_digests.py`, `town_examples.py` |
| `python/golden` | The golden history and statistics those tools hold histories against |

## Running it

Python 3.15 with NumPy, from the repository folder (`D:\Coding\terraingenerator\histsim`):

```powershell
uv venv .venv --python 3.15
uv pip install --python .venv\Scripts\python.exe numpy==2.5.5
```

```powershell
$env:PYTHONPATH = "legacy\python"
.\.venv\Scripts\python.exe -m histsim serve scenarios\poc.toml
```

The unit tests (from `legacy\python`):

```powershell
cd legacy\python; ..\..\.venv\Scripts\python.exe -m unittest discover -s tests -t .
```

Rust is the ground truth now. The scripts in `legacy/core-tests` that hold Rust against Python were how the port was
checked (moved here from `core/tests` on 14 December 2026; they still find the Rust examples through `core/`); they are no longer maintained, and any of them may differ as Rust changes on purpose (`realms.py` already does,
where a war now ends only once). Nothing has to match this package.

The Rust engine does not draw from NumPy's random stream, so the two make different histories from the same seed; they
are held to the same kind of history by `tools/rust_stats.py` (see the README).
