# T44UA11 filter-repo 参数对照试验：A 组（默认）与 B 组（--preserve-commit-hashes）

## 隔离条件
- 两组都用 `git clone --mirror --no-local /workspace/quant-desk/.git` 新建独立镜像，各自拥有对象，互不共享：
  - A：/workspace/t45ua1/ab/mirror_A.git
  - B：/workspace/t45ua1/ab/mirror_B.git
- 两组输入完全相同：33 个 ref，内容逐行一致。这 33 个 ref 是 t44ua9 的 31 个，加上 sprint/t44ua10 与 sprint/t44ua11 两个新分支；共 204 个提交，即 202 个已映射提交加上 315f229 和 3d4b4de。
- 工具 /workspace/t45ua1/tools/filter_repo_ab.py（sha256 8c5167fe…）是 t44ua9 filter_repo_plan.py（59c4dfc9…）的副本，与原版只有两处不同：
  - sys.path 指向原工具目录；
  - 当环境变量 PRESERVE=1 时追加 `--preserve-commit-hashes`。
- 两组的删除路径（8 个，--invert-paths）和 blob 清洗回调都与 t44ua9 完全相同。
- 两组都**没有推送**，没有任何远端，也没有互相覆盖。共享仓库没有被改写。

## 逐项比较
| 项目 | A 组（默认） | B 组（--preserve-commit-hashes） |
|---|---|---|
| 清洗统计 | blobs_seen 2076，changed 22，清洗后仍命中 0 | 相同 |
| 8 条受影响的提交信息 | 8 条全部被改写。每条只替换了其中的缩写 SHA 文本（共 9 个词元），其余字节完全一致；替换值与 commit-map 一致，并能在 A 中解析 | 8 条与原始信息**逐字节一致**。其中 9 个旧 SHA 词元在 B 中无法解析（指向重写前的旧对象），只能通过对照表查询 |
| 其他 196 条提交信息 | 不变 | 不变 |
| 实际 commit SHA | 204/204 改变 | 204/204 改变（这个参数**不保留** commit 对象 SHA） |
| A 与 B 的新 SHA 是否相同 | 28 个相同，176 个不同：这 176 个是 8 条被改写信息的提交及其全部后代 | 同左 |
| A 组 202 个共有提交与 t44ua9 试运行 | 新 SHA 202/202 一致（filter-repo 结果可复现） | — |
| commit-map | 204 行 | 204 行（旧 SHA 集合与 A 相同） |
| ref-map | 33 行，33/33 改变，first-changed-commits 1 | 33 行，33/33 改变。旧 SHA 和 ref 名与 A 相同，新 tip 33/33 与 A 不同 |
| 文件树 | — | 204/204 的树 SHA 与 A 完全相同，说明参数只影响提交信息 |
| 作者、提交者、时间戳 | 204/204 与原始相同（%an %ae %aI %cn %ce %cI） | 204/204 与原始相同 |
| 敏感数据（history_scan） | commits 204，敏感 0，blobs 2066，敏感 0，db_like 0 | 相同 |
| 历史中的包/快照路径 | 0（.bundle/.tar/.gz/.tgz/.zip/real_holdings/snapshot.json） | 0 |
| refs/replace | 0 | 0 |
| 全部提交信息的持仓检测（holdings_detector） | 0 命中 | 0 命中 |
| pack 大小 | 4.12 MiB | 4.12 MiB |

### 8 条受影响提交
| 原 SHA | A 组新 SHA | B 组新 SHA |
|---|---|---|
| 05ff22b17c99 | 4deff88ac822 | 1d966655dbd6 |
| 4fc8781dbe67 | 6bfbd7268c27 | f9d4eb3cce96 |
| 6f69ce2a28a4 | b64062913d7f | 2a194ca8c994 |
| 734caddb81f9 | a7238a867b14 | 399bf45a1b36 |
| 7d9fb0bf8f9b | da5f44853b57 | 15ab58018cfb |
| b8167203afc2 | 99f8072e573b | d36a3595021d |
| d0a0f091114a | aedafb71d613 | e96c680ba296 |
| f5d8b3c9deef | 3385978c9cf6 | 6b10ba5dfbde |

## 关键锚点（B 组）
| 原 | B 新 | A 新 |
|---|---|---|
| 9a4cb1d | a6fa71dbc5ea | 71cd134675f3 |
| aa5a98c | 3675f69a8676 | c71367722843 |
| 7c3e4b7（正式 master） | af3ed5bb8241 | 40fdba378450 |
| f4b7f32 | 66efcfb18f7e | 40248dc66358 |
| 315f229 | a5aa7cc9a27e | 2559e89d92be |
| 3d4b4de | 57db8d9ca149 | 224f94e173bc |

完整表：
- tables/T44UA11_LOOKUP_B_PRESERVE.tsv：204 行，列为 old / new_B / new_A / same；
- tables/T44UA11_REF_MAP_AB.tsv：33 个 ref。

## 结论
- B 组满足第五节的目的：提交信息中的旧 SHA 文本原样保留，与正式登记和账本中的旧 SHA 写法一致。
- 代价是这些文本在新历史中无法直接解析，必须配合 T44UA11_FIXED_SHA_MIGRATION_PLAN.md 中的对照表。
- B 组在删除和清洗敏感数据、保持树、保持身份与时间方面与 A 组完全相同。
- 正式重写应采用 B 组参数。注意：B 组的新 SHA 只有在正式重写的输入（ref 集合与对象）与本次完全相同时才会一致。正式执行时必须以当时实际生成的 commit-map 为准，重新生成对照表。
- 本次 B 组新 SHA 只作为设计预览。
