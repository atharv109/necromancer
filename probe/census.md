# Necromancer census v3 - outcome per package after real tests

Outcome of the revive pipeline (probe evidence + engine runs; engine wins).
already_passing packages are not dead and are excluded from revive targets.
Regenerate: uv run python probe/census.py --title 3

| outcome | count | packages |
|---|---|---|
| blocked | 3 | flask-basicauth, flask-cache, unittest2 |
| already_passing (excluded: not dead) | 14 | clint, contextvars, csscompressor, func-timeout, ipaddr, mock-open, odfpy, paste, pystache, retry-decorator, soundex, untokenize, webassets, zss |
| still_no_tests | 104 | apkutils2, args, asyncoro, autograd-gamma, avro-gen, azure, azure-mgmt, azure-storage, betterproto, bson, celery-once, cssmin, distance, dockerpty, docx, easydict, envparse, esprima, feedfinder2, fernet, ffmpeg, flake8-cognitive-com, flake8-cognitive-complexity, flameprof, flask-graphql, Flask-OAuth, flask-script, fpdf, functools32, fusepy, geohash2, glob2, gnupg, gputil, grapheme, graphql-server-core, idna-ssl, jieba, jieba3k, jose, json2html, jsonpath-rw, jstyleson, langid, logbook, lzstring, maxminddb-geolite2, miscreant, mouseinfo, names, patch, pathtools, phpserialize, pika-stubs, progressbar, promise, protobuf3-to-dict, proxy-tools, ptable, py-ubjson, py3dbp, pyaes, pyandoc, pyDes, pygetwindow, pyhwp, pyinotify, pyqrcode, pyspf, pytest-logging, pytest-timeouts, pytest-watch, python-baseconv, python-speech-features, pyu2f, qualname, ratelimit, requests-oauth, reverse-geocoder, salesforce-bulk, sdnotify, simplegeneric, singleton-decorator, slacker, stringcase, sure, timeout-decorator, tonyg-rfc3339, twofish, tzwhere, ummalqura, unicodecsv, Unipath, uptime, urlcanon, validate-email, varint, visitor, webrtcvad, win-unicode-console, word2number, wordninja, www-authenticate, zmq |
| failed (family: break inside a test file (migration policy: blocked)) | 1 | mox |
| failed (family: build errors (setup/metadata)) | 1 | slimit |
| failed (family: removed API attributes or namespaces) | 5 | gcloud, metaphone, phonetics, pytest-catchlog, sqlalchemy-migrate |
| failed (family: removed stdlib behavior (open U mode)) | 1 | nose-parameterized |
| failed (family: removed stdlib module (PEP 594 / deprecated)) | 1 | htmlmin |
| failed (family: suite cannot run under pytest (stall over 180s)) | 1 | nose |
| failed (family: test-expectation drift (no rule possible)) | 15 | flashtext, importlib, japanize-matplotlib, jws, lime, mkdocs-exclude, openapi-codec, opuslib, pep8, pyspark-pandas, python-speech-featur, python-terraform, python3-xlib, seqeval, sseclient |

Total: 146 packages.
