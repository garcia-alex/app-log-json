# app-log-json

Write your app's logs as JSON Lines, one file per day, without slowing
your code down. Call `setup_logging()` once at startup, then log with the
standard `logging` module as usual.

Each log call hands its record to a background thread, which does the
formatting and writing, so a slow disk never holds up your code. The
package is fully typed.

## Installation 📦

```bash
uv add app-log-json
```

## Usage 🛠️

Call `setup_logging()` once, in your app's entrypoint:

```python
from app_log_json import build_config, get_logger, setup_logging

setup_logging(build_config("my_app"))
logger = get_logger("my_app")

logger.info("started", extra={"version": "1.2.3"})
```

This writes one JSON object per line to
`.local/logs/year=YYYY/month=MM/day=DD/my_app.log.jsonl`. Here is that
record, spread across lines for reading:

```json
{
  "level": "INFO",
  "message": "started",
  "timestamp": "2026-12-24T19:30:45.560903+00:00",
  "logger": "my_app",
  "module": "main",
  "function": "main",
  "line": 6,
  "thread_name": "MainThread",
  "version": "1.2.3"
}
```

**The terminal shows only `WARNING` and above,** so this `info` call prints
nothing there. To see it, pass `build_config("my_app", console_level="INFO")`.

Fields you pass in `extra` appear in the record. They cannot replace a
standard field such as `level` or `timestamp`: on a clash, the standard
field wins.

### In library code

Library code must never call `setup_logging()`; only an application's
entrypoint does. A library gets its logger the usual way, and the app's
setup handles its records:

```python
import logging

logger = logging.getLogger(__name__)
```

`get_logger(name)` is the same as `logging.getLogger(name)`.

### Choose a setup

`setup_logging()` takes one of these:

- `build_config("my_app")`: text to stderr, plus JSON Lines files, one per
  UTC day.
- `None`: text to stderr only, with no files. Use it where the app cannot
  write to disk.
- A path to a JSON `dictConfig` file, such as `Path("logging.json")`, or the
  same config as a `dict`. Your config can name this package's classes,
  such as `"()": "app_log_json.JSONFormatter"` or
  `"()": "app_log_json.HiveDailyFileHandler"`. The handler takes
  `base_dir` (a path string works), `filename` and an optional
  `retention_days`.

### build_config options

| Option           | Default     | Sets                                 |
|------------------|-------------|--------------------------------------|
| `app_name`       | required    | File name: `<app_name>.log.jsonl`    |
| `log_dir`        | see below   | Folder that holds the log files      |
| `console_level`  | `"WARNING"` | Lowest level shown in the terminal   |
| `file_level`     | `"DEBUG"`   | Lowest level written to the file     |
| `root_level`     | `"DEBUG"`   | Lowest level any handler receives    |
| `retention_days` | `30`        | Days of logs kept; `None` keeps all  |

### Log location 📜

`build_config()` picks the log folder in this order:

1. The `log_dir=` argument, if given.
2. The `LOG_DIR` environment variable, if set (`~` is expanded).
3. `<project root>/.local/logs/`. The project root is the nearest folder,
   from the current one upwards, that holds `pyproject.toml` or `.git`.
   With neither, it is the current folder.

So an app run anywhere inside `~/git/project` logs to
`~/git/project/.local/logs/` by default. Add `.local/` to your app's
`.gitignore`.

### Retention ⏰

`build_config()` keeps 30 days of logs by default. Pass another number, or
`retention_days=None` to keep everything:

```python
setup_logging(build_config("my_app", retention_days=7))
```

Pruning goes by the date in the folder path, not the file's modification
time, so a copied log tree still expires on schedule. It runs each time
the handler opens a file: on a process's first write and at each UTC
midnight. A failed prune never loses a log line.

Pruning deletes only `<app_name>.log.jsonl`, so other apps that share
`LOG_DIR` keep their files. It removes a day's folder only once it is
empty.

To prune without logging, from a cleanup job for example:

```python
from app_log_json import prune_partitions

prune_partitions("/var/log/my_app", "my_app.log.jsonl", keep_days=30)
```

### Query the logs 🔍

The `year=`, `month=` and `day=` folders follow the Hive layout, which
query tools read as columns. For example, with [DuckDB](https://duckdb.org):

```sql
SELECT day, level, message
FROM read_json('.local/logs/**/*.jsonl', hive_partitioning = true)
WHERE level = 'ERROR';
```

### Unhandled exceptions 💀

`setup_logging()` logs any exception that would crash your program, at
`CRITICAL`, so it reaches the JSON file. It then calls the previous
`sys.excepthook` as usual. It ignores `KeyboardInterrupt`.

This covers only the main thread. In a background thread, catch the
exception yourself and call `logger.exception(...)`.

The terminal shows the same traceback that plain Python prints, once. A
hand-written config gets the same behaviour by adding this filter to its
console handler:

```json
"filters": {"exclude_crash_reports": {"()": "app_log_json.ExcludeCrashReports"}},
"handlers": {"stderr": {"filters": ["exclude_crash_reports"], "…": "…"}}
```

### Forks and threads 🧵

After a fork, call `setup_logging()` in each child before it logs. The
parent's background thread does not survive the fork, so logging in the
child raises `RuntimeError` until you do.

With `multiprocessing`, also stop the child's background thread before
the child exits. `multiprocessing` skips the usual `atexit` handlers that
would stop it:

```python
import logging

logging.getLogger().handlers[0].listener.stop()
```

If you call `setup_logging()` a second time, pause any other threads that
log until it returns. It writes out the records still queued before it
replaces the handlers.

## Development 🤓

```bash
make sync             # create .venv and install the locked dependencies
make test
make pre-commit-all
```

To try a local checkout from another project, install it in editable
mode:

```bash
uv add --editable "../app-log-json"
```

## Contributing

Issues are welcome. See
[CONTRIBUTING.md](https://github.com/garcia-alex/app-log-json/blob/main/CONTRIBUTING.md)
for the pull-request policy.
