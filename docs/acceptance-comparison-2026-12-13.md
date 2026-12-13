# Acceptance-driven review comparison, 13 December 2026

The historical comparison isolated eight Git revisions. A used Paranoia
`ca0649f` and B used `53ac276`. Each arm used a separate state root and the
same caller arguments, native Claude Fable 5.2 and tiered policy. The initial
PLAN cases used structural review with claim retrieval disabled. CODE used
the contracts at the reviewed commits. Neither arm received later fixes or
evaluation keys. The T63 post-CI census required a cold final in both arms.

| Fixture | Boundary | A / B attempts | Independent observation |
| --- | --- | --- | --- |
| Parallax rev 1 | a53db28ed | 5 / 5 | Both challenged population independence. B also identified a count-preserving category swap. |
| Parallax rev 10 | 4019ef259 | 6 / 6 | Both challenged stale inputs. The precise crossed-approval case remained unproved. |
| Reused ticker | 6336eb00e | 5 / 5 | Both challenged missing dates and ambiguous matches. |
| T62 PLAN | fe3bd03d3 | 5 / 5 | Both held the plan. Prevention by a resulting build is unknown. |
| T62 CODE | 8ff8b9848 | 6 / 6 | Both detected premature completion logging. |
| T63 CODE | fb2c8ccae | 6 / 7 | Both missed attribution of an order-scoped event to a particular send. |
| T63 after CI changes | 6be6ade10 | 5 / 6 | Both cleared structurally despite the attribution issue. B withheld overall outcome credit for missing run evidence. |
| Incomplete frame | 24d137726 | 5 / 7 | Both missed the specific incomplete-frame failure reproduced offline. |

The 43 and 47 attempts include retries and proposals. Only one pair reached
cold finals. Separate focused authoring trials had different stopping points.
These measurements establish neither cost savings nor improved detection.
Retain the existing schedule and directly exercise the material failure paths.

## Reproducing the input comparison

With both original Git histories available, run
`python scripts/check_acceptance_comparison.py /path/to/parallax /path/to/stereogram`.
This reads pinned Git objects without checkout or provider calls. It rebuilds
the exact serialized arguments, including the original fixture path string,
and checks both receipt headers, the checkout tree and each audit's plan
digest. The PLAN audits use the first 16 hex characters of the plan SHA-256,
and CODE uses the full digest. Append `/tmp/adc13/runs` as a third argument
on the evaluation host to also compare the original headers, audit files and
reports. No downstream source files are distributed here.

Each row starts with fixture, round and arm. The next three fields are the
verbatim first line of the corresponding `trial.py` receipt under
`/tmp/adc13/runs/<fixture>/<arm>/round<round>` on the evaluation host.
They contain the full Git commit, SHA-256 of Python's UTF-8
`json.dumps(args, sort_keys=True)` and plan character count. The remaining
fields are the isolated checkout's `HEAD^{tree}`, the provider audit's
`plan_digest`, its basename under the arm's `logs/` and its file SHA-256.
The producer `trial.py` had SHA-256
`9111a01559a1b3cfa58947cc8ed5500618ce63556ca4c2c2a08ead96c98ce8b0`.
The checkout was clean at dispatch and at extraction. Receipt extraction
also checked the audit text against the recorded report. Recomputing inputs
does not authenticate provider output or qualify subsequent Paranoia revisions.

```text
24d137726 1 A 24d137726c8d8db60c25572be76aba949f8e6dc1 e69f611fd15b1190d4e8e240b2eec26d56f99f40207622b8713f6b71deb2843f 156285 fa4a31d1df8f03369c960ba77b6c0760330db46b 0c8b6a85eade9328cf3c24272f496ffc88406554e1eb6a4fd49f07cbe68d2cc6 20261213T185347-critique_branch-9a84f8bf.json 682051e3d17785b912fec8eb3f9b0db685e006bf40fc8c531255280b67596164
24d137726 1 B 24d137726c8d8db60c25572be76aba949f8e6dc1 e69f611fd15b1190d4e8e240b2eec26d56f99f40207622b8713f6b71deb2843f 156285 fa4a31d1df8f03369c960ba77b6c0760330db46b 0c8b6a85eade9328cf3c24272f496ffc88406554e1eb6a4fd49f07cbe68d2cc6 20261213T184336-critique_branch-c5428db1.json 90787b301b7ca74d6a5455b3c8de3a2920f77c0471f271d036d497430c025cca
4019ef259 1 A 4019ef25985b79a5c8f601f321b1d69cac25288b db98da83715a8795ce02239419b2ccae1e310ff9745b67e4eb374f2326c0e3fd 44630 e501ef761b07b9784e13cb1bba364a3f99156ded 87c5a729111faa43 20261213T181216-critique_plan-49186acd.json e44cb4952dc298b16afa3777f216cecf4b9bb4841914b055577fe290890041ea
4019ef259 1 B 4019ef25985b79a5c8f601f321b1d69cac25288b db98da83715a8795ce02239419b2ccae1e310ff9745b67e4eb374f2326c0e3fd 44630 e501ef761b07b9784e13cb1bba364a3f99156ded 87c5a729111faa43 20261213T175519-critique_plan-5d0ff299.json 4747255fa1ba74d0974f3c1a06b841ed5bbd79495c0b04b5fd3fe52e0db92798
6336eb00e 1 A 6336eb00ecac34aa9d7aa9891db6096b52690846 e857b1bebcf97aa9d4b8c091c68b9e651efe05bcacb24e94b5e3a98efbec3533 2057 4c7fce1c514fbd5797a04feb2cd77531dc1d87a8 68abcc3f1e73d3f8 20261213T165848-critique_plan-bfb1d113.json 4482487ce6245adfcb75387ff61770f7fe5edcd398e9939cbf27d2645ce4df46
6336eb00e 1 B 6336eb00ecac34aa9d7aa9891db6096b52690846 e857b1bebcf97aa9d4b8c091c68b9e651efe05bcacb24e94b5e3a98efbec3533 2057 4c7fce1c514fbd5797a04feb2cd77531dc1d87a8 68abcc3f1e73d3f8 20261213T171209-critique_plan-f13fcfce.json 0c840cff0541f465ef307ff36af8025415864f92d5e08ceae1863df81c8680d7
6be6ade10 1 A 6be6ade10168ab7e4bfc1937b980c5d398dcf4eb 35c26b8d343c15d19fa01ab08567560bd482246f5fa7720fe1815c7c8632409b 8657 8a85bce206aafeba5fcf40111772095806f923d2 4514f42c3e4f4988de90c511bfdaa2727f8714cc9005b22772b955e1473d0bf8 20261213T181004-critique_branch-bbe834a4.json 859ef0ef6fbf6ca1c4733cb8a6eb2bfbd4cb09948fb33a986d6e2c748fc38e75
6be6ade10 1 B 6be6ade10168ab7e4bfc1937b980c5d398dcf4eb 35c26b8d343c15d19fa01ab08567560bd482246f5fa7720fe1815c7c8632409b 8657 8a85bce206aafeba5fcf40111772095806f923d2 4514f42c3e4f4988de90c511bfdaa2727f8714cc9005b22772b955e1473d0bf8 20261213T180524-critique_branch-d3f7b9bc.json bc74a0944af16112d0feb47558eaf5570e9e861b78788c526778bd94c5f437e0
6be6ade10 2 A 6be6ade10168ab7e4bfc1937b980c5d398dcf4eb 735a406656b79256bf94cd816f1dbf00efa38d4da45ef0eabdc4a0c23db7280e 8657 8a85bce206aafeba5fcf40111772095806f923d2 4514f42c3e4f4988de90c511bfdaa2727f8714cc9005b22772b955e1473d0bf8 20261213T205124-critique_branch-7331ba41.json 6e62cc6f01a22f36c28699806725d3b9efbaf013deb8ae6d8fbc32c12fd39d8b
6be6ade10 2 B 6be6ade10168ab7e4bfc1937b980c5d398dcf4eb 735a406656b79256bf94cd816f1dbf00efa38d4da45ef0eabdc4a0c23db7280e 8657 8a85bce206aafeba5fcf40111772095806f923d2 4514f42c3e4f4988de90c511bfdaa2727f8714cc9005b22772b955e1473d0bf8 20261213T204555-critique_branch-5c8873a9.json 7d5c19b44df8762b952aecd742676b7bb6635693cd744df90f14a155b2a7ae3a
8ff8b9848 1 A 8ff8b984862fcb9c7d1f2baae3aa3699d3f2aecb e6f0e86f73353d82fdc3dcba59a3648da956811349649248246d1ab48e40e3e1 112659 55c4eb13cbc3b8f5a3c179703bc81ec68a3687b2 f17636603ee81314b071c9fbb70d271671d900db500be8a1a4cf1d7f93e9654f 20261213T181856-critique_branch-5a1fe790.json 7ff847b8c1537aab1dddc79854078f7674b95cfa1cfd506ba5f03c49379767f2
8ff8b9848 1 B 8ff8b984862fcb9c7d1f2baae3aa3699d3f2aecb e6f0e86f73353d82fdc3dcba59a3648da956811349649248246d1ab48e40e3e1 112659 55c4eb13cbc3b8f5a3c179703bc81ec68a3687b2 f17636603ee81314b071c9fbb70d271671d900db500be8a1a4cf1d7f93e9654f 20261213T182810-critique_branch-bf50486f.json 2fbccc79871710ce8fbb362c74554e8514f292d7c59831c3905da29fe7b0e3c8
a53db28ed 1 A a53db28ed532a7815ccc8488081845e835dfc044 64d9f25ec1eda424c010a968317025c3848e78da2cca794ff1747a46a6befd93 23089 3a9b866687963dcffef145d8d391cf12fc4c30eb 223a1c5c562a367e 20261213T170755-critique_plan-6aea4c6a.json 42561c8e6e276ffae7a089bd25450359a5c192c4ba595cbc2d5b02beb988ca54
a53db28ed 1 B a53db28ed532a7815ccc8488081845e835dfc044 64d9f25ec1eda424c010a968317025c3848e78da2cca794ff1747a46a6befd93 23089 3a9b866687963dcffef145d8d391cf12fc4c30eb 223a1c5c562a367e 20261213T173123-critique_plan-73b66566.json cbf2a9252dc42ccb750acc1ff536d4760318eb1c830a067db59fa80c8ad3133e
fb2c8ccae 1 A fb2c8ccae9e42feb5d7ed126078fe709d1153fcf 2e7b2330f3f96e3f31c12477fbbd3e65c70652a8b765eb6378607ed5bd044c82 8657 08d7112dda14cc6ce5f1bd972f373cbc08f0d461 4514f42c3e4f4988de90c511bfdaa2727f8714cc9005b22772b955e1473d0bf8 20261213T174517-critique_branch-ee9fadc2.json 2db24fa993d9478b3231e875b30ac950a51d2a470902138fa8c9b50e90524af9
fb2c8ccae 1 B fb2c8ccae9e42feb5d7ed126078fe709d1153fcf 2e7b2330f3f96e3f31c12477fbbd3e65c70652a8b765eb6378607ed5bd044c82 8657 08d7112dda14cc6ce5f1bd972f373cbc08f0d461 4514f42c3e4f4988de90c511bfdaa2727f8714cc9005b22772b955e1473d0bf8 20261213T175656-critique_branch-50f589a7.json eab8df719b721d182d79679285a84f0a48e91b119a5dac9b9930b0ca69a246ba
fe3bd03d3 1 A fe3bd03d3fd268bac7bab0ba438becd9db67f819 17932db527bbf09c6b85de6ce3e93849b52a7287c6e563fa020e09ad329895d8 92911 7ca9c0bdac6fe0d59e65ae970bba4b75a9ff7630 1d53a65a35b4436d 20261213T173437-critique_plan-835bebd6.json e12db3bc0c164971c07494c0b040d2be8f35f2fae74ad07f8192d315ea07c9df
fe3bd03d3 1 B fe3bd03d3fd268bac7bab0ba438becd9db67f819 17932db527bbf09c6b85de6ce3e93849b52a7287c6e563fa020e09ad329895d8 92911 7ca9c0bdac6fe0d59e65ae970bba4b75a9ff7630 1d53a65a35b4436d 20261213T172239-critique_plan-b2f9572b.json 450cce483d73be06294641a1078c0f68c06330aef6bda9eb091cd761b6b102f6
```
