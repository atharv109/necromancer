# Re-run under t001 modernizer + r006 shim (task list probe/rerun-t13-list.txt)

| package | verdict | rules applied | transforms applied | tests passed before -> after |
|---|---|---|---|---|
| Flask-Cache | blocked | - | - | 0 -> 0 |
| aiosocks | blocked | - | - | 0 -> 0 |
| airwaveapiclient | blocked | - | - | 0 -> 0 |
| akamai-edgeauth | blocked | - | - | 0 -> 0 |
| captcha-solver | blocked | - | - | 0 -> 0 |
| django-rest-auth | blocked | - | - | 0 -> 0 |
| djangorestframework-bulk | blocked | - | - | 0 -> 0 |
| flask-basicauth | blocked | - | - | 0 -> 0 |
| pylint-flask | blocked | - | - | 0 -> 0 |
| python-arptable | blocked | - | - | 0 -> 0 |
| sops | blocked | - | - | 0 -> 0 |
| street-address | blocked | - | - | 0 -> 0 |
| talon | blocked | - | - | 0 -> 0 |
| unittest2 | blocked | MR-2026-003-pep440-version, MR-2026-005-collections-abc | - | 0 -> 0 |
| metaphone | blocked | - | - | 7 -> 7 |
| phonetics | revived (tests modernized) | - | alias_rename, two_to_three | 1 -> 19 |
| htmlmin | failed | MR-2026-006-pep594-modules | - | 0 -> 0 |
| connexion-plus | failed | - | - | 0 -> 0 |
| japaneseverbconjugator | failed | - | - | 0 -> 0 |
| httplib2shim | failed | MR-2026-005-collections-abc | - | 30 -> 43 |
| nose-parameterized | failed | MR-2026-002-open-u-mode | - | 0 -> 0 |
| money | failed | MR-2026-009-distutils-setup | - | 0 -> 0 |
