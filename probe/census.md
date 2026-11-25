# Necromancer error census

Grouped from probe/results*.jsonl and runs/*/events.jsonl (engine-run evidence wins).
Regenerate: uv run python probe/census.py

| family | count | packages |
|---|---|---|
| no tests in sdist (needs tagged-source fallback) | 94 | apkutils2, args, asyncoro, autograd-gamma, avro-gen, betterproto, bson, celery-once, cssmin, distance, dockerpty, docx, easydict, envparse, esprima, feedfinder2, fernet, ffmpeg, flake8-cognitive-complexity, flameprof, flask-graphql, Flask-OAuth, flask-script, fpdf, fusepy, geohash2, glob2, gnupg, gputil, grapheme, japanize-matplotlib, jose, json2html, jsonpath-rw, jstyleson, jws, langid, lzstring, maxminddb-geolite2, miscreant, mkdocs-exclude, mouseinfo, names, openapi-codec, opuslib, phpserialize, pika-stubs, progressbar, promise, protobuf3-to-dict, proxy-tools, ptable, py-ubjson, py3dbp, pyaes, pyandoc, pyDes, pygetwindow, pyhwp, pyinotify, pyqrcode, pyspark-pandas, pyspf, pytest-logging, pytest-timeouts, pytest-watch, python-baseconv, python-speech-features, pyu2f, qualname, ratelimit, requests-oauth, salesforce-bulk, sdnotify, simplegeneric, singleton-decorator, slacker, stringcase, timeout-decorator, tonyg-rfc3339, tzwhere, ummalqura, unicodecsv, Unipath, uptime, urlcanon, validate-email, varint, visitor, win-unicode-console, word2number, wordninja, www-authenticate, zmq |
| removed stdlib module (PEP 594 / deprecated) | 2 | htmlmin, pathtools |
| removed stdlib behavior (open U mode) | 1 | nose-parameterized |
| removed API attributes or namespaces | 7 | flask-basicauth, Flask-Cache, gcloud, metaphone, phonetics, pytest-catchlog, sqlalchemy-migrate |
| build errors (setup/metadata) | 1 | slimit |
| suite cannot run under pytest (stall over 180s) | 1 | nose |
| break inside a test file (migration policy: blocked) | 2 | mox, unittest2 |
| test-expectation drift (no rule possible) | 4 | importlib, kylinpy, opentracing, pep8 |
| environment problems | 16 | atlasclient, authy, bz2file, commentjson, delta, dlipower, flask-testing, pandasql, psycogreen, pylint-celery, pymeta3, python-etcd, python-gflags, twill, wikipedia, xmlrunner |

Total: 130 packages.
