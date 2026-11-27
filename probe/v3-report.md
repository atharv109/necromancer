# Overnight job report: tranche-3 sweep (necromancer Kiroween)

Date: 2026-11-26 (overnight run, unattended). Branch: `sweep`. Worktree: necromancer-sweep.

## census v3 table

(copy of probe/census.md)

| outcome | count | packages |
|---|---|---|
| blocked | 13 | aiosocks, airwaveapiclient, akamai-edgeauth, django-rest-auth, djangorestframework-, flask-basicauth, flask-cache, pylint-flask, python-arptable, sops, street-address, talon, unittest2 |
| already_passing (excluded: not dead) | 18 | cashaddress, clint, contextvars, csscompressor, func-timeout, ipaddr, mock-open, odfpy, paste, pure25519, pybars3, pyffx, pystache, retry-decorator, soundex, untokenize, webassets, zss |
| still_no_tests | 188 | android-backup, apiclient, apkutils2, args, asyncoro, autograd-gamma, avro-gen, azure, azure-mgmt, azure-storage, bash, betterproto, bootstrapped, bson, callee, celery-once, cfgraph, classproperties, click-completion, cloudml-hypertune, configparser2, contexttimer, cov-core, cppclean, cssmin, dateformat, df2gspread, dictobj, distance, dj-static, django-crequest, django-crontab, django-modeladmin-re, django-settings-expo, django-slowtests, dockerpty, docx, durations, easydict, envparse, esprima, f5-icontrol-rest, faker-e164, feedfinder2, fernet, ffmpeg, flake8-cognitive-com, flake8-cognitive-complexity, flake8-junit-report, flameprof, flask-bootstrap, flask-graphql, Flask-OAuth, flask-script, flask-sslify, font-roboto, fpdf, functools32, fusepy, geohash2, glob2, gnupg, gputil, grapheme, graphlib, graphql-client, graphql-server-core, graphqlclient, grpc-google-logging-, grpc-google-pubsub-v, hammock, hkdf, idna-ssl, iso-639, jieba, jieba3k, jose, json2html, jsonpath-rw, jstyleson, julian, langid, lazyasd, logbook, logstash-formatter, lzstring, maxminddb-geolite2, memoized-property, millify, miscreant, mockredispy, mouseinfo, names, neovim, onetimepass, onvif-zeep, openlocationcode, packbits, patch, pathtools, pdfminer, phpserialize, pika-stubs, pipfile, pkcs7, progressbar, promise, protobuf3-to-dict, proxy-tools, ptable, py-ubjson, py3dbp, pyaes, pyandoc, pyhdb, pyhwp, pyinotify, pyinvoke, pypdf4, pyqrcode, pyrabbit, pyric, pyscrypt, pysingleton, pyspf, pytest-logging, pytest-timeouts, pytest-watch, python-baseconv, python-bitcoinrpc, python-speech-features, python-status, pyu2f, pyzk, qrcode-terminal, qualname, ratelimit, rdp, requests-oauth, rest-condition, reverse-geocoder, salesforce-bulk, sdnotify, sendgrid-python, simplegeneric, singleton-decorator, siphash, slacker, slackweb, slugify, snownlp, speaklater, sqltap, static3, str2bool, stringcase, subprocess-run, sure, surrogate, surt, tabula, tailer, timeout-decorator, tonyg-rfc3339, tree, twofish, tzwhere, ulid, ummalqura, unicodecsv, Unipath, uptime, urlcanon, validate-email, varint, visitor, webrtcvad, win-unicode-console, word2number, wordninja, workdays, www-authenticate, yolk3k, zipencrypt, zmq |
| failed (family: break inside a test file (migration policy: blocked)) | 1 | mox |
| failed (family: build errors (setup/metadata)) | 1 | slimit |
| failed (family: collections ABC relocations) | 1 | httplib2shim |
| failed (family: removed API attributes or namespaces) | 8 | dumbyaml, gcloud, infi-pyutils, metaphone, phonetics, pickle-mixin, pytest-catchlog, sqlalchemy-migrate |
| failed (family: removed stdlib behavior (open U mode)) | 1 | nose-parameterized |
| failed (family: removed stdlib module (PEP 594 / deprecated)) | 2 | htmlmin, money |
| failed (family: suite cannot run under pytest (stall over 180s)) | 2 | nose, pretrainedmodels |
| failed (family: test-expectation drift (no rule possible)) | 49 | awesome-slugify, backports-ssl, cloudshell-core, cronex, django-bootstrap-for, django-compat, expects, ezodf, flashtext, flex, fuzzy, hanziconv, ignore, importlib, japanize-matplotlib, jws, lazy-import, lime, mkdocs-exclude, mpyq, mysql-python, nanotime, numerize, openapi-codec, opuslib, pep8, polyglot, pycampbellcr1000, pyexecjs, pygrok, pyhs2, pylink, pysnowflake, pyspark-pandas, pytdx, pytelegraf, pytest-json, python-librsync, python-openid, python-speech-featur, python-terraform, python-vxi11, python3-xlib, pytoshop, seqeval, shortid, sseclient, teradata, webui |

Total: 284 packages.

## targets.md (full content)

# Revival targets (r008 unittest aliases + r006 PEP 594)

Packages whose FIRST failing error is (a) a removed unittest
alias AttributeError or (b) a PEP 594 module import.
Regenerate: uv run python -I probe/targets.py

## (a) removed unittest.TestCase alias AttributeError

| package | exact first failing error |
|---|---|
| metaphone | `E       AttributeError: 'MetaphoneTestCase' object has no attribute 'assertEquals'. Did you mean: 'assertEqual'?` |
| phonetics | `E       AttributeError: 'MetaphoneTestCase' object has no attribute 'assertEquals'. Did you mean: 'assertEqual'?` |

Count: 2 packages

## (b) PEP 594 module import

| package | exact first failing error |
|---|---|
| htmlmin | `ModuleNotFoundError: No module named 'cgi'` |

Count: 1 packages

## Tonight's runs finished, by verdict status

Queued tonight: 139 packages (probe/v3-list.txt).

- verdicts recorded: 138
  - failed: 124
  - blocked: 10
  - already_works: 4 (pybars3 169 tests, pyffx 4 tests, cashaddress 9 tests, pure25519 27 tests — all pass at baseline, engine applied 0 rules)
- no verdict: 1 (graphitesend, infra loss — see below)
- revived: 0, partial: 0, still_no_tests: 0 among tonight's engine verdicts. (The repo-wide census buckets "no tests in source" failures as still_no_tests; tonight's census addition is the 124-failed / 10-blocked / 4-already_works set above.)

Note on "blocked": a `blocked` verdict means the engine's migration policy halted before/inside the run (10 of tonight's 139; the repo-wide census shows 13, incl. unittest2 and the two flasks from the earlier r006/r007 re-runs: aiosocks, airwaveapiclient, akamai-edgeauth, django-rest-auth, djangorestframework-bulk, pylint-flask, python-arptable, sops, street-address, talon).

Top failure buckets tonight (124 failed total):
- 30x "verified-source attempt failed: no commit matching the sdist (exit 41/43)" (engine could not find a git commit matching the tagged sdist; several are git credential prompts → private/deleted repos)
- 49x "no matching rule for remaining error"
- 24x "no tests in source (git <tag>)"
- 10x "no tagged source with tests"
- 1x stall > 180s; remaining are singletons (see events.jsonl per run)

## Discovery statistics

- Requested: 300 candidates. Found: 139 (probe/candidates-v3.txt). `[SHORTFALL]` printed.
- Exact shortfall reason: the cached 15,000-row top-PyPI dataset pool was exhausted at row 15,000/15,000 — only 139 packages remain that (a) were never probed in any earlier tranche, (b) latest release < 2020-01-01, (c) ship an sdist with no platform-specific wheels, and (d) have a github.com repo. No filters were loosened.
- Fetch statistics (final pass): 7,240 PyPI fetches this pass, 1,177 fetch failures remain cached as transient (fail-closed skips the package). 164 already-probed names were skipped.
- An extra discovery retry pass was started to re-fetch the 1,177 transient failures but was killed by the memory reaper before any refetches completed; not re-attempted afterward (memory was reported critically low; proceeding with the 139 accepted candidates matches the brief's shortfall instruction).

## Crashes / process kills / docker errors recovered from

1. `probe/discover-v3.py` ModuleNotFoundError on first launch: `python -I` (Python 3.11+ implies -P) no longer puts the script's directory on sys.path, so `import discover` failed. Recovered without editing the script: ran via `runpy.run_path` in a `python -I -c` wrapper with `probe/` explicitly inserted into sys.path (preserves the intended -I isolation).
2. Background discovery killed by the Windows memory-pressure reaper twice (session idle; box critically low on memory). Recovered by re-running — verdicts are cached in probe/sweep-pypi-meta.json so runs resume. A final scheduled retry pass was also reaped and abandoned (see discovery statistics).
3. First batch launch (07:25): 0 of 139 packages ran. Root cause found in probe/v3-batch.sh: `run_one` is `export -f`'d, but `LOG` is a plain shell variable, so every child shell expanded `>> "" 2>&1` — a redirect to an empty filename ("environment: line 1: : No such file or directory", 139x). Recovered without editing the script: launched with `LOG=runs/v3-batch.log bash probe/v3-batch.sh`, which exports LOG into the children (no engine/package files touched).
4. Batch log undercounts: of 138 real package runs, only 36 `done` lines are in runs/v3-batch.log. Concurrent appends from the 4 xargs children clobber each other on this filesystem (lines the 07:56 heartbeat counted, e.g. `done pybars3 07:26:13`, later disappeared from the log). All runs are actually recorded in runs/<timestamp>-<pkg>/events.jsonl — verified 138/139 queued packages have a verdict there; only the batch LOG is unreliable.
5. `graphitesend` aborted 3 times (1 in-batch, 2 standalone retries incl. one internal engine retry) with `[WinError 1920] The file cannot be accessed by the system` on `work/src/graphitesend-0.10.0/README` — this Desktop path is under OneDrive folder-sync, and the README is a cloud placeholder the extraction keeps colliding with. The engine cleaned its partial run dir each time. No verdict exists for graphitesend; treated as an infra loss (1/139).
6. Minor OneDrive FS oddity while diagnosing #5: directory existence checks were inconsistent across views at different moments (a glob for `runs/*graphitesend*` returned the dir once and refused it minutes later). No action taken.

No docker errors occurred; containers stayed within their 180s caps.

## Rule bug observations (recorded, not fixed)

1. r006-pep594-modules matches but does not fix htmlmin: run 2026-11-26-063920-htmlmin shows `rule_applied MR-2026-006-pep594-modules`, verdict "r006 matched but changed nothing", while the baseline failure is `ModuleNotFoundError: No module named 'cgi'`. The rule appears not to cover the `cgi` module (nor to rewrite the failing import site). htmlmin is again a PEP 594 target in tonight's targets.md.
2. `money` (2026-11-26-124750-money) fails with `No module named 'distutils'` (PEP 632 removal in Python 3.12) and no rule matched it; the census buckets it under "removed stdlib module (PEP 594 / deprecated)". If a future rule covers removed modules generally, distutils is a separate removal family — today it is a gap with a possibly misleading census family label.
3. "no matching rule for remaining error" failures include third-party missing modules (`six` for polyglot, `lxml` for ezodf, `django`, `ConfigParser`, `pkg_resources`, `distutils`) and setuptools API failures (`ImportError: cannot import name 'Feature' from 'setuptools'`). These are rule-gap candidates for Kiro, not necessarily rule bugs.
4. probe/targets.py reports BOTH metaphone and phonetics with the identical first error referencing `'MetaphoneTestCase'` — worth verifying that phonetics' error is attributed to phonetics' own test files (the two packages share test lineage historically); possible misattribution if source tagging picked the wrong repo.
5. Cosmetic: "no commit matching the sdist" reasons embed raw tool stderr with embedded newlines ("(exit 43): he filter argument to control this behavior.", "===NOMATCH===\nfatal: could not read Username for 'https://github.com'"), which makes single-line log parsing unreliable.

## Artifacts

- probe/candidates-v3.txt (139), probe/v3-list.txt (139), probe/census.md, probe/targets.md, probe/v3-report.md (this file)
- runs/2026-11-26-12xx-* + runs/2026-11-26-13xx-graphitesend: tonight's run dirs (work/ excluded by .gitignore)
- runs/v3-batch.log (partial due to issue #4)
