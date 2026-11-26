# Targeted runs (GitHub-issue sourcing, r001-r008)

Found via `gh search issues` over the six error families our rules fix;
kept only repos that are archived or had no commits since 2022 and resolve
to a PyPI package. Engine run with source=auto; 40 packages, 4 at a time.

| pypi | repo | gh signals | verdict | first failing error (exact) | rule targeting it |
|---|---|---|---|---|---|
| ace | opendilab/ACE | abc-map | already_works | `all 31 original tests pass on Python 3.13 at baseline; package is not dead` | - |
| altimeter | tableau/altimeter | abc-mut | no-run | `` | - |
| attrdict | bcj/AttrDict | abc-mut | failed | `ImportError: Failed to import test module: attrdict` | - |
| brownie | - | - | failed | `ImportError: Failed to import test module: brownie.datastructures` | - |
| bunit | buoto/BUnit | alias | failed | `<stdin>:77: DeprecationWa | no tagged source with tests` | - |
| captcha-solver | punkerpunker/captcha_solver | distutils | blocked | `E   ModuleNotFoundError: No module named 'mock'` | - |
| cdir | EskelinenAntti/cdir | distutils | failed | `<stdin>:77: DeprecationWa | no tagged source with tests` | - |
| clanvas | rowdyrotifer/clanvas | abc-map | failed | `<stdin>:77: DeprecationWa | no tagged source with tests` | - |
| connexion-plus | Sciebo-RDS/connexion-plus | abc-mut | failed | `ModuleNotFoundError: No module named 'cgi'` | r006-pep594 |
| cumulocitypython | SilverLaius/cumulocitypython | abc-mut | failed | `<stdin>:77: DeprecationWa | no tagged source with tests` | - |
| detect-mask | Jash271/detect_mask | imp | failed | `Traceback (most recent call last):` | - |
| django-dbindexer | django-nonrel/django-dbindexer | abc-map | failed | `ImportError: Failed to import test module: dbindexer.tests` | - |
| easysnmp | easysnmp/easysnmp | imp | failed | `no matching rule for remaining error:` | - |
| evoautoml | - | - | failed | `no matching rule for remaining error:` | - |
| geofire-python | - | - | failed | `no tests in source (git 0.3)` | - |
| gradience | GradienceTeam/Gradience | imp | failed | `suite cannot be run with pytest: sandbox run exceeded the 180s timeout with no matching rule for the stall` | - |
| japaneseverbconjugator | - | - | failed | `ModuleNotFoundError: No module named 'imp'` | r001-imp |
| jmpy | Boris-code/jmpy | cgi | failed | `ImportError: Failed to import test module: jmpy.bayes` | - |
| jprofile | KBNLresearch/jprofile | imp | failed | `no tests in source (git 0.9.0)` | - |
| json2xls | axiaoxin/json2xls | abc-mut | failed | `no tests in source (git 1.0.0)` | - |
| jsonschema-lint | jacksmith15/jsonschema-lint | cgi | failed | `ImportError: Failed to import test module: jsonschema_lint` | - |
| marshmallow-jsonapi | marshmallow-code/marshmallow-jsonapi | abc-map | failed | `ImportError while loading conftest '/work/src/marshmallow-jsonapi-0.24.0/tests/conftest.py'.` | - |
| mathinspector | MathInspector/MathInspector | abc-map | no-run | `` | - |
| nile | OpenZeppelin/nile | abc-map | failed | `Traceback (most recent call last):` | - |
| nussl | nussl/nussl | imp | failed | `Traceback (most recent call last):` | - |
| odin-ai | trungnt13/odin-ai | abc-map | failed | `no matching rule for remaining error:` | - |
| pantalaimon | matrix-org/pantalaimon | imp | failed | `no matching rule for remaining error:` | - |
| photomosaic | worldveil/photomosaic | distutils | failed | `/work/src/photomosaic-0.3.1/versioneer.py:587: SyntaxWarning: invalid escape sequence '\s'` | - |
| pychef | - | - | failed | `E   ModuleNotFoundError: No module named 'pkg_resources'` | - |
| pycrc | tpircher-zz/pycrc | abc-mut | failed | `raise ValueError("illegal environment variable name")` | - |
| pysqlite3 | pysqlite3/pysqlite3 | distutils | failed | `running bdist_wheel` | - |
| python-amazon-mws | python-amazon-mws/python-amazon-mws | abc-mut | failed | `no tests in source (git 0.6)` | - |
| python-frozendict | slezica/python-frozendict | abc-map | already_works | `all 82 original tests pass on Python 3.13 at baseline; package is not dead` | - |
| python-valve | serverstf/python-valve | abc-map | failed | `no tests in source (git 0.2.1)` | - |
| pytrader | AidanE122/PyTrader | abc-mut | no-run | `` | - |
| pytutils | akatrevorjay/pytutils | abc-mut | failed | `no matching rule for remaining error:` | - |
| quamash | - | - | failed | `raise ImportError('No Qt implementations found')` | - |
| redshift | sharpbracket/redshift | imp | failed | `fatal: could not read Username for 'https://github.com': | no tagged source with tests` | - |
| robotframework | fiuba08/robotframework | abc-map | failed | `no tests in source (git v7.5.1)` | - |
| ukpostcodeparser | - | - | failed | `no tests in source (git v1.1.2)` | - |

Revived or partial: none

Failed but targeted by one of our rules (r001-r008): connexion-plus (r006-pep594), japaneseverbconjugator (r001-imp)

No-run notes (engine could not even start):
- altimeter, mathinspector, pytrader: "no sdist downloaded" (latest release ships no usable sdist); three OneDrive-placeholder extraction collisions cleaned their earlier partial run dirs (same class as graphitesend), standalone retries all asserted "no sdist downloaded".

Summary of the 40:
- revived/partial: 0
- already_works (not dead): ace (31 tests), python-frozendict (82 tests)
- failed with a rule-targetable first error: connexion-plus (r006-pep594: `ModuleNotFoundError: No module named 'cgi'`), JapaneseVerbConjugator (r001-imp: `ModuleNotFoundError: No module named 'imp'`)
- failed with no rule match: 35 (10 = no tagged source with tests after git fallback; the rest are third-party/infra failures - pkg_resources, pymc (jmpy chains to `import pymc as pm`), unittest-loader ImportError causes below the recorded header, stalls, setuptools API removals)
- Note: for unittest-loader `ImportError: Failed to import test module` rows the exact table cell shows the recorded header; the recorded first_error text itself was used for rule classification.
