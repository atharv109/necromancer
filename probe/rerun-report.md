# Broken-on-3.13 re-run report

## Tiers before vs after

| tier | before | after |
|---|---|---|
| alive (matches era) | 30 | 31 |
| already_works | 0 | 7 |
| blocked | 30 | 30 |
| failed | 205 | 219 |
| failed: breaks on 3.13 before behavior-match (install/import) | 32 | 0 |
| restored to era | 3 | 4 |
| revived | 4 | 13 |
| revived (tests modernized) | 8 | 8 |

## Moved

| name | before -> after | rules applied | source note |
|---|---|---|---|
| aiohttp_cas | failed: breaks on 3.13 before behavior-match (install/import) -> failed | - | https://files.pythonhosted.org/packages/56/a9/4ba0c7d39626123a8978572511149579ad7d225ac54af5cd0c3cb0fa22bb/aiohttp_cas-0.2.3.tar.gz |
| alpha-shifter-cypher | failed: breaks on 3.13 before behavior-match (install/import) -> failed | - | https://files.pythonhosted.org/packages/5f/29/2c41065c16a553e28ae955182051fdc8b0fa5d6f50f75e9cee09666dda27/alpha-shifter-cypher-0.2.0.tar.gz |
| autmux | failed: breaks on 3.13 before behavior-match (install/import) -> failed | - | https://files.pythonhosted.org/packages/55/f8/35a955d70b7dd2a9c9a338c480b1dece2c4967f8414ee16c93c32cf4c178/autmux-0.1.0.tar.gz |
| azure-synapse-spark | failed: breaks on 3.13 before behavior-match (install/import) -> failed | - | https://files.pythonhosted.org/packages/bd/59/2b505c6465b05065760cc3af8905835680ef63164d9739311c275be339d4/azure-synapse-spark-0.7.0.zip |
| bhagavad-gita-api | failed: breaks on 3.13 before behavior-match (install/import) -> failed | - | https://files.pythonhosted.org/packages/ac/61/7b953194ec9e5b0fc507f84caa63a2f7695273c03b56b5c38210e8b6e89e/bhagavad-gita-api-2.0.2.tar.gz |
| clicktypes | failed -> already_works | - | https://github.com/python-modules/clicktypes.git @ v0.0.7 |
| Clor | failed: breaks on 3.13 before behavior-match (install/import) -> already_works | - | https://files.pythonhosted.org/packages/f7/02/d9c4e744d7bfe331b7b76ca455753330618ff4ae1670a408a2df8e99480e/Clor-0.4.0.tar.gz |
| cloudsearch | failed: breaks on 3.13 before behavior-match (install/import) -> failed | - | https://files.pythonhosted.org/packages/8b/6a/984de2731c5bf12ac0824d99588408226e3a7a97c02e38ca1688023f5de9/cloudsearch-0.0.12.tar.gz |
| data-engineering-extract-metadata | failed: breaks on 3.13 before behavior-match (install/import) -> failed | - | https://files.pythonhosted.org/packages/2a/ff/c6520ce94dd8378a31ba54e40414ce87253dddac29d6300e4e85a35b4ab3/data_engineering_extract_metadata-2.0.0.tar.gz |
| deetly | failed: breaks on 3.13 before behavior-match (install/import) -> failed | - | https://files.pythonhosted.org/packages/88/0b/b522e091ce6b2b93408decfe199a9fb4e91196c13fef0021eec156f854dc/deetly-0.0.27.tar.gz |
| ELSPy | failed -> already_works | - | https://github.com/ruuti/ELSPy.git @ 0.1.1 |
| Flask-Seeder | failed -> revived | MR-2026-011-pkg-resources | https://files.pythonhosted.org/packages/1b/cf/d6167af60d6222d2898dca238a787ce47ce22a8afce41e5f1cf1023a31c3/Flask-Seeder-1.2.0.tar.gz |
| ihsan | failed: breaks on 3.13 before behavior-match (install/import) -> failed | - | https://files.pythonhosted.org/packages/35/30/d6ea492185d7a68f39a2afd63efd0ec6752bb75b2e61e432f26ab8435567/ihsan-0.0.4.tar.gz |
| jgt-common | failed: breaks on 3.13 before behavior-match (install/import) -> failed | - | https://files.pythonhosted.org/packages/be/bf/3e324d91b0c6e91ed22dd6ca3975f9488a532f122da136c7629eea2c5fcd/jgt_common-1.1.1.tar.gz |
| jinja24doc | failed: breaks on 3.13 before behavior-match (install/import) -> failed | - | https://files.pythonhosted.org/packages/f1/2f/1b5b2b3a38d18264fdaa1b2fdf32acee291766b60533ec0664273d2de518/jinja24doc-1.3.4.tar.gz |
| jinjalint | failed -> revived | MR-2026-012-configparser, MR-2026-005-collections-abc | https://files.pythonhosted.org/packages/30/f0/49ad922d23b39e52fcf22038371cb22672d676825e2fad5cb2f764376d4e/jinjalint-0.5.tar.gz |
| jpy-video | failed: breaks on 3.13 before behavior-match (install/import) -> failed | - | https://files.pythonhosted.org/packages/89/16/90e09db7652b4e3f81a3a92f80ffa6a08af6957c489aa4437d63824d9d08/jpy_video-0.4.0.dev1.tar.gz |
| jupyterhub-share-link | failed -> revived | MR-2026-012-configparser | https://files.pythonhosted.org/packages/b9/96/16a51e9b9ab33349d9d74ead47443995af5d22060b83b715ae847487e503/jupyterhub-share-link-0.1.1.tar.gz |
| keyedlist | failed -> revived | MR-2026-012-configparser | https://files.pythonhosted.org/packages/a6/21/8ae92abd85164594636282268316ef1315b92088419db0f134b2b98164a5/keyedlist-0.1.tar.gz |
| kpytrends | failed -> alive (matches era) | - | https://files.pythonhosted.org/packages/08/5d/0aee4667d4b7b2017b96e05b6cdf2c3985070999750b5e88d3f36b70639a/kpytrends-4.7.4.tar.gz |
| ladon | failed: breaks on 3.13 before behavior-match (install/import) -> failed | MR-2026-001-imp-to-importlib | https://files.pythonhosted.org/packages/3b/6c/f41636462d8adf180dc679d62091d848084c297e8eb64c73d1aebab28ae8/ladon-1.0.7.tar.gz |
| laforge | failed: breaks on 3.13 before behavior-match (install/import) -> failed | - | https://files.pythonhosted.org/packages/11/0e/b6f2891d06ebddf11e61d52fff6531d7dd0d865227c09c667a059877fe13/laforge-0.1.6.tar.gz |
| lazy-rpc | failed: breaks on 3.13 before behavior-match (install/import) -> failed | - | https://files.pythonhosted.org/packages/4e/f0/0758bc0cb74cfcfec3a0ac0c7891f67381e488b2409c8e90d6ac74c7dc5c/lazy-rpc-0.1.2.tar.gz |
| learning-curves | failed: breaks on 3.13 before behavior-match (install/import) -> failed | - | https://files.pythonhosted.org/packages/a7/9e/4121a07a9360f9bdb93971af9df8b078c0c03755e4a154822d89855b19a2/learning-curves-0.2.2.tar.gz |
| molten | failed: breaks on 3.13 before behavior-match (install/import) -> failed | - | https://files.pythonhosted.org/packages/81/3e/f6f39d34585c06e9a7c42b80016ba04ea3689aba61fbe68849a952207141/molten-1.0.2.tar.gz |
| mson | failed: breaks on 3.13 before behavior-match (install/import) -> failed | - | https://files.pythonhosted.org/packages/18/a3/60c630bb70bd379a1702506b5c7fb41c81b763570fead5a80a8b0417d267/mson-0.1.0.tar.gz |
| multinorm | failed -> restored to era | MR-2026-011-pkg-resources | https://files.pythonhosted.org/packages/ef/d5/e67ead884059f71fff9042b2cd11d28612697732548b510c9d85361ee1fa/multinorm-0.2.tar.gz |
| oneNeuron-pkg-c17hawke | failed: breaks on 3.13 before behavior-match (install/import) -> failed | - | https://files.pythonhosted.org/packages/06/94/599f776c8784e6aa846ca3c9b3d0532e6db92007be44f7c68c177c5ab6bc/oneNeuron_pkg-c17hawke-0.0.3.tar.gz |
| pdfmap | failed -> already_works | - | https://github.com/elint-tech/pdfmap.git @ v0.2.1 |
| pydatastructs | failed -> already_works | - | https://github.com/yoshiohasegawa/python-data-structures.git @ v1.2.3 |
| PyHatch | failed -> revived | MR-2026-012-configparser | https://files.pythonhosted.org/packages/ca/49/dc60f20fb20a58e543b7269c863ffd4110a72c504323c6d624e212eac46b/PyHatch-0.0.19.tar.gz |
| pyhomogeneity | failed -> revived | MR-2026-012-configparser, MR-2026-012-configparser | https://github.com/mmhs013/pyhomogeneity.git @ v1.1 |
| pySCM | failed -> revived | MR-2026-012-configparser | https://files.pythonhosted.org/packages/36/a5/6c026a0011e8338f1799864f406c297ab5739ae0a5bbbbe2861e041ddc3c/pySCM-0.2.1.tar.gz |
| python-gh-template | failed -> already_works | - | https://github.com/Cyb3r-Jak3/python_template_repo.git @ v1.0.0 |
| qt-epics | failed -> revived | MR-2026-012-configparser | https://files.pythonhosted.org/packages/a2/8c/4d0e2c8081e05b845c8492f488701fb0373314c53b0650eab897812efcc4/qt-epics-0.0.4.tar.gz |
| receipt-parser-core | failed: breaks on 3.13 before behavior-match (install/import) -> failed | - | https://files.pythonhosted.org/packages/f5/53/f564340519bc71a27ddba58ed2f20b2dbeb52fc4c2b06ca7a5b09cae8c5d/receipt_parser_core-0.2.5.tar.gz |
| scoptrial | failed: breaks on 3.13 before behavior-match (install/import) -> failed | - | https://files.pythonhosted.org/packages/04/95/6fc76b01052c6436f0e1482b1b5c51bd547a5f7265f80730da20f0248d36/scoptrial-0.1.1.tar.gz |
| serial | failed: breaks on 3.13 before behavior-match (install/import) -> failed | - | https://files.pythonhosted.org/packages/9b/05/54c6fb8861d973ded4bc16f2cd4d85582a97c6fff81320dc1a281995cecc/serial-0.0.97.tar.gz |
| skfdiff | failed: breaks on 3.13 before behavior-match (install/import) -> failed | MR-2026-012-configparser | https://files.pythonhosted.org/packages/36/88/b8e87bbe581170a5e61118cd2efe76804ecef4521b386e1a6658595fa005/skfdiff-0.6.0.tar.gz |
| smalldict | failed -> already_works | - | https://github.com/Minyus/smalldict.git @ 0.1.0 |
| sprite-hoai-thu | failed: breaks on 3.13 before behavior-match (install/import) -> failed | - | https://files.pythonhosted.org/packages/c4/68/9a532d1988ac13a64a61db3ef31f133662882ee9d24d20efda57d7fa1099/sprite_hoai_thu-0.0.0.tar.gz |
| tdcsm | failed: breaks on 3.13 before behavior-match (install/import) -> failed | - | https://files.pythonhosted.org/packages/9d/e9/529143b6b657f00dccfd47689531796208db4f09942fecb641f6d6c6eb79/tdcsm-0.4.1.6.tar.gz |
| text-classification-keras | failed: breaks on 3.13 before behavior-match (install/import) -> failed | - | https://files.pythonhosted.org/packages/af/c9/740d1446c409891996341feb894738d8212ffdf80df0cc18dbf5b95e22aa/text-classification-keras-0.1.4.tar.gz |
| transquest | failed: breaks on 3.13 before behavior-match (install/import) -> failed | - | https://files.pythonhosted.org/packages/94/d2/0ab0d1dd3b2506e01b8944953fb9b6f6fb4f94b0c555d1d36c97f4ec6395/transquest-1.1.1.tar.gz |
| tsnmf | failed: breaks on 3.13 before behavior-match (install/import) -> failed | - | https://files.pythonhosted.org/packages/f7/24/f06c37341efe39b8d535de0b241a7f5122f36c79b59d158641b241b954b8/tsnmf-1.0.4.tar.gz |
| vctube | failed: breaks on 3.13 before behavior-match (install/import) -> failed | - | https://files.pythonhosted.org/packages/e9/40/ecc7d9c03bb889bf37e25391f2e3a9c42ef2282f03d9262686cd7cb131c4/vctube-1.3.tar.gz |
| Voicent-Python | failed: breaks on 3.13 before behavior-match (install/import) -> failed | - | https://github.com/ursais/Voicent.git @ 1.0 |
| weibo-preprocess-toolkit | failed: breaks on 3.13 before behavior-match (install/import) -> failed | - | https://files.pythonhosted.org/packages/c7/e0/66ae4ab2cd1412689919135e7b5fbbbb5ee435df82c4df6ead5cdcc31890/weibo-preprocess-toolkit-1.1.0.tar.gz |
| weilan | failed -> revived | MR-2026-012-configparser | https://files.pythonhosted.org/packages/b6/d8/5d10e7eb68ca6fc42c9a5f1a1eddf6255c5f144e2335d5661e8d689c341d/weilan-0.0.1.tar.gz |

## revived (13)

Flask-Seeder, PyHatch, crypto-cookie, jinjalint, jupyterhub-share-link, keyedlist, marshmallowjson, nifty-nesting, pySCM, pyhomogeneity, qt-epics, unilog, weilan

## revived (tests modernized) (8)

Kruskals, calc-demo, cricket, gtin-validator, jsonschema_serialize_fork, judge, pysrt, tplconfig

## revived (behavior-matched) (0)

(none)

## restored to era (4)

cmdlet, modapsclient, multinorm, pandevice
