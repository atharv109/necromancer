# Why packages broke on Python 3.13

## Method

Population: **576** packages: the latest combined funnel result per package with a run id and status other than `already_works`.

Evidence: the last `baseline` event's `first_error` and `install_ok`, falling back to the result row's `error` only when the baseline has no error; plus applied `rule_applied`, r010 `test_dependency`, and t001 test-modernizer evidence.

Decision order: applied rules, then every engine rule matcher against the baseline error and owning file, then only the brief's explicit text patterns. The first step with evidence wins; conflicting causes and insufficient evidence are unclassified.

## Cause table

| cause | packages | brought back | brought-back rate |
|---|---:|---:|---:|
| stdlib | 65 | 20 | 30.8% |
| third-party | 42 | 0 | 0.0% |
| toolchain | 67 | 6 | 9.0% |
| test | 81 | 18 | 22.2% |
| unclassified | 321 | 0 | 0.0% |

## stdlib

Evidence kinds: applied rule: 32, matcher: 23, text pattern: 10.

Rule/pattern mapping used: MR-2026-001-imp-to-importlib -> stdlib; MR-2026-002-open-u-mode -> stdlib; MR-2026-002-open-u-mode -> stdlib, MR-2026-002-open-u-mode -> stdlib; MR-2026-005-collections-abc -> stdlib; MR-2026-006-pep594-modules -> stdlib; MR-2026-012-configparser -> stdlib; MR-2026-012-configparser -> stdlib, MR-2026-005-collections-abc -> stdlib; MR-2026-012-configparser -> stdlib, MR-2026-012-configparser -> stdlib; changed stdlib API in asyncio; changed stdlib API in inspect; changed stdlib API in logging; changed stdlib API in multiprocessing; changed stdlib API in string; changed stdlib API in typing; removed stdlib module distutils.

Brought back: Boiler-Plate, datalore, dataq-instruments, dr-dump, jinjalint, jupyterhub-share-link, keyedlist, modapsclient, ndjsonTosvg, nifty-nesting, peewee-validates-updated, PyHatch, pyhomogeneity, pySCM, python-ls, qt-epics, semvergen, sparsedlist, unilog, weilan.

| package | tier | deciding evidence | first error line |
|---|---|---|---|
| anticipate | failed | matcher: MR-2026-001-imp-to-importlib -> stdlib | E   ModuleNotFoundError: No module named 'imp' |
| asynciomeasures | failed | text pattern: changed stdlib API in asyncio | E   AttributeError: module 'asyncio' has no attribute 'coroutine'. Did you mean: 'coroutines'? |
| bio2bel-drugbank | failed | matcher: MR-2026-005-collections-abc -> stdlib | E   ImportError: cannot import name 'Iterable' from 'collections' (/usr/local/lib/python3.13/collections/__init__.py) |
| bio_utils | alive (matches era) | text pattern: changed stdlib API in string | E       AttributeError: module 'string' has no attribute 'maketrans' |
| Boiler-Plate | revived | applied rule: MR-2026-012-configparser -> stdlib | AttributeError: module 'configparser' has no attribute 'SafeConfigParser'. Did you mean: 'RawConfigParser'? |
| browsepy | failed | applied rule: MR-2026-005-collections-abc -> stdlib | E   AttributeError: module 'collections' has no attribute 'Mapping' |
| choose-next | failed | matcher: MR-2026-006-pep594-modules -> stdlib | E   ModuleNotFoundError: No module named 'pipes' |
| codebuilder | failed | matcher: MR-2026-005-collections-abc -> stdlib | ImportError: cannot import name 'MutableSequence' from 'collections' (/usr/local/lib/python3.13/collections/__init__.py) |
| datalore | revived | applied rule: MR-2026-005-collections-abc -> stdlib | E               AttributeError: module 'collections' has no attribute 'Mapping' |
| dataq-instruments | revived | applied rule: MR-2026-012-configparser -> stdlib | AttributeError: module 'configparser' has no attribute 'SafeConfigParser'. Did you mean: 'RawConfigParser'? |
| demandimport | failed | matcher: MR-2026-001-imp-to-importlib -> stdlib | E   ModuleNotFoundError: No module named 'imp' |
| diffr | failed | matcher: MR-2026-005-collections-abc -> stdlib | E   ImportError: cannot import name 'Sequence' from 'collections' (/usr/local/lib/python3.13/collections/__init__.py) |
| dr-dump | revived | applied rule: MR-2026-005-collections-abc -> stdlib | E       AttributeError: module 'collections' has no attribute 'Mapping' |
| drf-typescript-generator | failed | matcher: MR-2026-006-pep594-modules -> stdlib | E   ModuleNotFoundError: No module named 'cgi' |
| earendil | failed | matcher: MR-2026-005-collections-abc -> stdlib | AttributeError: module 'collections' has no attribute 'Mapping' |
| eazyserver | failed | matcher: MR-2026-001-imp-to-importlib -> stdlib | ModuleNotFoundError: No module named 'imp' |
| fldi | failed | text pattern: changed stdlib API in inspect | E               AttributeError: module 'inspect' has no attribute 'getargspec'. Did you mean: 'getargs'? |
| gr-colorlog | failed | text pattern: changed stdlib API in logging | E       AttributeError: module 'logging' has no attribute '_acquireLock' |
| httpreverse | failed | matcher: MR-2026-005-collections-abc -> stdlib | E   ImportError: cannot import name 'Mapping' from 'collections' (/usr/local/lib/python3.13/collections/__init__.py) |
| hyper2web | failed | text pattern: changed stdlib API in multiprocessing | E   AttributeError: module 'multiprocessing.connection' has no attribute 'CHALLENGE' |
| instabot | blocked | applied rule: MR-2026-006-pep594-modules -> stdlib | E   ModuleNotFoundError: No module named 'imghdr' |
| instachatbot | failed | matcher: MR-2026-006-pep594-modules -> stdlib | E   ModuleNotFoundError: No module named 'imghdr' |
| janus-logging | failed | applied rule: MR-2026-001-imp-to-importlib -> stdlib | ModuleNotFoundError: No module named 'imp' |
| jinjalint | revived | applied rule: MR-2026-012-configparser -> stdlib, MR-2026-005-collections-abc -> stdlib | AttributeError: module 'configparser' has no attribute 'SafeConfigParser'. Did you mean: 'RawConfigParser'? |
| jupyterhub-share-link | revived | applied rule: MR-2026-012-configparser -> stdlib | AttributeError: module 'configparser' has no attribute 'SafeConfigParser'. Did you mean: 'RawConfigParser'? |
| keyedlist | revived | applied rule: MR-2026-012-configparser -> stdlib | AttributeError: module 'configparser' has no attribute 'SafeConfigParser'. Did you mean: 'RawConfigParser'? |
| knotr | failed | applied rule: MR-2026-012-configparser -> stdlib, MR-2026-012-configparser -> stdlib | AttributeError: module 'configparser' has no attribute 'SafeConfigParser'. Did you mean: 'RawConfigParser'? |
| lacquer | failed | text pattern: changed stdlib API in inspect | E   ImportError: cannot import name 'getargspec' from 'inspect' (/usr/local/lib/python3.13/inspect.py). Did you mean: 'getargs'? |
| ladon | failed | applied rule: MR-2026-001-imp-to-importlib -> stdlib | ModuleNotFoundError: No module named 'imp' |
| logic | failed | applied rule: MR-2026-005-collections-abc -> stdlib | E   ImportError: cannot import name 'Hashable' from 'collections' (/usr/local/lib/python3.13/collections/__init__.py) |
| lwMCMC | failed | matcher: MR-2026-012-configparser -> stdlib | AttributeError: module 'configparser' has no attribute 'SafeConfigParser'. Did you mean: 'RawConfigParser'? |
| mantichora | failed | applied rule: MR-2026-012-configparser -> stdlib, MR-2026-012-configparser -> stdlib | AttributeError: module 'configparser' has no attribute 'SafeConfigParser'. Did you mean: 'RawConfigParser'? |
| mbq.metrics | failed | matcher: MR-2026-005-collections-abc -> stdlib | E   ImportError: cannot import name 'Iterable' from 'collections' (/usr/local/lib/python3.13/collections/__init__.py) |
| modapsclient | restored to era | applied rule: MR-2026-002-open-u-mode -> stdlib | ValueError: invalid mode: 'rU' |
| mutaprops | failed | text pattern: changed stdlib API in asyncio | E   AttributeError: module 'asyncio' has no attribute 'coroutine'. Did you mean: 'coroutines'? |
| nani | blocked | text pattern: removed stdlib module distutils | E   ModuleNotFoundError: No module named 'distutils' |
| ndjsonTosvg | revived | applied rule: MR-2026-012-configparser -> stdlib, MR-2026-012-configparser -> stdlib | AttributeError: module 'configparser' has no attribute 'SafeConfigParser'. Did you mean: 'RawConfigParser'? |
| neo4j-graphql-py | failed | matcher: MR-2026-006-pep594-modules -> stdlib | E   ModuleNotFoundError: No module named 'cgi' |
| nifty-nesting | revived | applied rule: MR-2026-005-collections-abc -> stdlib | E       AttributeError: module 'collections' has no attribute 'Sequence' |
| opium | failed | matcher: MR-2026-006-pep594-modules -> stdlib | E   ModuleNotFoundError: No module named 'cgi' |
| OutputLilyPond | failed | matcher: MR-2026-001-imp-to-importlib -> stdlib | E   ModuleNotFoundError: No module named 'imp' |
| pandas-compat | failed | applied rule: MR-2026-012-configparser -> stdlib | AttributeError: module 'configparser' has no attribute 'SafeConfigParser'. Did you mean: 'RawConfigParser'? |
| peewee-validates-updated | revived | applied rule: MR-2026-005-collections-abc -> stdlib | E   ImportError: cannot import name 'Iterable' from 'collections' (/usr/local/lib/python3.13/collections/__init__.py) |
| picklepipe | failed | matcher: MR-2026-005-collections-abc -> stdlib | E   ImportError: cannot import name 'Mapping' from 'collections' (/usr/local/lib/python3.13/collections/__init__.py) |
| ppu | failed | applied rule: MR-2026-002-open-u-mode -> stdlib, MR-2026-002-open-u-mode -> stdlib | ValueError: invalid mode: 'rU' |
| PyHatch | revived | applied rule: MR-2026-012-configparser -> stdlib | E   AttributeError: module 'configparser' has no attribute 'SafeConfigParser'. Did you mean: 'RawConfigParser'? |
| pyhomogeneity | revived | applied rule: MR-2026-012-configparser -> stdlib, MR-2026-012-configparser -> stdlib | AttributeError: module 'configparser' has no attribute 'SafeConfigParser'. Did you mean: 'RawConfigParser'? |
| pySCM | revived | applied rule: MR-2026-012-configparser -> stdlib | AttributeError: module 'configparser' has no attribute 'SafeConfigParser'. Did you mean: 'RawConfigParser'? |
| python-ls | revived | applied rule: MR-2026-005-collections-abc -> stdlib | ImportError: cannot import name 'Container' from 'collections' (/usr/local/lib/python3.13/collections/__init__.py) |
| qt-epics | revived | applied rule: MR-2026-012-configparser -> stdlib | AttributeError: module 'configparser' has no attribute 'SafeConfigParser'. Did you mean: 'RawConfigParser'? |
| requests-staticmock | failed | text pattern: changed stdlib API in inspect | E           AttributeError: module 'inspect' has no attribute 'getargspec'. Did you mean: 'getargs'? |
| runeberg | blocked | matcher: MR-2026-005-collections-abc -> stdlib | E   ImportError: cannot import name 'Sized' from 'collections' (/usr/local/lib/python3.13/collections/__init__.py) |
| semvergen | revived | applied rule: MR-2026-001-imp-to-importlib -> stdlib | ModuleNotFoundError: No module named 'imp' |
| skfdiff | failed | applied rule: MR-2026-012-configparser -> stdlib | AttributeError: module 'configparser' has no attribute 'SafeConfigParser'. Did you mean: 'RawConfigParser'? |
| sparsedlist | revived | applied rule: MR-2026-005-collections-abc -> stdlib | E   ImportError: cannot import name 'MutableSequence' from 'collections' (/usr/local/lib/python3.13/collections/__init__.py) |
| sputr | blocked | matcher: MR-2026-001-imp-to-importlib -> stdlib | E   ModuleNotFoundError: No module named 'imp' |
| stilus | failed | matcher: MR-2026-001-imp-to-importlib -> stdlib | ModuleNotFoundError: No module named 'imp' |
| storage-manager | failed | matcher: MR-2026-005-collections-abc -> stdlib | E   ImportError: cannot import name 'Iterable' from 'collections' (/usr/local/lib/python3.13/collections/__init__.py) |
| tangled | failed | matcher: MR-2026-005-collections-abc -> stdlib | E   ImportError: cannot import name 'MutableMapping' from 'collections' (/usr/local/lib/python3.13/collections/__init__.py) |
| tiny-api | failed | matcher: MR-2026-006-pep594-modules -> stdlib | E   ModuleNotFoundError: No module named 'cgi' |
| typet | failed | text pattern: changed stdlib API in typing | E   ImportError: cannot import name '_get_defaults' from 'typing' (/usr/local/lib/python3.13/typing.py) |
| unilog | revived | applied rule: MR-2026-005-collections-abc -> stdlib | AttributeError: module 'collections' has no attribute 'Mapping' |
| vittles | failed | applied rule: MR-2026-012-configparser -> stdlib | AttributeError: module 'configparser' has no attribute 'SafeConfigParser'. Did you mean: 'RawConfigParser'? |
| weihnachtsgurke | failed | applied rule: MR-2026-001-imp-to-importlib -> stdlib | ModuleNotFoundError: No module named 'imp' |
| weilan | revived | applied rule: MR-2026-012-configparser -> stdlib | AttributeError: module 'configparser' has no attribute 'SafeConfigParser'. Did you mean: 'RawConfigParser'? |

## third-party

Evidence kinds: matcher: 1, text pattern: 41.

Rule/pattern mapping used: MR-2026-007-flask-ext -> third-party; missing third-party module AnkiTools; missing third-party module ConfigParser; missing third-party module IPython; missing third-party module UserDict; missing third-party module _pytest; missing third-party module acme; missing third-party module androguard; missing third-party module attr; missing third-party module boto; missing third-party module botocore; missing third-party module click; missing third-party module django; missing third-party module elasticsearch; missing third-party module graphql; missing third-party module jinja2; missing third-party module jsonschema; missing third-party module keras; missing third-party module markupsafe; missing third-party module mistune; missing third-party module numpy; missing third-party module pandas; missing third-party module pip; missing third-party module pulp; missing third-party module pybtex; missing third-party module pymongo; missing third-party module scipy; missing third-party module setup_utils; missing third-party module sklearn; missing third-party module slackclient; missing third-party module sqlalchemy; missing third-party module tibiapy; missing third-party module urllib3; missing third-party module zope.

Brought back: none.

| package | tier | deciding evidence | first error line |
|---|---|---|---|
| arborq | failed | text pattern: missing third-party module UserDict | E   ModuleNotFoundError: No module named 'UserDict' |
| awkupy | blocked | text pattern: missing third-party module IPython | E   ModuleNotFoundError: No module named 'IPython.conftest' |
| bad-framework | failed | text pattern: missing third-party module pandas | E   ModuleNotFoundError: No module named 'pandas' |
| bert-build | blocked | text pattern: missing third-party module _pytest | E   ImportError: cannot import name 'compile' from '_pytest._code' (/usr/local/lib/python3.13/site-packages/_pytest/_code/__init__.py) |
| bigarray | failed | text pattern: missing third-party module pip | ModuleNotFoundError: No module named 'pip' |
| boostsrl | alive (matches era) | text pattern: missing third-party module sklearn | E       ImportError: cannot import name '_get_blas_info' from 'sklearn.utils._show_versions' (/tmp/.local/lib/python3.13/site-packages/sklearn/utils/_show_versions.py) |
| bots-ediint | failed | text pattern: missing third-party module django | E   ImportError: cannot import name 'ugettext' from 'django.utils.translation' (/tmp/.local/lib/python3.13/site-packages/django/utils/translation/__init__.py) |
| certbot-dns-clouddns | failed | text pattern: missing third-party module zope | E   ModuleNotFoundError: No module named 'zope' |
| certbot-dns-stackpath | failed | text pattern: missing third-party module acme | E   ModuleNotFoundError: No module named 'acme.magic_typing' |
| cgm-3d-cnn | failed | text pattern: missing third-party module keras | E   ImportError: cannot import name 'np_utils' from 'keras.utils' (/tmp/.local/lib/python3.13/site-packages/keras/utils/__init__.py) |
| cocoscore | blocked | text pattern: missing third-party module pandas | E   ModuleNotFoundError: No module named 'pandas.util.testing' |
| configutil | blocked | text pattern: missing third-party module ConfigParser | E   ModuleNotFoundError: No module named 'ConfigParser' |
| django-rest-framework-expandable | failed | text pattern: missing third-party module setup_utils | ModuleNotFoundError: No module named 'setup_utils' |
| django-rest-framework-helpers | failed | text pattern: missing third-party module setup_utils | ModuleNotFoundError: No module named 'setup_utils' |
| elasticbatch | blocked | text pattern: missing third-party module elasticsearch | E   ImportError: cannot import name 'ElasticsearchException' from 'elasticsearch' (/tmp/.local/lib/python3.13/site-packages/elasticsearch/__init__.py) |
| fetchai-ledger-api | failed | text pattern: missing third-party module urllib3 | E   ModuleNotFoundError: No module named 'urllib3.packages.six.moves' |
| Flask-Mako | blocked | matcher: MR-2026-007-flask-ext -> third-party | E   ModuleNotFoundError: No module named 'flask.ext' |
| gitlabirced | failed | text pattern: missing third-party module urllib3 | E   ModuleNotFoundError: No module named 'urllib3.packages.six.moves' |
| guildwatcher | blocked | text pattern: missing third-party module tibiapy | E   ImportError: cannot import name 'Guild' from 'tibiapy' (/tmp/.local/lib/python3.13/site-packages/tibiapy/__init__.py) |
| idlewild | blocked | text pattern: missing third-party module graphql | E   ImportError: cannot import name 'format_error' from 'graphql.error' (/tmp/.local/lib/python3.13/site-packages/graphql/error/__init__.py) |
| jinja24doc | failed | text pattern: missing third-party module jinja2 | ModuleNotFoundError: No module named 'jinja2' |
| konverter | failed | text pattern: missing third-party module markupsafe | E   ImportError: cannot import name 'soft_unicode' from 'markupsafe' (/tmp/.local/lib/python3.13/site-packages/markupsafe/__init__.py) |
| lsankidb | failed | text pattern: missing third-party module AnkiTools | E   ModuleNotFoundError: No module named 'AnkiTools.tools' |
| marianoleonardo.dojot.module | failed | text pattern: missing third-party module urllib3 | E   ModuleNotFoundError: No module named 'urllib3.packages.six.moves' |
| markdown-external-link-finder | failed | text pattern: missing third-party module mistune | E   ImportError: cannot import name 'Renderer' from 'mistune' (/tmp/.local/lib/python3.13/site-packages/mistune/__init__.py). Did you mean: 'renderers'? |
| ndk | failed | text pattern: missing third-party module attr | E   ModuleNotFoundError: No module named 'attr' |
| nifi.flowfile | failed | text pattern: missing third-party module attr | E   ModuleNotFoundError: No module named 'attr' |
| openbases | alive (matches era) | text pattern: missing third-party module pybtex | E       ModuleNotFoundError: No module named 'pybtex' |
| os-spage | failed | text pattern: missing third-party module jsonschema | E   ModuleNotFoundError: No module named 'jsonschema.compat' |
| phtml | alive (matches era) | text pattern: missing third-party module jinja2 | E       ModuleNotFoundError: No module named 'jinja2' |
| pushapkscript | failed | text pattern: missing third-party module androguard | E   ModuleNotFoundError: No module named 'androguard.core.bytecodes' |
| pynamics365 | failed | text pattern: missing third-party module urllib3 | E   ModuleNotFoundError: No module named 'urllib3.packages.six.moves' |
| pytest-rng | blocked | text pattern: missing third-party module numpy | E   ModuleNotFoundError: No module named 'numpy' |
| python-libnessus | alive (matches era) | text pattern: missing third-party module pymongo | E   ModuleNotFoundError: No module named 'pymongo' |
| rabird.html | failed | text pattern: missing third-party module pip | ModuleNotFoundError: No module named 'pip' |
| resseg | blocked | text pattern: missing third-party module click | E   ModuleNotFoundError: No module named 'click' |
| s3tail | failed | text pattern: missing third-party module boto | E   ModuleNotFoundError: No module named 'boto.vendored.six.moves' |
| s3vaultlib | failed | text pattern: missing third-party module botocore | E   ModuleNotFoundError: No module named 'botocore.vendored.six.moves' |
| SEIR | failed | text pattern: missing third-party module scipy | E   ImportError: cannot import name 'cumtrapz' from 'scipy.integrate' (/tmp/.local/lib/python3.13/site-packages/scipy/integrate/__init__.py) |
| simpleor | failed | text pattern: missing third-party module pulp | E   ImportError: cannot import name 'LpStatus' from 'pulp' (/tmp/.local/lib/python3.13/site-packages/pulp/__init__.py) |
| slack-backup | failed | text pattern: missing third-party module slackclient | E   ModuleNotFoundError: No module named 'slackclient' |
| sqlsoup | failed | text pattern: missing third-party module sqlalchemy | E   ImportError: cannot import name 'MapperExtension' from 'sqlalchemy.orm.interfaces' (/tmp/.local/lib/python3.13/site-packages/sqlalchemy/orm/interfaces.py) |

## toolchain

Evidence kinds: applied rule: 11, matcher: 51, text pattern: 5.

Rule/pattern mapping used: MR-2026-003-pep440-version -> toolchain; MR-2026-004-author-2to3 -> toolchain, MR-2026-004-author-2to3 -> toolchain, MR-2026-004-author-2to3 -> toolchain, MR-2026-004-author-2to3 -> toolchain, MR-2026-004-author-2to3 -> toolchain, MR-2026-004-author-2to3 -> toolchain, MR-2026-004-author-2to3 -> toolchain, MR-2026-004-author-2to3 -> toolchain; MR-2026-011-pkg-resources -> toolchain; MR-2026-011-pkg-resources -> toolchain, MR-2026-011-pkg-resources -> toolchain; setuptools/pip/build-backend pattern.

Brought back: acdh-uri-norm-rules, dhivehi-nlp, Flask-Seeder, mixemup, multinorm, quippy.

| package | tier | deciding evidence | first error line |
|---|---|---|---|
| acdh-uri-norm-rules | revived | applied rule: MR-2026-011-pkg-resources -> toolchain | E   ModuleNotFoundError: No module named 'pkg_resources' |
| amtool | failed | applied rule: MR-2026-011-pkg-resources -> toolchain | E   ModuleNotFoundError: No module named 'pkg_resources' |
| aspen | failed | matcher: MR-2026-011-pkg-resources -> toolchain | E   ModuleNotFoundError: No module named 'pkg_resources' |
| bdrxml | failed | matcher: MR-2026-011-pkg-resources -> toolchain | E   ModuleNotFoundError: No module named 'pkg_resources' |
| bidsphysio.session | failed | matcher: MR-2026-011-pkg-resources -> toolchain | E   ModuleNotFoundError: No module named 'pkg_resources' |
| bin-tree | failed | matcher: MR-2026-011-pkg-resources -> toolchain | ModuleNotFoundError: No module named 'pkg_resources' |
| binalyzer-data-provider | failed | matcher: MR-2026-003-pep440-version -> toolchain | raise InvalidVersion(f"Invalid version: {version!r}") from None |
| binalyzer-rest | failed | matcher: MR-2026-003-pep440-version -> toolchain | raise InvalidVersion(f"Invalid version: {version!r}") from None |
| camguard | failed | matcher: MR-2026-011-pkg-resources -> toolchain | E   ModuleNotFoundError: No module named 'pkg_resources' |
| cbr-analysis | failed | matcher: MR-2026-003-pep440-version -> toolchain | error: metadata-generation-failed |
| classification-confidence-intervals | failed | matcher: MR-2026-011-pkg-resources -> toolchain | ModuleNotFoundError: No module named 'pkg_resources' |
| CloudHummingbird | failed | matcher: MR-2026-003-pep440-version -> toolchain | error: metadata-generation-failed |
| cloudsearch | failed | matcher: MR-2026-011-pkg-resources -> toolchain | ModuleNotFoundError: No module named 'pkg_resources' |
| coodict | failed | matcher: MR-2026-011-pkg-resources -> toolchain | ModuleNotFoundError: No module named 'pkg_resources' |
| CslBot | failed | applied rule: MR-2026-011-pkg-resources -> toolchain | E   ModuleNotFoundError: No module named 'pkg_resources' |
| data-engineering-extract-metadata | failed | matcher: MR-2026-011-pkg-resources -> toolchain | ModuleNotFoundError: No module named 'pkg_resources' |
| databind.binary | failed | matcher: MR-2026-011-pkg-resources -> toolchain | E   ModuleNotFoundError: No module named 'pkg_resources' |
| deepsurvk | failed | matcher: MR-2026-003-pep440-version -> toolchain | error: metadata-generation-failed |
| deetly | failed | matcher: MR-2026-011-pkg-resources -> toolchain | ModuleNotFoundError: No module named 'pkg_resources' |
| dffml-feature-auth | failed | matcher: MR-2026-011-pkg-resources -> toolchain | E   ModuleNotFoundError: No module named 'pkg_resources' |
| dhivehi-nlp | revived | applied rule: MR-2026-011-pkg-resources -> toolchain | E   ModuleNotFoundError: No module named 'pkg_resources' |
| dhm-module-base | failed | matcher: MR-2026-011-pkg-resources -> toolchain | E   ModuleNotFoundError: No module named 'pkg_resources' |
| dowsing | failed | text pattern: setuptools/pip/build-backend pattern | ImportError: Failed to import test module: dowsing.setuptools |
| DRecPy | failed | text pattern: setuptools/pip/build-backend pattern | error in DRecPy setup command: 'install_requires' must be a string or iterable of strings containing valid project/version requirement specifiers; Expected comma (within version specifier), semicolon (after version specifier) or end |
| edaac | failed | matcher: MR-2026-011-pkg-resources -> toolchain | ModuleNotFoundError: No module named 'pkg_resources' |
| fastkml-klinden | failed | applied rule: MR-2026-011-pkg-resources -> toolchain | E   ModuleNotFoundError: No module named 'pkg_resources' |
| Flask-mdform | failed | matcher: MR-2026-011-pkg-resources -> toolchain | E   ModuleNotFoundError: No module named 'pkg_resources' |
| Flask-Seeder | revived | applied rule: MR-2026-011-pkg-resources -> toolchain | E   ModuleNotFoundError: No module named 'pkg_resources' |
| genetic-algorithms | failed | matcher: MR-2026-011-pkg-resources -> toolchain | ModuleNotFoundError: No module named 'pkg_resources' |
| geographica-longitude | failed | matcher: MR-2026-011-pkg-resources -> toolchain | ModuleNotFoundError: No module named 'pkg_resources' |
| giovanni | failed | matcher: MR-2026-003-pep440-version -> toolchain | error: metadata-generation-failed |
| hedgehog-pyvisa-sim | failed | matcher: MR-2026-011-pkg-resources -> toolchain | E   ModuleNotFoundError: No module named 'pkg_resources' |
| hop-plugin-snews | failed | text pattern: setuptools/pip/build-backend pattern | error in hop-plugin-snews setup command: 'python_requires' must be a string containing valid version specifiers; Invalid specifier: '>=3.6.*' |
| ipy-pdcache | failed | matcher: MR-2026-011-pkg-resources -> toolchain | ModuleNotFoundError: No module named 'pkg_resources' |
| jivago-streams | failed | matcher: MR-2026-011-pkg-resources -> toolchain | ModuleNotFoundError: No module named 'pkg_resources' |
| kore-plugins-env | failed | matcher: MR-2026-011-pkg-resources -> toolchain | E   ModuleNotFoundError: No module named 'pkg_resources' |
| mcqa-utils | failed | text pattern: setuptools/pip/build-backend pattern | pip._vendor.pyproject_hooks._impl.BackendUnavailable: Cannot import 'setuptools.build_meta' |
| medmij-oauth | failed | matcher: MR-2026-011-pkg-resources -> toolchain | E   ModuleNotFoundError: No module named 'pkg_resources' |
| metanetx-assets | failed | matcher: MR-2026-011-pkg-resources -> toolchain | ModuleNotFoundError: No module named 'pkg_resources' |
| mixemup | revived | applied rule: MR-2026-011-pkg-resources -> toolchain | E   ModuleNotFoundError: No module named 'pkg_resources' |
| mu-python-library | failed | matcher: MR-2026-011-pkg-resources -> toolchain | ModuleNotFoundError: No module named 'pkg_resources' |
| multinorm | restored to era | applied rule: MR-2026-011-pkg-resources -> toolchain | E   ModuleNotFoundError: No module named 'pkg_resources' |
| nf1 | partial | applied rule: MR-2026-004-author-2to3 -> toolchain, MR-2026-004-author-2to3 -> toolchain, MR-2026-004-author-2to3 -> toolchain, MR-2026-004-author-2to3 -> toolchain, MR-2026-004-author-2to3 -> toolchain, MR-2026-004-author-2to3 -> toolchain, MR-2026-004-author-2to3 -> toolchain, MR-2026-004-author-2to3 -> toolchain | error in nf1 setup command: use_2to3 is invalid. |
| opentelemetry-tools-google-cloud | failed | matcher: MR-2026-011-pkg-resources -> toolchain | E   ModuleNotFoundError: No module named 'pkg_resources' |
| plainbox | failed | applied rule: MR-2026-011-pkg-resources -> toolchain, MR-2026-011-pkg-resources -> toolchain | E   ModuleNotFoundError: No module named 'pkg_resources' |
| punsy | failed | matcher: MR-2026-011-pkg-resources -> toolchain | ModuleNotFoundError: No module named 'pkg_resources' |
| pybo | failed | matcher: MR-2026-011-pkg-resources -> toolchain | ModuleNotFoundError: No module named 'pkg_resources' |
| pymzid | failed | matcher: MR-2026-011-pkg-resources -> toolchain | ModuleNotFoundError: No module named 'pkg_resources' |
| pysoilmap | failed | matcher: MR-2026-011-pkg-resources -> toolchain | ModuleNotFoundError: No module named 'pkg_resources' |
| pytest-tornado | failed | matcher: MR-2026-011-pkg-resources -> toolchain | E   ModuleNotFoundError: No module named 'pkg_resources' |
| quippy | restored to era | applied rule: MR-2026-011-pkg-resources -> toolchain | E   ModuleNotFoundError: No module named 'pkg_resources' |
| qurcol | failed | matcher: MR-2026-003-pep440-version -> toolchain | error: metadata-generation-failed |
| rabird.core | failed | matcher: MR-2026-011-pkg-resources -> toolchain | ModuleNotFoundError: No module named 'pkg_resources' |
| rantanplan | failed | text pattern: setuptools/pip/build-backend pattern | ImportError: cannot import name 'msvccompiler' from 'distutils' (/tmp/pip-build-env-39bnm3ys/overlay/lib/python3.13/site-packages/setuptools/_distutils/__init__.py). Did you mean: 'ccompiler'? |
| rutermextract | failed | matcher: MR-2026-011-pkg-resources -> toolchain | E       ModuleNotFoundError: No module named 'pkg_resources' |
| sawatabi | failed | matcher: MR-2026-011-pkg-resources -> toolchain | ModuleNotFoundError: No module named 'pkg_resources' |
| scoptrial | failed | matcher: MR-2026-011-pkg-resources -> toolchain | ModuleNotFoundError: No module named 'pkg_resources' |
| serial | failed | matcher: MR-2026-011-pkg-resources -> toolchain | ModuleNotFoundError: No module named 'pkg_resources' |
| subbreaker | failed | matcher: MR-2026-003-pep440-version -> toolchain | error: metadata-generation-failed |
| summarize-requirements | failed | matcher: MR-2026-011-pkg-resources -> toolchain | E   ModuleNotFoundError: No module named 'pkg_resources' |
| tailon | failed | matcher: MR-2026-011-pkg-resources -> toolchain | E   ModuleNotFoundError: No module named 'pkg_resources' |
| tdx2csv | failed | matcher: MR-2026-011-pkg-resources -> toolchain | ModuleNotFoundError: No module named 'pkg_resources' |
| text-classification-keras | failed | matcher: MR-2026-011-pkg-resources -> toolchain | ModuleNotFoundError: No module named 'pkg_resources' |
| trackingprotection-tools | failed | matcher: MR-2026-003-pep440-version -> toolchain | error: metadata-generation-failed |
| trecs | failed | matcher: MR-2026-003-pep440-version -> toolchain | error: metadata-generation-failed |
| XenoMapper | blocked | matcher: MR-2026-011-pkg-resources -> toolchain | E   ModuleNotFoundError: No module named 'pkg_resources' |
| zentinel | failed | matcher: MR-2026-011-pkg-resources -> toolchain | ModuleNotFoundError: No module named 'pkg_resources' |

## test

Evidence kinds: applied rule: 23, matcher: 1, text pattern: 57.

Rule/pattern mapping used: MR-2026-010-missing-dependency -> test; MR-2026-010-missing-dependency -> test, t001-modernize-transforms -> test; pytest/test-code failure pattern; t001-modernize-transforms -> test.

Brought back: calc-demo, cmdlet, cricket, crypto-cookie, cybox, gtin-validator, jsonschema_serialize_fork, jsonut, judge, Kruskals, marshmallowjson, pandevice, pysrt, pytest-doctest-import, python-xml-hl7, tplconfig, vector-shortcuts, viaenv.

| package | tier | deciding evidence | first error line |
|---|---|---|---|
| adlib27 | failed | text pattern: pytest/test-code failure pattern | FAILED tests/test_interact.py::test_good_optvals - TypeError: 'float' object ... |
| alacrity | alive (matches era) | text pattern: pytest/test-code failure pattern | FAILED alacrity/tests/test_lib.py::TestParser::test_git_init - AssertionError... |
| automate-sonos-plugin | failed | text pattern: pytest/test-code failure pattern | ERROR soco_plugin/tests/test_doctests.py - TypeError: typevar() argument 'nam... |
| blast2xl | failed | text pattern: pytest/test-code failure pattern | FAILED tests/test_blast2xl.py::test_command_line_interface - AssertionError: ... |
| cachel | failed | text pattern: pytest/test-code failure pattern | FAILED tests/test_redis.py::test_redis - redis.exceptions.ConnectionError: Er... |
| calc-demo | revived (tests modernized) | applied rule: t001-modernize-transforms -> test | E       AttributeError: 'TestDiv' object has no attribute 'assertEquals'. Did you mean: 'assertEqual'? |
| candig-common | failed | text pattern: pytest/test-code failure pattern | FAILED tests/test_utils.py::TestUtils::testGetYamlDocument - TypeError: load(... |
| cdcam | blocked | text pattern: pytest/test-code failure pattern | ImportError while loading conftest '/work/src/cdcam-1.0.1/tests/conftest.py'. |
| cmdlet | restored to era | applied rule: MR-2026-010-missing-dependency -> test | E   ModuleNotFoundError: No module named 'six' |
| cmfsapy | failed | text pattern: pytest/test-code failure pattern | FAILED tests/test_cmfsa.py::Test::test_cmfsa - TypeError: Unexpected keyword ... |
| conference-scheduler-cli | alive (matches era) | text pattern: pytest/test-code failure pattern | FAILED tests/test_denormalise.py::test_allocations - KeyError: 'duration' |
| container-prefab | alive (matches era) | text pattern: pytest/test-code failure pattern | FAILED tests/test_image_graph.py::test_build_on_validation_error - assert ['r... |
| correios-python-sdk | alive (matches era) | text pattern: pytest/test-code failure pattern | FAILED tests/test_correios.py::TestCorreios::test_correios_get_shipping_rates_multiple_service_errors |
| credentials-manager | failed | text pattern: pytest/test-code failure pattern | ERROR credentials_manager/test_creds_manager.py - KeyError: 'keyring.backends' |
| cricket | revived (tests modernized) | applied rule: t001-modernize-transforms -> test | E       AttributeError: 'FindLabelTests' object has no attribute 'assertEquals'. Did you mean: 'assertEqual'? |
| cryptbase | alive (matches era) | text pattern: pytest/test-code failure pattern | FAILED tests/test_cryptbase.py::test_main - AssertionError: assert '1.0.0' ==... |
| crypto-cookie | revived | applied rule: MR-2026-010-missing-dependency -> test | E   ModuleNotFoundError: No module named 'six' |
| csvkitcat | failed | applied rule: MR-2026-010-missing-dependency -> test | E   ModuleNotFoundError: No module named 'six' |
| cybox | revived (tests modernized) | applied rule: t001-modernize-transforms -> test | E   AttributeError: module 'collections' has no attribute 'MutableSequence' |
| ddtruss | failed | text pattern: pytest/test-code failure pattern | FAILED test/test_truss.py::test_data_driven_solver[5000] - TypeError: Unexpec... |
| devtracker | alive (matches era) | text pattern: pytest/test-code failure pattern | FAILED devtracker/test_devtracker.py::test_get_working_dir - AssertionError: ... |
| django2-babel | blocked | text pattern: pytest/test-code failure pattern | ImportError while loading conftest '/work/src/django2-babel-0.6.3/tests/conftest.py'. |
| enmerkar | blocked | text pattern: pytest/test-code failure pattern | ImportError while loading conftest '/work/src/enmerkar-0.7.1/tests/conftest.py'. |
| exceliser | failed | text pattern: pytest/test-code failure pattern | ImportError while loading conftest '/work/src/repo/tests/conftest.py'. |
| faros | failed | text pattern: pytest/test-code failure pattern | FAILED tests/test_utils.py::UtilsTest::test_deep_diff - AssertionError: '[\n\... |
| flask-squirrel | blocked | text pattern: pytest/test-code failure pattern | ImportError while loading conftest '/work/src/flask-squirrel-0.1.1/tests/conftest.py'. |
| fmap | failed | text pattern: pytest/test-code failure pattern | FAILED tests/test_fmap.py::test_fmap_invocation - AssertionError: assert set(... |
| greek-stemmer | failed | text pattern: pytest/test-code failure pattern | FAILED tests/test_stemmer.py::test_stem_examples - TypeError: load() missing ... |
| gtin-validator | revived (tests modernized) | applied rule: MR-2026-010-missing-dependency -> test, t001-modernize-transforms -> test | E   ModuleNotFoundError: No module named 'six' |
| honestybox-measurement | failed | text pattern: pytest/test-code failure pattern | FAILED measurement/plugins/netflix_fast/tests/test_measurements.py::ErrorsTestCase::test_netflix_api_parse_err |
| htmlcomparator | alive (matches era) | text pattern: pytest/test-code failure pattern | FAILED tests/test_parse.py::TestBasic::test_file_input - FileNotFoundError: [... |
| inference-logic | failed | text pattern: pytest/test-code failure pattern | FAILED tests/test_equality.py::test_recursions_error - AssertionError: assert... |
| inicheck | failed | matcher: MR-2026-010-missing-dependency -> test | E   ModuleNotFoundError: No module named 'six' |
| insteonplm | failed | text pattern: pytest/test-code failure pattern | FAILED tests/test_device.py::test_create_device - TypeError: Lock.__init__() ... |
| ipyrmd | failed | text pattern: pytest/test-code failure pattern | FAILED tests/test_basic.py::TestSpinBasic::test_basic_rmd - AssertionError: "... |
| isort-black-compat | failed | applied rule: MR-2026-010-missing-dependency -> test | E   ModuleNotFoundError: No module named 'distutils' |
| jsonschema_serialize_fork | revived (tests modernized) | applied rule: t001-modernize-transforms -> test | E       AttributeError: 'TestDraft3' object has no attribute 'assertEquals'. Did you mean: 'assertEqual'? |
| jsonut | revived (tests modernized) | applied rule: t001-modernize-transforms -> test | AttributeError: 'MyTestCase' object has no attribute 'assert_'. Did you mean: 'assertIn'? |
| judge | revived (tests modernized) | applied rule: t001-modernize-transforms -> test | E       AttributeError: module 'collections' has no attribute 'Callable' |
| kpytrends | alive (matches era) | text pattern: pytest/test-code failure pattern | FAILED pytrends/test_trendReq.py::TestTrendReq::test_top_charts - TypeError: ... |
| Kruskals | revived (tests modernized) | applied rule: t001-modernize-transforms -> test | E   ImportError: cannot import name 'Iterable' from 'collections' (/usr/local/lib/python3.13/collections/__init__.py) |
| litvarpy | failed | text pattern: pytest/test-code failure pattern | no matching rule for remaining error: FAILED tests/test_core.py::TestCore::test_variation_search - TypeError: urlop... |
| location-guessing-game-telegram-bot | blocked | text pattern: pytest/test-code failure pattern | ImportError while loading conftest '/work/src/location-guessing-game-telegram-bot-0.1.1/tests/conftest.py'. |
| logs-analyzer | failed | text pattern: pytest/test-code failure pattern | FAILED tests/test_lib.py::TestLib::test_get_web_requests - re.PatternError: g... |
| marshmallow-annotations | blocked | text pattern: pytest/test-code failure pattern | ImportError while loading conftest '/work/src/repo/test/conftest.py'. |
| marshmallowjson | revived | applied rule: MR-2026-010-missing-dependency -> test | E   ModuleNotFoundError: No module named 'distutils' |
| masstable | failed | text pattern: pytest/test-code failure pattern | FAILED tests/test_masstable.py::test_runs - TypeError: read_csv() got an unex... |
| mdpproblog | failed | text pattern: pytest/test-code failure pattern | FAILED tests/test_engine.py::TestEngine::test_get_assignment - AssertionError |
| mdx_embedly | failed | text pattern: pytest/test-code failure pattern | FAILED tests/test_mdx_embedly.py::test_embedly - TypeError: EmbedlyExtension.... |
| minipam | alive (matches era) | text pattern: pytest/test-code failure pattern | FAILED tests/test_ipam.py::TestMinIpam::test_load_save - FileNotFoundError: [... |
| mpfs2 | failed | text pattern: pytest/test-code failure pattern | FAILED tests/test_mpfs2.py::Mpfs2TestCase::test_unknown_opt - AssertionError:... |
| mygene | alive (matches era) | applied rule: MR-2026-010-missing-dependency -> test | ModuleNotFoundError: No module named 'nose' |
| pandevice | restored to era | applied rule: MR-2026-010-missing-dependency -> test | E   ModuleNotFoundError: No module named 'distutils' |
| pep440-version-compare-cli | blocked | text pattern: pytest/test-code failure pattern | ImportError while loading conftest '/work/src/pep440-version-compare-cli-1.0.10/tests/conftest.py'. |
| perceiver-model | failed | text pattern: pytest/test-code failure pattern | FAILED tests/test_decoders.py::test_pixel_image_decoder - AssertionError: app... |
| piripherals | alive (matches era) | text pattern: pytest/test-code failure pattern | ERROR tests/test_mpd.py::test_mpd_connect - NameError: name 'MPDClient' is no... |
| pydata-factory | failed | text pattern: pytest/test-code failure pattern | FAILED tests/test_gen_schema.py::test_schema_from_sql[db.sqlite] - KeyError: ... |
| pydetector | alive (matches era) | text pattern: pytest/test-code failure pattern | no matching rule for remaining error: FAILED tests/test_ast.py::Test10Ast::test_both_ast - AssertionError: 3 != 6 |
| pysen-ls | failed | text pattern: pytest/test-code failure pattern | ERROR tests/test_diagnostics.py - TypeError: ForwardRef._evaluate() missing 1... |
| pysrt | revived (tests modernized) | applied rule: t001-modernize-transforms -> test | E       AttributeError: 'TestSlice' object has no attribute 'assertEquals'. Did you mean: 'assertEqual'? |
| pytest-doctest-import | revived | applied rule: MR-2026-010-missing-dependency -> test | E   ModuleNotFoundError: No module named 'six' |
| python-xml-hl7 | revived | applied rule: MR-2026-010-missing-dependency -> test | E   ModuleNotFoundError: No module named 'six' |
| que-py | failed | text pattern: pytest/test-code failure pattern | FAILED tests/test_query.py::test_select_default_style - AssertionError: asser... |
| rstwatch | failed | text pattern: pytest/test-code failure pattern | FAILED tests/test_util.py::TestUtil::test_broken_include - AssertionError: 1 ... |
| S3Scanner | failed | text pattern: pytest/test-code failure pattern | no matching rule for remaining error: FAILED tests/test_scanner.py::test_arguments - AssertionError: assert 'Warnin... |
| scibeam | failed | text pattern: pytest/test-code failure pattern | ERROR scibeam/tests/test_base.py - pandas.errors.OptionError: Pattern matched... |
| sensitive-variables | failed | text pattern: pytest/test-code failure pattern | FAILED tests/test_basic.py::test_basic - AssertionError: assert (43089 - 2908... |
| snakejazz | failed | applied rule: MR-2026-010-missing-dependency -> test | ModuleNotFoundError: No module named 'distutils' |
| snipty | failed | text pattern: pytest/test-code failure pattern | no matching rule for remaining error: FAILED tests/test_snipty.py::test_snipty_install_package - TypeError: load() ... |
| sphinx-litprog | failed | text pattern: pytest/test-code failure pattern | FAILED tests/test_sphinx_litprog.py::test_sphinx_litprog - TypeError: main() ... |
| sphinxcontrib-restbuilder | failed | text pattern: pytest/test-code failure pattern | FAILED tests/test_sphinx_versionmodified.py::test_versionadded - AssertionError |
| swagger-parser | blocked | text pattern: pytest/test-code failure pattern | ImportError while loading conftest '/work/src/swagger_parser-1.0.2/tests/conftest.py'. |
| sym-awslambda | failed | text pattern: pytest/test-code failure pattern | ERROR sym/awslambda/tests/dispatch_test.py - TypeError: Descriptors cannot be... |
| tablepyxl | failed | text pattern: pytest/test-code failure pattern | FAILED tests/test_tablepyxl.py::TestTablepyxl::test_width - AssertionError: 1... |
| tox-venv | blocked | text pattern: pytest/test-code failure pattern | ImportError while loading conftest '/work/src/tox-venv-0.4.0/tests/conftest.py'. |
| tplconfig | revived (tests modernized) | applied rule: t001-modernize-transforms -> test | E       AttributeError: 'ConfigTestCase' object has no attribute 'assertEquals'. Did you mean: 'assertEqual'? |
| tuneconfig | blocked | text pattern: pytest/test-code failure pattern | ImportError while loading conftest '/work/src/tuneconfig-0.14.1/tests/conftest.py'. |
| ustubby | failed | text pattern: pytest/test-code failure pattern | FAILED test/test_basic.py::test_readfrom_mem - AssertionError: assert 'STATIC... |
| vector-shortcuts | revived (tests modernized) | applied rule: t001-modernize-transforms -> test | ValueError, "^Invalid shape \(3L?, 4L?\): pad expects nx3$" |
| viaenv | revived | applied rule: MR-2026-010-missing-dependency -> test | E   ModuleNotFoundError: No module named 'distutils' |
| xcmd | blocked | applied rule: MR-2026-010-missing-dependency -> test | E   ModuleNotFoundError: No module named 'distutils' |

## unclassified

Evidence kinds: applied rule: 1, matcher: 1, none: 314, text pattern: 5.

Rule/pattern mapping used: conflicting patterns: toolchain: setuptools/pip/build-backend pattern; third-party: missing third-party module pkg_resources; conflicting patterns: toolchain: setuptools/pip/build-backend pattern; third-party: missing third-party module setuptools; conflicting patterns: toolchain: setuptools/pip/build-backend pattern; third-party: missing third-party module setuptools_rust; conflicting rules (MR-2026-009-distutils-setup -> stdlib, MR-2026-010-missing-dependency -> test); conflicting rules (MR-2026-010-missing-dependency -> test, MR-2026-005-collections-abc -> stdlib); no explicit pattern matched.

Brought back: none.

| package | tier | deciding evidence | first error line |
|---|---|---|---|
| abl.vpath | failed | none: no explicit pattern matched | ImportError: Failed to import test module: abl.vpath.base |
| acf | failed | none: no explicit pattern matched | raise AttributeError(__former_attrs__[attr], name=None) |
| aiobservable | failed | none: no explicit pattern matched | no matching rule for remaining error: FAILED tests/test_observable.py::test_observable - Failed: async def function... |
| aiohttp-limit | failed | none: no explicit pattern matched | FAILED test/test_limit.py::test_no_limiting - Failed: async def functions are... |
| aiohttp_cas | failed | none: no explicit pattern matched | no matching rule for remaining error: ERROR: Failed building wheel for multidict |
| alogging | alive (matches era) | none: no explicit pattern matched | except (ImportError, KeyError) as e: |
| alpha-shifter-cypher | failed | none: no explicit pattern matched | ImportError: Failed to import test module: alpha_shifter_cypher |
| angel-cd | failed | none: no explicit pattern matched | no matching rule for remaining error: FAILED angel/test/angel_test.py::DemonTestCase::test_angel - igraph._igraph.I... |
| area-attention | failed | none: no explicit pattern matched | suite cannot be run with pytest: sandbox run exceeded the 180s timeout with no matching rule for the stall |
| astmonkey | failed | none: no explicit pattern matched | raise ValueError(f"Unsupported major version: {major}") |
| astor | alive (matches era) | none: no explicit pattern matched | E       ValueError: Exceeds the limit (4300 digits) for integer string conversion; use sys.set_int_max_str_digits() to increase the limit |
| async-rpc | failed | none: no explicit pattern matched | (none) |
| asynccli | failed | none: no explicit pattern matched | raise ValueError('Set of Tasks/Futures is empty.') |
| asynchronize | failed | none: no explicit pattern matched | FAILED test/test_general.py::test_multithreaded_iterator - Failed: async def ... |
| asyncio-fast-portscanner | failed | none: no explicit pattern matched | FAILED tests/test_asyncio_fast_portscanner.py::test_command_line_interface - ... |
| asyncio_utils | failed | none: no explicit pattern matched | FAILED tests/test_asyncio_utils.py::test_aiter - Failed: async def functions ... |
| auditmatica | alive (matches era) | none: no explicit pattern matched | FAILED tests/test_access_log_parser.py::test_parse_log_line[/work/src/auditmatica-0.1.0/tests/fixtures/one_line_access_log_with_user.log-expected_return_value0] |
| autmux | failed | none: no explicit pattern matched | AttributeError: 'build_ext' object has no attribute 'cython_sources' |
| aws-xray-lambda-segment-shim | failed | none: no explicit pattern matched | no matching rule; no error line found (see error_tail) |
| awscli-bastion | failed | none: no explicit pattern matched | FAILED tests/test_awscli_bastion.py::TestAwscli_bastion::test_command_line_interface |
| azure-synapse-spark | failed | none: no explicit pattern matched | ImportError: Failed to import test module: azure.synapse.spark |
| balanced-splits | failed | none: no explicit pattern matched | raise ValueError( |
| bankroll-broker-vanguard | failed | none: no explicit pattern matched | E   AttributeError: 'NoneType' object has no attribute 'DataFrame' |
| bayespropestimation | failed | none: no explicit pattern matched | raise ValueError("The value of `prob` must be in the (0, 1] interval.") |
| bbd | failed | none: no explicit pattern matched | (none) |
| beauty-ocean | failed | none: no explicit pattern matched | E   AttributeError: 'function' object has no attribute 'GREY_82' |
| bhagavad-gita-api | failed | none: no explicit pattern matched | no matching rule for remaining error: ERROR: No matching distribution found for uvicorn<0.15.0,>=0.14.0 |
| bi-lstm-crf | failed | none: no explicit pattern matched | suite cannot be run with pytest: sandbox run exceeded the 180s timeout with no matching rule for the stall |
| biensoxe | failed | none: no explicit pattern matched | ImportError: Failed to import test module: biensoxe.django |
| biobuilder | blocked | none: no explicit pattern matched | E       AttributeError: 'TestUnit' object has no attribute 'unit' |
| bitfinex-py-api | failed | none: no explicit pattern matched | FAILED bfxapi/tests/test_ws_capacity.py::test_ws_creates_new_socket - Failed:... |
| black-macchiato | failed | none: no explicit pattern matched | FAILED test_macchiato.py::test_macchiato['''\n'''\n-"""\n"""\n] - assert '"""... |
| botocore-refreshable-credentials | failed | none: no explicit pattern matched | ImportError: Failed to import test module: botocore_refreshable_credentials |
| bowler | failed | none: no explicit pattern matched | FAIL: test_process_hunks_invalid_hunks (bowler.tests.tool.ToolTest.test_process_hunks_invalid_hunks) |
| bplustree | alive (matches era) | none: no explicit pattern matched | raise ValueError('Cannot iterate with a custom step') |
| bq-genomics-tools | failed | none: no explicit pattern matched | suite cannot be run with pytest: sandbox run exceeded the 180s timeout with no matching rule for the stall |
| brain-app | failed | none: no explicit pattern matched | subprocess.CalledProcessError: Command '['/usr/local/bin/python3.13', 'build.py']' returned non-zero exit status 1. |
| caching-py35 | failed | none: no explicit pattern matched | ERROR: Directory '/work/src/usr' is not installable. Neither 'setup.py' nor 'pyproject.toml' found. |
| cafeteria-simulation | failed | none: no explicit pattern matched | FileNotFoundError: [Errno 2] No such file or directory: './requirements.txt' |
| calcifer | failed | none: no explicit pattern matched | self = <[AttributeError("'PolicyRuleFunc' object has no attribute 'rule_func_name'") raised in repr()] PolicyRuleFunc object at 0x7326a3eaba10> |
| CanD | alive (matches era) | none: no explicit pattern matched | no matching rule for remaining error: FAILED test_metrics.py::test_example_canvas - TypeError: got an unexpected ke... |
| cathartidae | failed | none: no explicit pattern matched | E   AttributeError: module 'attr' has no attribute 's' |
| certbot-dns-bitblaze | failed | none: no explicit pattern matched | FAILED tests/certbot_dns_nextlayer_test.py::AuthenticatorTest::test_cleanup |
| certbot-dns-yandex | failed | none: no explicit pattern matched | AttributeError: 'build_ext' object has no attribute 'cython_sources' |
| cfmacro | alive (matches era) | none: no explicit pattern matched | ERROR tests/test_processor_template.py::test_process |
| cfssl-cli | failed | none: no explicit pattern matched | AttributeError: 'build_ext' object has no attribute 'cython_sources' |
| cgc | failed | none: no explicit pattern matched | ImportError: Failed to import test module: tests |
| chandl | blocked | none: no explicit pattern matched | E       AttributeError: 'FakeFilesystem' object has no attribute 'CreateFile'. Did you mean: 'create_file'? |
| chmutil | failed | none: no explicit pattern matched | AttributeError: module 'PIL.ImageMath' has no attribute 'eval' |
| ci-release-publisher | failed | none: no explicit pattern matched | ImportError: Failed to import test module: ci_release_publisher.latest_release |
| click-keyring | failed | none: no explicit pattern matched | no matching rule for remaining error: FAILED tests/test_cli.py::test_cli_user_at_prompt_pw_as_arg_no_defaults - ass... |
| cluster | failed | none: no explicit pattern matched | ERROR: Directory '/work/src/usr' is not installable. Neither 'setup.py' nor 'pyproject.toml' found. |
| cmake-checker | alive (matches era) | none: no explicit pattern matched | raise ValueError('stdin and input arguments may not both be used.') |
| code-opener-cli | alive (matches era) | none: no explicit pattern matched | FAILED code_opener_cli/tests/test_main.py::test_open_project_present - Assert... |
| colormath | failed | none: no explicit pattern matched | ERROR tests/test_color_appearance_models.py::TestNayataniColorAppearanceModel |
| compatibleversion | failed | none: no explicit pattern matched | behavior-match could not run (public-API discovery failed (exit 32): |
| compimg | failed | none: no explicit pattern matched | + /usr/local/bin/python3.13 /tmp/pip-install-lkxdphyj/numpy_901ad6bd44b049e098a4913a85f20957/vendored-meson/meson/meson.py setup /tmp/pip-install-lkxdphyj/numpy_901ad6bd44b049e098a4913a85f20957 /tmp/pip-install-lkxdphyj/numpy_901ad6bd44b049e098a4913a85f20957/.mesonpy-lkq149qk -Dbuildtype=release -Db |
| configerus | failed | none: no explicit pattern matched | FAILED configerus/test/test_1_load.py::BasicConstruct::test_construct_2_single_bootstrap |
| confiture | failed | none: no explicit pattern matched | ERROR confiture/tests/test_parser.py - Failed: 'yield' keyword is allowed in ... |
| consecution | alive (matches era) | none: no explicit pattern matched | ImportError: Failed to import test module: consecution.tests.nodes_tests |
| coreapi | failed | none: no explicit pattern matched | ImportError: Failed to import test module: coreapi |
| cornutils | failed | none: no explicit pattern matched | + /usr/local/bin/python3.13 /tmp/pip-install-9b3i0jpy/numpy_5849ed821ca8476abc05209d558d29f0/vendored-meson/meson/meson.py setup /tmp/pip-install-9b3i0jpy/numpy_5849ed821ca8476abc05209d558d29f0 /tmp/pip-install-9b3i0jpy/numpy_5849ed821ca8476abc05209d558d29f0/.mesonpy-iskalo1n -Dbuildtype=release -Db |
| cosmospy | alive (matches era) | none: no explicit pattern matched | ERROR tests/test_wallet.py::test_generate_wallet |
| cubejsclientasync | failed | none: no explicit pattern matched | ImportError: Failed to import test module: cubejsclientasync |
| cx16-conv | failed | none: no explicit pattern matched | Traceback (most recent call last): |
| daemoniker | blocked | none: no explicit pattern matched | E   AttributeError: 'FileFinder' object has no attribute 'find_module' |
| danpy | alive (matches era) | none: no explicit pattern matched | >   	assert int(subprocess.check_output(["tput","cols"])) == 80, "Error with get_terminal_width() ImportError mode. The value of int(subprocess.check_output(['tput','cols'])) should be 80 (default pytest terminal size), instead of " + str(int(subprocess.check_output(["tput","cols"]))) |
| dataclass-type-validator | failed | none: no explicit pattern matched | FAILED tests/test_validator.py::TestTypeValidationDict::test_build_success - ... |
| dataclass_structor | failed | none: no explicit pattern matched | /tmp/pip-build-env-fezt70c5/overlay/lib/python3.13/site-packages/flit/buildapi.py:2: UserWarning: A package has specified `build-backend = "flit.buildapi"` and is being built with Flit >= 3.10. This is likely to break in a future version. Please change the backend to flit_core.buildapi, and/or speci |
| datetime-diff | failed | none: no explicit pattern matched | (none) |
| db-ops | failed | none: no explicit pattern matched | no matching rule for remaining error: FAILED tests/test_influxhelper.py::SQHelperTesting::test_can_insert_entry_with_no_tags |
| dddpy | failed | none: no explicit pattern matched | no matching rule; no error line found (see error_tail) |
| deflatable-dict | failed | none: no explicit pattern matched | no matching rule; no error line found (see error_tail) |
| demoji-noprint | failed | none: no explicit pattern matched | (none) |
| dephell-markers | failed | none: no explicit pattern matched | E               AttributeError: module 'packaging.markers' has no attribute '_coerce_parse_result' |
| dephell-venvs | failed | none: no explicit pattern matched | E       AttributeError: 'VEnvBuilder' object has no attribute 'scm_ignore_files' |
| dfbgn | failed | none: no explicit pattern matched | # the AttributeError |
| DFOGN | failed | none: no explicit pattern matched | # the AttributeError |
| dictdaora | failed | none: no explicit pattern matched | /tmp/pip-build-env-nw7s2xyf/overlay/lib/python3.13/site-packages/flit/buildapi.py:2: UserWarning: A package has specified `build-backend = "flit.buildapi"` and is being built with Flit >= 3.10. This is likely to break in a future version. Please change the backend to flit_core.buildapi, and/or speci |
| difile | failed | none: no explicit pattern matched | raise ValueError("illegal environment variable name") |
| dnspythonchia | alive (matches era) | none: no explicit pattern matched | FAILED tests/test_async.py::AsyncTests::testCanonicalNameDangling - Assertion... |
| doc-cov | failed | none: no explicit pattern matched | no matching rule for remaining error: FAILED tests/test_main.py::test_sample_project - assert 2 == 3 |
| dstl | failed | none: no explicit pattern matched | Cython.Compiler.Errors.CompileError: blis/py.pyx |
| easyquery | failed | none: no explicit pattern matched | # the AttributeError |
| eichhoernchen | blocked | none: no explicit pattern matched | E           AttributeError: 'ConfigParser' object has no attribute 'readfp'. Did you mean: 'read'? |
| erebusfall | failed | none: no explicit pattern matched | raise AttributeError( |
| EXCELerator | failed | none: no explicit pattern matched | /tmp/pip-build-env-_es2ck0_/overlay/lib/python3.13/site-packages/flit/buildapi.py:2: UserWarning: A package has specified `build-backend = "flit.buildapi"` and is being built with Flit >= 3.10. This is likely to break in a future version. Please change the backend to flit_core.buildapi, and/or speci |
| eynnyd | failed | none: no explicit pattern matched | E       AttributeError: 'Something' object has no attribute 'get_or_raise' |
| factors | failed | none: no explicit pattern matched | FAILED factors/tests/test_new_factors.py::test_npx[AEG2011-25-M-40-0.962021849] |
| FAIR-Cells | alive (matches era) | none: no explicit pattern matched | except LocationValueError as e: |
| fastq-statistic | failed | none: no explicit pattern matched | + /usr/local/bin/python3.13 /tmp/pip-install-3n050wpb/numpy_bcc79768e2dd41149061577f4bfe6960/vendored-meson/meson/meson.py setup /tmp/pip-install-3n050wpb/numpy_bcc79768e2dd41149061577f4bfe6960 /tmp/pip-install-3n050wpb/numpy_bcc79768e2dd41149061577f4bfe6960/.mesonpy-l3pv6_s0 -Dbuildtype=release -Db |
| fbs-tutorial-shim | alive (matches era) | none: no explicit pattern matched | no matching rule for remaining error: FAILED tests/test_fbs/builtin_commands/test___init__.py::BuiltInCommandsTest::test_freeze_installer |
| fhir-parse-qs | failed | none: no explicit pattern matched | subprocess.CalledProcessError: Command '['/usr/local/bin/python3.13', 'build.py']' returned non-zero exit status 1. |
| firestore | failed | none: no explicit pattern matched | E               AttributeError: 'int' object has no attribute 'default' |
| Flask-APIBlueprint | failed | none: no explicit pattern matched | ImportError: Failed to import test module: flask_apiblueprint |
| flask-expects-json | failed | none: no explicit pattern matched | no matching rule for remaining error: FAILED tests/test_defaults.py::TestDefaults::test_async_default_works - Asser... |
| Flask-JinjaHelpers | failed | none: no explicit pattern matched | FAILED tests/test_header_sorter.py::TestHeaderSorter::test_render_header_link |
| Flask-Log-Request-ID | alive (matches era) | none: no explicit pattern matched | ImportError: Failed to import test module: tests.ctx_fetcher_tests |
| Flask-ResponseBuilder | failed | none: no explicit pattern matched | E   AttributeError: module 'flask.json' has no attribute 'JSONEncoder' |
| flask_siilo | failed | none: no explicit pattern matched | E   ImportError: cannot import name '_app_ctx_stack' from 'flask' (/tmp/.local/lib/python3.13/site-packages/flask/__init__.py) |
| fluidspaces | failed | none: no explicit pattern matched | (none) |
| fptokens | failed | none: no explicit pattern matched | filename = <[AttributeError("'Path' object has no attribute 'abspath'") raised in repr()] Filename object at 0x7d841dae0510> |
| furnish | failed | none: no explicit pattern matched | E   ModuleNotFoundError: No module named 'typing.io'; 'typing' is not a package |
| GC-Flask-FileUpload | failed | none: no explicit pattern matched | FAILED test/test_permission.py::TestPermissions::test_permissions - Exception... |
| geolang | failed | none: no explicit pattern matched | /work/src/geolang-0.2.2/geolang/__init__.py:191: SyntaxWarning: invalid escape sequence '\j' |
| geoprobe | blocked | none: no explicit pattern matched | E       AttributeError: 'TestBasic' object has no attribute 'empty' |
| get-user-headers | alive (matches era) | none: no explicit pattern matched | no matching rule for remaining error: FAILED test_get_user_headers.py::UserHeaderGetterTests1::test_normalize_header_names_turkish |
| getuipy | blocked | applied rule: conflicting rules (MR-2026-010-missing-dependency -> test, MR-2026-005-collections-abc -> stdlib) | E   ModuleNotFoundError: No module named 'six' |
| ghscard | failed | none: no explicit pattern matched | FAILED test/test_detector.py::Test_GithubIdDetector_id::test_normal[thombashi-thombashi] |
| grades-report | alive (matches era) | none: no explicit pattern matched | FAILED tests/unit/grades_report/test_parsing.py::test_parse_file - FileNotFou... |
| grimoire | blocked | none: no explicit pattern matched | E    AttributeError: 'FeatureTable' object has no attribute 'nt_compare' |
| halp-mosure | alive (matches era) | none: no explicit pattern matched | FAILED tests/test_directed_hypergraph.py::test_get_induced_subhypergraph - Fi... |
| hash-things | failed | none: no explicit pattern matched | (none) |
| hg-delivery | alive (matches era) | none: no explicit pattern matched | FAILED hg_delivery/tests/test_project.py::TestProject::test_add_project - Ass... |
| hippo2client | alive (matches era) | none: no explicit pattern matched | except (ImportError, KeyError) as e: |
| honesty | failed | none: no explicit pattern matched | ERROR: test_cache_defaults (honesty.tests.cache.CacheTest.test_cache_defaults) |
| horkos | alive (matches era) | none: no explicit pattern matched | raise ValueError(msg) |
| how-about-no | failed | none: no explicit pattern matched | AttributeError: 'build_ext' object has no attribute 'cython_sources' |
| html2ans | failed | none: no explicit pattern matched | Building lxml version 4.9.4. |
| humannotator | failed | none: no explicit pattern matched | E       AttributeError: 'DataFrame' object has no attribute 'append' |
| hyperdict | failed | none: no explicit pattern matched | except ImportError: |
| ihsan | failed | none: no explicit pattern matched | Traceback (most recent call last): |
| import-order | failed | none: no explicit pattern matched | (none) |
| infertrade | failed | none: no explicit pattern matched | ERROR: Package 'infertrade' requires a different Python: 3.13.18 not in '<3.10.0,>=3.7.0' |
| infracheck | failed | none: no explicit pattern matched | ImportError: Tornado requires an up-to-date SSL module. This means Python 2.7.9+ or 3.4+ (although some distributions have backported the necessary changes to older versions). |
| intelhex | failed | text pattern: conflicting patterns: toolchain: setuptools/pip/build-backend pattern; third-party: missing third-party module setuptools | + ModuleNotFoundError: No module named 'setuptools' |
| inxs | failed | none: no explicit pattern matched | ImportError: Failed to import test module: inxs |
| iploka-python | alive (matches era) | none: no explicit pattern matched | :raises: ValueError if configuration data is invalid. |
| iportal | failed | none: no explicit pattern matched | FAILED tests/test_iportal.py::test_command_line_interface - assert 2 == 0 |
| jgt-common | failed | none: no explicit pattern matched | ImportError: Failed to import test module: jgt_common |
| jicparameters | failed | none: no explicit pattern matched | no matching rule for remaining error: ERROR: test_from_file (tests.tests.FunctionalTests.test_from_file) |
| jpy-video | failed | none: no explicit pattern matched | ImportError: Failed to import test module: jpy_video |
| jsoncsv | alive (matches era) | none: no explicit pattern matched | FAILED tests/test_jsoncsv.py::Testjsoncsv::test_jsoncsv_expand - assert 2 == 0 |
| jsontyping | failed | none: no explicit pattern matched | >       raise ValueError('Unable to convert value to JSON data structure: {!r}'.format(value)) |
| jwkaas | failed | none: no explicit pattern matched | FileNotFoundError: [Errno 2] No such file or directory: 'requirements.txt' |
| keras-crf | failed | none: no explicit pattern matched | ERROR: No matching distribution found for tensorflow-addons |
| kmor | failed | none: no explicit pattern matched | raise ValueError('boolean array argument obj to delete ' |
| konf | failed | none: no explicit pattern matched | AttributeError: 'KonfigTestCase' object has no attribute 'assertEquals'. Did you mean: 'assertEqual'? |
| konfik | failed | none: no explicit pattern matched | AttributeError: 'build_ext' object has no attribute 'cython_sources' |
| krakenexapi | alive (matches era) | none: no explicit pattern matched | FAILED tests/test_krakenexapi_api_basic.py::test_api_assumed_responses - Runt... |
| kwargshelper | failed | none: no explicit pattern matched | no matching rule for remaining error: FAILED tests/test_dec_AcceptedTypes.py::TestAcceptedTypesDecorators::test_accepted_all_args |
| laforge | failed | none: no explicit pattern matched | no matching rule; no error line found (see error_tail) |
| lager-cantools | failed | none: no explicit pattern matched | no matching rule for remaining error: FAILED tests/test_tester.py::CanToolsTesterTest::test_bad_message_name - Type... |
| lamp-core | failed | none: no explicit pattern matched | ImportError: Failed to import test module: LAMP |
| lazy-rpc | failed | none: no explicit pattern matched | ImportError: Failed to import test module: lazy_rpc.backend |
| learning-curves | failed | none: no explicit pattern matched | The 'sklearn' PyPI package is deprecated, use 'scikit-learn' |
| lemaster | failed | none: no explicit pattern matched | ImportError: Failed to import test module: tests |
| lemmy | failed | none: no explicit pattern matched | ImportError: Failed to import test module: lemmy.pipe |
| leopy-stat | failed | none: no explicit pattern matched | # the AttributeError |
| ljson | alive (matches era) | none: no explicit pattern matched | ERROR test/test_ljson_disk.py::test_speedup_delete |
| LogReporter | blocked | none: no explicit pattern matched | E     AttributeError: 'TestReporterLogHandler' object has no attribute 'assertEquals'. Did you mean: 'assertEqual'? |
| lz-validation | failed | none: no explicit pattern matched | FAILED tests/test_lz_validation.py::test_command_line_interface - assert 2 == 0 |
| makepw | failed | none: no explicit pattern matched | FAILED makepw_test.py::test_help - assert None |
| mangaki-zero | failed | none: no explicit pattern matched | + /usr/local/bin/python3.13 /tmp/pip-install-oood8nv2/numpy_e571f8d7bf6d418783651ceebab3a5df/vendored-meson/meson/meson.py setup /tmp/pip-install-oood8nv2/numpy_e571f8d7bf6d418783651ceebab3a5df /tmp/pip-install-oood8nv2/numpy_e571f8d7bf6d418783651ceebab3a5df/.mesonpy-k6loytxs -Dbuildtype=release -Db |
| marshmallow-muffin | failed | none: no explicit pattern matched | ImportError: Failed to import test module: marshmallow_muffin |
| marshmallow-muffin-sqlalchemy | failed | none: no explicit pattern matched | ImportError: Failed to import test module: marshmallow_sqlalchemy |
| mass-ts | failed | none: no explicit pattern matched | # the AttributeError |
| mat-server | failed | none: no explicit pattern matched | ERROR: No matching distribution found for uvicorn==0.12.2 |
| materialize-threats | failed | none: no explicit pattern matched | E       AttributeError: 'xml.etree.ElementTree.Element' object has no attribute 'getchildren' |
| maya-cmds-help | blocked | none: no explicit pattern matched | E       AttributeError: 'TestScrape' object has no attribute 'assertEquals'. Did you mean: 'assertEqual'? |
| meracan-s3netcdf | failed | none: no explicit pattern matched | # the AttributeError |
| metricx | failed | none: no explicit pattern matched | raise AttributeError(f"unexpected attribute {name!r} to {self.__class__.__name__}") |
| mihkelBayesian | failed | none: no explicit pattern matched | The 'sklearn' PyPI package is deprecated, use 'scikit-learn' |
| mkdocs-pom-parser-plugin | failed | none: no explicit pattern matched | raise ValueError("illegal environment variable name") |
| mlmt | failed | none: no explicit pattern matched | + /usr/local/bin/python3.13 /tmp/pip-install-czvlufem/numpy_65206f69a7fb4833afdae84078552f7d/vendored-meson/meson/meson.py setup /tmp/pip-install-czvlufem/numpy_65206f69a7fb4833afdae84078552f7d /tmp/pip-install-czvlufem/numpy_65206f69a7fb4833afdae84078552f7d/.mesonpy-p4zwf8h2 -Dbuildtype=release -Db |
| mockupdb | blocked | none: no explicit pattern matched | E       AttributeError: module 'pymongo.message' has no attribute 'query' |
| moco-explorer | blocked | none: no explicit pattern matched | E       AttributeError: 'TestCliConfig' object has no attribute 'runner' |
| modulereport | alive (matches era) | none: no explicit pattern matched | with self.assertRaises(AttributeError): |
| molten | failed | none: no explicit pattern matched | ImportError: Failed to import test module: molten.openapi |
| mongoodm | alive (matches era) | none: no explicit pattern matched | FAILED tests/document_test.py::TestDocument::test_dictionary_functionality - ... |
| mrktmix | blocked | none: no explicit pattern matched | E   AttributeError: 'DataFrame' object has no attribute 'append' |
| mson | failed | none: no explicit pattern matched | no matching rule for remaining error: ERROR: Failed building wheel for pendulum |
| mundi | failed | none: no explicit pattern matched | /tmp/pip-build-env-mldaffod/overlay/lib/python3.13/site-packages/flit/buildapi.py:2: UserWarning: A package has specified `build-backend = "flit.buildapi"` and is being built with Flit >= 3.10. This is likely to break in a future version. Please change the backend to flit_core.buildapi, and/or speci |
| nanoemoji-yisi | failed | none: no explicit pattern matched | raise ValueError("illegal environment variable name") |
| nanonispy | failed | none: no explicit pattern matched | # the AttributeError |
| napari-compressed-labels-io | failed | none: no explicit pattern matched | FAILED napari_compressed_labels_io/_tests/test_reader.py::test_get_zarr_labels_successful |
| newtonprop | blocked | text pattern: conflicting patterns: toolchain: setuptools/pip/build-backend pattern; third-party: missing third-party module pkg_resources | E   ModuleNotFoundError: No module named 'pkg_resources' |
| nexradutils | failed | none: no explicit pattern matched | except ValueError as err: |
| nextbike-api | failed | none: no explicit pattern matched | ImportError: Failed to import test module: nextbike_api |
| nickw-flask-utils | failed | none: no explicit pattern matched | ImportError: Failed to import test module: flask_utils.celery |
| nodev.specs | failed | none: no explicit pattern matched | no matching rule; no error line found (see error_tail) |
| notions | failed | none: no explicit pattern matched | AttributeError: 'build_ext' object has no attribute 'cython_sources' |
| nwpc-workflow-model | failed | none: no explicit pattern matched | FAILED tests/sms/test_sms_node.py::TestSmsNode::test_show_normal_suite_cdp_output |
| ObservableList | failed | none: no explicit pattern matched | (none) |
| olinkform | failed | none: no explicit pattern matched | By default, if a dependency is missing an ImportError with a nice |
| oneNeuron-pkg-c17hawke | failed | none: no explicit pattern matched | no matching rule for remaining error: ERROR: No matching distribution found for numpy==1.21.4 |
| openstf-dbc | failed | none: no explicit pattern matched | FileNotFoundError: [Errno 2] No such file or directory: '/work/src/openstf_dbc-2.2.0/requirements.txt' |
| ortografix | failed | none: no explicit pattern matched | ERROR: No matching distribution found for torch==1.5.0 |
| oscpy | blocked | none: no explicit pattern matched | raise ValueError("some bad value") |
| ospd | failed | none: no explicit pattern matched | Building lxml version 4.9.4. |
| package-manifest | failed | none: no explicit pattern matched | FAILED tests/ci/unit_tests/schema/test_manifest.py::TestFile::test_asynchronous |
| packerlicious | failed | none: no explicit pattern matched | (none) |
| pandas-lookup | failed | none: no explicit pattern matched | ImportError: Failed to import test module: pandaslookup |
| pandas-validation | blocked | none: no explicit pattern matched | E   ModuleNotFoundError: No module named 'pandas.util.testing' |
| pandas-visual-analysis | failed | none: no explicit pattern matched | self = <[AttributeError("'FigureWidget' object has no attribute '_data'") raised in repr()] FigureWidget object at 0x78e4a10056a0> |
| passwd | failed | none: no explicit pattern matched | ImportError: Failed to import test module: passwd |
| penchmark | failed | none: no explicit pattern matched | FAILED penchmark/tests/test_name_generator.py::test_name_generator - Assertio... |
| photovoltaic-modeling-python | failed | none: no explicit pattern matched | FAILED tests/photovoltaic_modeling/parameter/test_parameter_extraction.py::TestParameterExtraction::test_extract_series_resistance_parallel_resistance_and_diode_quality_factor_with_specified_number_of_iterations |
| piflib | failed | none: no explicit pattern matched | ImportError: Failed to import test module: piflib |
| pipmap | failed | none: no explicit pattern matched | ImportError: Failed to import test module: pipmap |
| plably | failed | none: no explicit pattern matched | ValueError: Invalid property specified for object of type plotly.graph_objs.layout.XAxis: 'titlefont' |
| playmafia | alive (matches era) | none: no explicit pattern matched | FAILED tests/test_sandbox.py::TestSandbox::test_positive - playmafia.sandbox.... |
| podenco | failed | none: no explicit pattern matched | FAILED tests/test_podenco.py::Testpodenco::test_command_line_interface - asse... |
| powersddp | failed | none: no explicit pattern matched | AttributeError: 'build_ext' object has no attribute 'cython_sources' |
| profig | alive (matches era) | none: no explicit pattern matched | FAIL: test_get_source (tests.TestMisc.test_get_source) |
| prybar | failed | none: no explicit pattern matched | /tmp/pip-build-env-nbtkpz0y/overlay/lib/python3.13/site-packages/flit/buildapi.py:2: UserWarning: A package has specified `build-backend = "flit.buildapi"` and is being built with Flit >= 3.10. This is likely to break in a future version. Please change the backend to flit_core.buildapi, and/or speci |
| pubmed-lookup | alive (matches era) | none: no explicit pattern matched | FAILED pubmed_lookup/test_pubmed_lookup.py::TestConsole::test_pubmed_citation_m |
| pubtator-loader | failed | none: no explicit pattern matched | Cython.Compiler.Errors.CompileError: blis/py.pyx |
| purevpn-event-bus | failed | none: no explicit pattern matched | ImportError: Failed to import test module: purevpn_event_bus |
| py-bus | failed | none: no explicit pattern matched | ERROR: Package 'py-bus' requires a different Python: 3.13.18 not in '<3.9,>=3.6.2' |
| py-mdb | failed | none: no explicit pattern matched | ERROR: Package 'py-mdb' requires a different Python: 3.13.18 not in '<3.10.0,>=3.6.0' |
| py-vkontakte | alive (matches era) | none: no explicit pattern matched | ERROR tests/test_fetch.py::test_url_open |
| py2k | failed | none: no explicit pattern matched | (none) |
| PyForecastTools | failed | none: no explicit pattern matched | # the AttributeError |
| pyinsights | failed | none: no explicit pattern matched | AttributeError: 'build_ext' object has no attribute 'cython_sources' |
| pyJaya | blocked | none: no explicit pattern matched | E       AttributeError: 'TestUnconstrainedJayaClasicInSphere' object has no attribute 'population' |
| pylandsat | failed | none: no explicit pattern matched | ImportError: Failed to import test module: pylandsat |
| pylazybam | blocked | text pattern: conflicting patterns: toolchain: setuptools/pip/build-backend pattern; third-party: missing third-party module pkg_resources | E   ModuleNotFoundError: No module named 'pkg_resources' |
| pylint-strict-informational | failed | none: no explicit pattern matched | no matching rule for remaining error: FAILED tests/test_plugin.py::test_useless_suppression - assert 0 |
| pymalleablec2 | failed | none: no explicit pattern matched | ImportError: Failed to import test module: malleablec2 |
| pymarket | failed | none: no explicit pattern matched | E               ValueError: assignment destination is read-only |
| pymipago | alive (matches era) | none: no explicit pattern matched | except LocationValueError as e: |
| pymotyc | failed | none: no explicit pattern matched | ImportError: Failed to import test module: pymotyc |
| pymysensorsrma | failed | none: no explicit pattern matched | ImportError: Failed to import test module: mysensors |
| pyplus | blocked | none: no explicit pattern matched | E   AttributeError: type object 'LazyPosixPath' has no attribute '_from_parts' |
| PyQL | failed | none: no explicit pattern matched | FAILED tests/test_schema/test_schema.py::test_simple_query_with_mandatory_argument |
| pyrializer | alive (matches era) | none: no explicit pattern matched | no matching rule for remaining error: ERROR tests/pyrializer/decode_test.py::test_decode_custom_type_with_null_context |
| pysigep | alive (matches era) | none: no explicit pattern matched | FAILED tests/test_client.py::TestSOAPClient::test_set_ambiente - requests.exc... |
| pySmartDL | failed | none: no explicit pattern matched | >       raise AttributeError(f"module {__name__!r} has no attribute {name!r}") |
| pysqlformatter | failed | none: no explicit pattern matched | FAILED pysqlformatter/tests/pysqlformatter_test.py::Test::test_script_with_complex_query_as_variable1 |
| pytest-ast-back-to-python | blocked | none: no explicit pattern matched | INTERNALERROR> AttributeError: 'Config' object has no attribute '_cleanup'. Did you mean: 'add_cleanup'? |
| pytest-browserstack-local | failed | none: no explicit pattern matched | no matching rule; no error line found (see error_tail) |
| pytest-logfest | failed | none: no explicit pattern matched | no matching rule for remaining error: FAILED tests/test_flush_log.py::test_logging_full_session_fixture - Assertion... |
| pytest-random-num | blocked | none: no explicit pattern matched | E       AttributeError: module 'py' has no attribute 'code' |
| pytest_browserstack | failed | none: no explicit pattern matched | E       AttributeError: 'Function' object has no attribute 'get_marker'. Did you mean: 'add_marker'? |
| python-by-contract-corpus | failed | none: no explicit pattern matched | E   AttributeError: module 'hypothesis.internal.reflection' has no attribute 'extract_lambda_source' |
| python-contracts | failed | none: no explicit pattern matched | FAILED tests/test_contracts.py::TestInputContract::test_wrap_decorated_func |
| python-dynamodb-lock | blocked | none: no explicit pattern matched | E       AttributeError: 'Thread' object has no attribute 'isAlive'. Did you mean: 'is_alive'? |
| python-dynamodb-lock-whatnick | blocked | none: no explicit pattern matched | E       AttributeError: 'Thread' object has no attribute 'isAlive'. Did you mean: 'is_alive'? |
| python-env-loader | failed | none: no explicit pattern matched | no matching rule; no error line found (see error_tail) |
| python-otrs | failed | none: no explicit pattern matched | AttributeError: 'xml.etree.ElementTree.Element' object has no attribute 'getchildren' |
| pythonguts | failed | none: no explicit pattern matched | raise ValueError("illegal environment variable name") |
| qctrl-cirq | failed | none: no explicit pattern matched | Traceback (most recent call last): |
| qhdl | blocked | text pattern: conflicting patterns: toolchain: setuptools/pip/build-backend pattern; third-party: missing third-party module pkg_resources | E   ModuleNotFoundError: No module named 'pkg_resources' |
| radio-dreams | failed | none: no explicit pattern matched | ERROR: Package 'radio-dreams' requires a different Python: 3.13.18 not in '<3.10,>=3.7' |
| randomcsv | failed | none: no explicit pattern matched | raise AttributeError(f"module {__name__!r} has no attribute {attr!r}") |
| razemax | alive (matches era) | none: no explicit pattern matched | FAILED tests/integration/sqs_consumer_tests.py::test_integration_sqs - KeyErr... |
| receipt-parser-core | failed | none: no explicit pattern matched | no matching rule for remaining error: ERROR: Package 'receipt-parser-core' requires a different Python: 3.13.18 not in '<3.8,>=3.7' |
| reflectivipy | alive (matches era) | none: no explicit pattern matched | FAILED tests/test_ReflectiveMethod.py::test_original_ast_preservation - TypeE... |
| roam | failed | none: no explicit pattern matched | /tmp/pip-build-env-dsjp6vf5/overlay/lib/python3.13/site-packages/flit/buildapi.py:2: UserWarning: A package has specified `build-backend = "flit.buildapi"` and is being built with Flit >= 3.10. This is likely to break in a future version. Please change the backend to flit_core.buildapi, and/or speci |
| rpc4django | failed | none: no explicit pattern matched | ImportError: Failed to import test module: example.testapp |
| rtl | failed | none: no explicit pattern matched | FAILED rtl/tests/test_pprint.py::TestPrettyPrint::test_pretty_printer - Asser... |
| rvg | failed | none: no explicit pattern matched | raise ValueError("illegal environment variable name") |
| sachima | failed | none: no explicit pattern matched | ImportError: Failed to import test module: sachima |
| Sanic-HTTPAuth | failed | none: no explicit pattern matched | error: failed-wheel-build-for-install |
| scm-source | failed | none: no explicit pattern matched | FAILED tests/test_cli.py::test_directory_does_not_exist - assert 'Path "does-... |
| seaborn-meta | failed | none: no explicit pattern matched | FAILED test/test_calling_function.py::TestCallingFunction::test_function_doc |
| sentry-flake8 | failed | none: no explicit pattern matched | Traceback (most recent call last): |
| serialization | alive (matches era) | none: no explicit pattern matched | FAILED tests/test_json.py::TestJSONConverters::test_unserialization - Runtime... |
| singlepy | failed | none: no explicit pattern matched | FAILED tests/test_weaksingleton.py::TestWeakSingleton::test_custom_singleton_key |
| sinterp | failed | none: no explicit pattern matched | raise AttributeError(name) |
| sivtools | failed | none: no explicit pattern matched | no matching rule; no error line found (see error_tail) |
| sklearn-lvq | blocked | none: no explicit pattern matched | E   ModuleNotFoundError: No module named 'sklearn.utils.testing' |
| snips-nlu-metrics | failed | none: no explicit pattern matched | + /usr/local/bin/python3.13 /tmp/pip-install-hjpepy31/numpy_f1ff6043fc2c4154a719240544fb6a95/vendored-meson/meson/meson.py setup /tmp/pip-install-hjpepy31/numpy_f1ff6043fc2c4154a719240544fb6a95 /tmp/pip-install-hjpepy31/numpy_f1ff6043fc2c4154a719240544fb6a95/.mesonpy-f87yx6xt -Dbuildtype=release -Db |
| sourpuss | failed | none: no explicit pattern matched | except AttributeError: |
| specc | failed | none: no explicit pattern matched | E       AttributeError: module 'scipy.integrate' has no attribute 'cumtrapz' |
| spiral-matrix | failed | none: no explicit pattern matched | with self.assertRaises(AttributeError): |
| sprite-hoai-thu | failed | none: no explicit pattern matched | no matching rule; no error line found (see error_tail) |
| sqlalchemy-multidb | failed | none: no explicit pattern matched | ImportError: Failed to import test module: sqlalchemy_multidb |
| stac_vrt | failed | none: no explicit pattern matched | E   ImportError: libexpat.so.1: cannot open shared object file: No such file or directory |
| starboost | failed | none: no explicit pattern matched | raise AttributeError(f"module {__name__!r} has no attribute {attr!r}") |
| stat-arb-tools | failed | none: no explicit pattern matched | ImportError: Failed to import test module: stat_arb_tools |
| stompest | alive (matches era) | none: no explicit pattern matched | FAILED stompest/tests/sync_client_integration_test.py::SimpleStompIntegrationTest::test_1_integration |
| submanager | failed | none: no explicit pattern matched | raise ValueError("illegal environment variable name") |
| svim | alive (matches era) | none: no explicit pattern matched | FAILED src/tests/test_satag.py::TestSAExtraction::test_fetch - FileNotFoundEr... |
| symigrate | failed | none: no explicit pattern matched | FAILED test/symigrate/commandline_parser_creator_test.py::CommandlineParserCreatorTestCase::test_help_output |
| syslog2irc | failed | text pattern: conflicting patterns: toolchain: setuptools/pip/build-backend pattern; third-party: missing third-party module setuptools_rust | ModuleNotFoundError: No module named 'setuptools_rust' |
| tapioca-twitter | failed | none: no explicit pattern matched | ImportError: Failed to import test module: tapioca_twitter |
| tartan | failed | none: no explicit pattern matched | Traceback (most recent call last): |
| tartiflette-starlette | failed | none: no explicit pattern matched | ImportError: Failed to import test module: tartiflette_starlette |
| tdcsm | failed | none: no explicit pattern matched | The 'sklearn' PyPI package is deprecated, use 'scikit-learn' |
| TeleDoge | failed | none: no explicit pattern matched | ImportError: Failed to import test module: telethon |
| tensorflow-modules | failed | none: no explicit pattern matched | ERROR: No matching distribution found for tensorflow==2.4.1 |
| text2math | failed | none: no explicit pattern matched | ERROR tests/test_raw2text.py - Failed: tests/test_raw2text.py::test__clean_un... |
| thenewboston | failed | none: no explicit pattern matched | (none) |
| thirdparty-builder-assist | alive (matches era) | none: no explicit pattern matched | no matching rule for remaining error: FAILED src/thirdparty/builder/assist/tests/test_assist.py::test_events_with_file_open_write_close |
| threadswitch | failed | none: no explicit pattern matched | FAILED test/test_threadswitch.py::TestPersistentContext::test_asyncio - Faile... |
| timekeep | failed | none: no explicit pattern matched | The 'sklearn' PyPI package is deprecated, use 'scikit-learn' |
| timetools | failed | none: no explicit pattern matched | ImportError: Failed to import test module: timetools |
| tm-analyzer | alive (matches era) | none: no explicit pattern matched | FAILED utils/JVMUtils_test.py::Test::test_convertClassDesc - TypeError: conve... |
| tokko-rpc | failed | none: no explicit pattern matched | ImportError: Failed to import test module: tokko_rpc.tests |
| tornado-redis-yield | failed | none: no explicit pattern matched | ImportError: Tornado requires an up-to-date SSL module. This means Python 2.7.9+ or 3.4+ (although some distributions have backported the necessary changes to older versions). |
| tox-report | failed | none: no explicit pattern matched | E   ImportError: cannot import name 'hookimpl' from 'tox' (/tmp/.local/lib/python3.13/site-packages/tox/__init__.py) |
| tprojection | failed | none: no explicit pattern matched | E       AttributeError: 'DataFrame' object has no attribute 'append' |
| tracardi-regex-validator | failed | none: no explicit pattern matched | E   ModuleNotFoundError: No module named 'typing.re'; 'typing' is not a package |
| transquest | failed | none: no explicit pattern matched | ImportError: Failed to import test module: transquest.algo.sentence_level.siamesetransquest |
| tri.declarative | failed | none: no explicit pattern matched | (none) |
| trivial-tools | alive (matches era) | none: no explicit pattern matched | FAILED trivial_tools/tests/datetime_tools/test_text.py::test_timestamp_to_str |
| tsnmf | failed | none: no explicit pattern matched | The 'sklearn' PyPI package is deprecated, use 'scikit-learn' |
| typedparse | alive (matches era) | none: no explicit pattern matched | no matching rule for remaining error: FAILED tests/test_argparse.py::TestArgParse::test_subparsers_with_no_args - S... |
| umwelt | failed | none: no explicit pattern matched | ImportError: Failed to import test module: umwelt |
| unasync-cli | failed | matcher: conflicting rules (MR-2026-009-distutils-setup -> stdlib, MR-2026-010-missing-dependency -> test) | E   ModuleNotFoundError: No module named 'distutils' |
| vania | failed | none: no explicit pattern matched | E       AttributeError: module 'pulp.pulp' has no attribute 'LpMinimize' |
| vcftoolbox | failed | none: no explicit pattern matched | no matching rule; no error line found (see error_tail) |
| vctube | failed | none: no explicit pattern matched | no matching rule for remaining error: ERROR: Package 'vctube' requires a different Python: 3.13.18 not in '==3.6' |
| verminator | failed | none: no explicit pattern matched | FAILED tests/test_versioned_instance.py::VersionedInstanceCase::test_official |
| versionalchemy | blocked | none: no explicit pattern matched | E       AttributeError: 'Engine' object has no attribute 'execute' |
| Vocabulary | failed | none: no explicit pattern matched | ImportError: Failed to import test module: tests.tests |
| Voicent-Python | failed | none: no explicit pattern matched | Traceback (most recent call last): |
| vox-kafka | failed | none: no explicit pattern matched | ImportError: Failed to import test module: vox_kafka.tests |
| weibo-preprocess-toolkit | failed | none: no explicit pattern matched | ImportError: Failed to import test module: weibo_preprocess_toolkit |
| wijisqs | failed | none: no explicit pattern matched | ImportError: Failed to import test module: wijisqs |
| wsgi_listener | failed | none: no explicit pattern matched | /tmp/pip-build-env-mg2w_nbp/overlay/lib/python3.13/site-packages/flit/buildapi.py:2: UserWarning: A package has specified `build-backend = "flit.buildapi"` and is being built with Flit >= 3.10. This is likely to break in a future version. Please change the backend to flit_core.buildapi, and/or speci |
| xrdtools | failed | none: no explicit pattern matched | E       ValueError: operands could not be broadcast together with shapes (75,) (0,) |
| yact | failed | none: no explicit pattern matched | FAILED tests/test_yact.py::test_yact::test_unsafe_load - yact.config.InvalidC... |
| yaxit | failed | none: no explicit pattern matched | + /usr/local/bin/python3.13 /tmp/pip-install-k9y_z8y5/numpy_4f7d3947fc584776922ede6ee1297d9e/vendored-meson/meson/meson.py setup /tmp/pip-install-k9y_z8y5/numpy_4f7d3947fc584776922ede6ee1297d9e /tmp/pip-install-k9y_z8y5/numpy_4f7d3947fc584776922ede6ee1297d9e/.mesonpy-zf5hq3lr -Dbuildtype=release -Db |
| yoconfigurator | alive (matches era) | none: no explicit pattern matched | FAILED yoconfigurator/tests/test_configurator.py::TestConfigurator::test_creates_a_config_json |
| zepusu | failed | none: no explicit pattern matched | ImportError: Failed to import test module: zepusu |
| zeusai-py | failed | none: no explicit pattern matched | ImportError: Failed to import test module: zeusai_py.plugin |
| zlibtui | alive (matches era) | none: no explicit pattern matched | FAILED tests/test_search.py::test_getResults - assert 0 == 50 |
| zuora-aqua-client-cli | failed | none: no explicit pattern matched | raise AttributeError(name) |
