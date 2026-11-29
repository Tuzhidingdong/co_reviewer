# PR #3 R8 unit-exponent / numeric-superscript 验收报告（PASS）

日期：2026-11-29
结论：**PASS** — 新回归与既有 superscript citation 回归通过；MT11 回归消除；全量测试仅剩 3 项历史基线失败，无新增失败；受保护真实文件全部未变。仅测试，不执行真实文档流程。

---

## 1. 基线与范围

| 项 | 结果 |
|---|---|
| PR #3 | GitHub API：`open`、`draft=true`、`merged=false` |
| 验收 HEAD | `93fbf1ecdb6591a7b10e771efa2b7fe85a6c6fd2`（worktree 干净，分支 `fix/verify-script-map-alignment-20261129`） |
| 父提交 | `cadd63b4eb212ede1b9bd5779b615de3c2fc2e56` |
| R7 HEAD → 本 HEAD | 4 commits；`git diff --name-status f8d7e8c..HEAD` = `M scripts/co_reviewer/v232_contract.py`、`M tests/test_v232_contract.py`（+42/-2）。**无其他 tracked 文件变化** |
| 末提交针对本任务的改动 | `v232_contract.py` 一行：正则从 `r"[\\d,;–\\-]+"` 修正为 `r"[\d,;–\-]+"`，使 superscript Run 文本 `-1` 被正确识别为合法脚本 marker 字符类以供后续 unit-exponent 分类 |
| 环境 | Python 3.13.9；lxml 6.1.1（未升级依赖） |
| 保护边界 | 未改代码/测试/Plan/receipt/DOCX；未执行 Apply/Clean/Verify/Final Gate；未触碰 Round_01 与生产仓库 |

---

## 2. 指定回归测试

comment 给出的 dotted selector 在本仓库不可用（`tests/` 不是 Python package），实际命令与退出码：

1. 尝试：`python -m unittest tests.test_v232_contract.V232ContractTests.test_docx_reference_extractor_does_not_treat_unit_exponent_as_citation -v` → **exit 1**，`ModuleNotFoundError: No module named 'tests.test_v232_contract'`。已记录，未改环境。
2. 等价 selector：`python -m unittest discover -s tests -p 'test_v232_contract.py' -k test_docx_reference_extractor_does_not_treat_unit_exponent_as_citation -v` → **exit 0，Ran 1 test … OK**（`logs\regression_new_equivalent.log`）。
3. 等价 selector：`python -m unittest discover -s tests -p 'test_v232_contract.py' -k test_docx_reference_extractor_emits_superscript_and_bibliography_profile_evidence -v` → **exit 0，Ran 1 test … OK**（`logs\regression_existing_equivalent.log`）。

两者均通过。

### 两个完整测试文件
- `test_v232_contract.py`：exit 0，**56 tests OK**
- `test_mt11_path_b.py`：exit 0，**3 tests OK**（R7 中 `test_path_b_full_lifecycle_and_real_docx_output` 的 `1-1` 虚假 citation mention 失败已消除）

---

## 3. 新测试生成的 DOCX 证据（合成夹具）

用与 `test_docx_reference_extractor_does_not_treat_unit_exponent_as_citation` 完全相同的中性占位 DOCX（仅在 `PR3_ACCEPTANCE_R8\temp\`，非真实稿件）重跑提取器，结果写入 `reports\unit_exponent_evidence.json`：

- body 文本预览：`The wavenumber is cm-1 and prior work1`
- `citation_profile_modes`：`["numeric_superscript"]`
- `citation_marker_events`：仅 `[("1", ["1"])]` —— `cm` + 上标 `-1` 被排除，未产生 `("-1", …)` 事件
- package graph citation mentions：仅 1 条，`number="1"`、`reference_mechanism="numeric_superscript"`
- 三项断言（unit exponent 排除、独立 superscript `1` 仍为 citation event、图中唯一 citation mention 为 `1`）均为 true

真实 superscript citation 检测未退化（既有测试通过）。

---

## 4. 全量测试

命令：`python -m unittest discover -s tests -v`
- 退出码：**1**
- 结果：**Ran 780 tests … FAILED (failures=2, errors=1)** → 777 通过、2 failures、1 error
- 日志：`logs\full_suite.log`

失败/错误逐项分类：

| 测试 | 类型 | 归属 |
|---|---|---|
| `test_revision_workflow...test_repreflight_of_changed_approved_source_requires_renewed_approval` | ERROR | 历史基线（R2/R6/R7 均存在） |
| `test_numbering_transaction...test_author_decision_can_be_patch_provenance_without_fabricating_comment_ids` | FAIL | 历史基线 |
| `test_two_pass_overlap...test_two_target_compiled_plan_text_then_format_change_passes_verify` | FAIL | 历史基线 |

与 R7（779 tests，3 failures + 1 error）比较：总数 +1（新增回归测试），MT11 FAIL 消除，剩余 3 项与历史基线完全一致。**无新增失败/错误**，因此不标为 FAIL。未消除任何历史基线失败，也不宣称“全套通过”。

---

## 5. SHA 审计

`reports\sha_audit.json`：17 项受保护真实文件（Plan、receipt、Coverage、原始 DOCX、R4 新旧 Marked/Clean、R4 报告、旧 Marked 备份）与 R7 审计对照：`changed=0`。Round_01 无任何写入；生产仓库与 R1–R7 worktree 未改动。

机器可读结果：`reports\test_results.json`（含选择器、退出码、失败名与分类、DOCX 证据结论、SHA 审计摘要）。

---

## 6. 未通过 / 未完成事项

1. 全量测试仍有 3 项历史基线失败（2 FAIL + 1 ERROR），本轮未消除；这是既有问题，不属于 R8 新增回归。
2. 未执行真实文档 Apply/Clean/Verify/Final Gate；本任务不授权真实文档验收，PR #3 不因此可合并。
3. dotted selector 在本仓库不可用，已按 comment 允许改用 discover `-k` 等价选择器并记录。

## 7. 最终判定

**PASS — R8 narrow fix 验收通过。** 两项指定回归与两个完整测试文件通过；新测试 DOCX 证据表明 unit exponent `-1` 被排除、独立 superscript `1` 为唯一 citation mention；全量无新增失败；受保护文件 SHA 全部不变。PR #3 继续保持 Draft/Open/Unmerged。
