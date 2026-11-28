# Behavior-match worker brief

You write **call scripts** for Python packages that ship no tests. The engine
runs each script on Python 3.8 (recording what every call returns) and again
on Python 3.13, and checks that the results are the same. You only write the
calls. You never write or guess what they return.

Your batch file (given in your task) lists one package per line as
`name<TAB>module<TAB>source dir` (if several modules are listed,
comma-separated, pick the one with the most real API; use only that one).

## For each package in your batch

1. Read the package source in its source dir (READ ONLY: do not run, import,
   install or edit anything in it; do not run python on it). Find the public API
   of `module`: functions, classes, and methods that do real work on their
   inputs (parsing, formatting, math, data structures, validation, conversion).
2. Write `probe/funnel/calls/<name>.py`: **20 to 50 lines, one call per line**,
   each a bare expression statement:

   ```python
   module.func("literal", 3)
   module.Class(1, x="a").method([1, 2], {"k": None})
   module.sub.func(-2.5, True)
   ```

   Rules (the validator rejects the whole file on any violation):
   - every line starts with `module.` (the module named in your batch, nothing else);
   - a call must be reachable: `module.func` only if `module`'s own
     `__init__.py` (or `module.py`) defines or imports `func`. If `func` lives
     in a submodule the `__init__.py` does not import, write
     `module.submodule.func(...)`. The check tells you when a name is unbound;
   - every attribute must be a name the package's own source **defines**
     (`def`, `class`, or an assignment); not something it imports; nothing
     starting with `_`; no methods of builtins (`.upper()`, `.keys()`);
   - arguments are **literals only**: numbers, strings, True/False/None, and
     lists/tuples/dicts/sets of literals. No variables, no expressions like
     `1+2`, no nested calls as arguments;
   - **no expected values**: no comments at all, no `assert`, no `==`/`<`/`in`
     or other comparisons, no assignments, no `print`, no try/except;
   - no files, network, sleeping, randomness, time, or subprocesses; skip
     functions that do I/O, take paths/URLs, open sockets, or read the clock.
   - Vary the inputs: empty, typical, unicode, negative, large, wrong type.
     Calls that raise are fine; the raised error is recorded too.
3. Check it (static, executes nothing):

   ```
   uv run --no-sync python probe/funnel/behavior_match.py check <name>
   ```

   It prints `OK <n> calls` or `REJECTED: <why>`. Fix the file until it is OK.
   If the package has no pure public API you can call (it is all I/O,
   network, CLI or a stub), write `probe/funnel/calls/<name>.skip` containing
   one line saying why, and move on.

Do only the packages in your batch. Do not edit any other file, do not run
the engine, and do not start other agents. When your batch is done, do what your task says
(write the `.done` file): how many OK, how many skipped.
