# PR #3 R6 source-Run 语义校验验收报告（FAIL）

日期：2026-11-29
结论：**FAIL** — 新 guard 对真实错误 map 的拒绝行为正确，但 `test_mt11_path_b.py` 出现 2 项新增回归，不满足“相关测试/完整测试无新增失败”的 PASS 条件。

---

## 1. 基线与固定输入

| 项 | 结果 |
|---|---|
| PR #3 | GitHub API：`open`、`draft=true`、`merged=false` |
| 验收 HEAD | `81a8a1a2d8b94fa4ead52463b450e6efef87122d`（上一版 `5c9c49d…`） |
| PR base | `refactor/retire-batches-20261128` / `abf5a7f…` |
| R6 worktree | `E:\Writting\CoReviewer_BlindTest_20261129\repo_pr3_acceptance_r6`，HEAD 正确，工作区干净 |
| 自 `5c9c49d` 的 diff | 仅 2 个文件：`scripts/co_reviewer/document_engine.py`（+63/-3）、`tests/test_script_format_integrity.py`（+33/-1） |
| 原授权 Plan SHA | `2393946658bd34f78957939abaae488f1992557832f9a770aaef8b8fab4fc600` |
| receipt SHA | `dd75a51b86e3d2c57298168a578b47001bf7a14126276ccb6d1933df8552caaf` |
| 原始 Manuscript DOCX SHA | `2C7F55B85721F1F73ACF300E25367BDCC202E25F9AD3FEB3E5CF0205C0DFA051` |
| Coverage SHA | `87EE3324C161D43D2CD00B764C783C92D3FEAA5C7B6F20095293BA6097ACCFB5` |

全部符合 comment 指定值；未换文件、未换 HEAD。

### 代码审查结论
- `document_engine.py:606-789` 新增 `_replacement_source_output_pairs()`（equal/replace opcode 一对一配对），并在 `validate_replacement_format_map()` 中收集源 Run、源脚本对齐、段选中的 Run，以及显式 `vertAlign` Pass-2 覆盖。
- 新增守卫（约 `:771-789`）：对齐到的源字符带 subscript/superscript 且该输出字符无显式 Pass-2 覆盖时，若段选中的 Run 与对齐源字符所属 Run 不同，抛 `REPLACEMENT_FORMAT_MAP_SCRIPT_SOURCE_RUN_MISMATCH`。
- 显式 Pass-2 `vertAlign` 操作被识别为豁免（不会误拒绝 O2/20 这类显式授权）。
- 测试新增 `test_map_rejects_script_character_mapped_to_different_source_run`（`tests/test_script_format_integrity.py`），用错 map（锚普通 H）断言该异常，正确 map 断言通过。
- 审查未发现放宽 gate 的改动；守卫与 R5 推荐的 B 边界一致。

---

## 2. 定向测试

命令：`python -m unittest discover -s tests -p <file> -v`

| 文件 | 退出码 | 数量 | 结果 |
|---|---:|---:|---|
| `test_script_format_integrity.py` | 0 | 17 | OK |
| `test_character_format_integrity.py` | 0 | 13 | OK |
| `test_format_mapping_two_defects.py` | 0 | 16 | OK |
| `test_format_preservation.py` | 0 | 7 | OK |
| `test_format_operation_integrity.py` | 0 | 11 | OK |
| `test_plan_compiler.py` | 0 | 7 | OK |
| `test_revision_engine.py` | 0 | 27 | OK |
| `test_target_scoped_format.py` | 0 | 12 | OK |
| `test_minfix_baseline_regression.py` | 0 | 14 | OK |
| **`test_mt11_path_b.py`** | **1** | 3 | **FAILED (errors=2)** |

合计 9 个通过（124 tests）、1 个失败。

指定用例逐项：
- `test_map_rejects_script_character_mapped_to_different_source_run`：**ok**（错 map 抛出 `REPLACEMENT_FORMAT_MAP_SCRIPT_SOURCE_RUN_MISMATCH`，正确 map 通过）。
- `test_format_map_source_offset_does_not_reanchor_script_to_duplicate_number`：**ok**，O2 的显式 Pass-2 下标仍正确，`20` 的 `2` 未被误设下标。
- `test_long_mapped_segment_restores_only_source_script_token`：**ok**，只恢复精确匹配字符，周围句子不扩散。
- `test_long_replacement_preserves_source_script_without_explicit_pass2`：**ok**。

### MT11 新增失败明细
两项均在同一测试文件，异常相同：
```
ValueError: Safe edit refused at word/document.xml P[0]:
REPLACEMENT_FORMAT_MAP_SCRIPT_SOURCE_RUN_MISMATCH: replacement offset 56 aligns to source offset 51 (superscript), but the segment selects source offset 0 from a different Run.
```
- `test_path_b_full_lifecycle_and_real_docx_output`：在 `cli.preflight_plan(plan)`（测试 `test_mt11_path_b.py:217`）失败。
- `test_negative_anchor_offset_and_ownership_contracts`：在 `cli.preflight_plan(tampered)`（同文件 `:370`）失败，该调用本期望成功。
- 对照：R2 在相同 HEAD 谱系下 `test_mt11_path_b.py` 3/3 PASS（MT11 回归当时已消除）。因此这 2 项是**本轮新增失败**。
- 性质说明：fixture 的 prose map 用单段 `source_offset=0`，把源上标 token 锚到普通 Run，且该 fixture 没有覆盖该字符的显式 Pass-2 操作（测试注释声称“inline markup”但 `self.replace` 中无 markup）。新 guard 按其契约拒绝；但验收标准要求相关测试无新增失败，故仍判 FAIL，未修改 fixture。

---

## 3. 全量测试

命令：`python -m unittest discover -s tests -v`
- 退出码：**1**
- 结果：**Ran 779 tests … FAILED (failures=2, errors=3)**（774 通过、5 未通过）
- 日志：`PR3_ACCEPTANCE_R6\logs\full_suite.log`

与 R2 基线（778 tests，3 项 baseline 失败）对照：

| 失败测试 | R2 基线 | R6 | 变化 |
|---|---|---|---|
| `test_revision_workflow...test_repreflight_of_changed_approved_source_requires_renewed_approval` | ERROR | ERROR | 既有，未消除 |
| `test_numbering_transaction...test_author_decision_can_be_patch_provenance_without_fabricating_comment_ids` | FAIL | FAIL | 既有，未消除 |
| `test_two_pass_overlap...test_two_target_compiled_plan_text_then_format_change_passes_verify` | FAIL | FAIL | 既有，未消除 |
| `test_mt11_path_b...test_path_b_full_lifecycle_and_real_docx_output` | PASS | ERROR | **新增** |
| `test_mt11_path_b...test_negative_anchor_offset_and_ownership_contracts` | PASS | ERROR | **新增** |

无消除的失败；新增 2 项。

---

## 4. 真实输入只读校验（非 Apply）

harness：`PR3_ACCEPTANCE_R6\temp\validate_real_map.py`（只在 R6 输出目录写报告），输入为真实原始 `REV-MT10-B[0]`：原始 find/replace、完整 map、原始 DOCX `p_idx=28`；通过正式 `validate_replacement_format_map_in_paragraph()` 校验，并传入从真实 scoped format operations 派生的 `authorized_ranges`。

机器可读结果：`PR3_ACCEPTANCE_R6\reports\real_map_validation.json`

| 检查 | 结果 |
|---|---|
| 真实 map `[27,28) source_offset=26` | **REJECTED**：`REPLACEMENT_FORMAT_MAP_SCRIPT_SOURCE_RUN_MISMATCH: replacement offset 27 aligns to source offset 27 (subscript), but the segment selects source offset 26 from a different Run.` |
| 同上，带真实 authorized_ranges | **REJECTED**（同一异常） |
| 内存复制 map，仅把该段改为 27（不写回文件），无 authorized_ranges | REJECTED（在 offset 59 的另一段，因 `cm-1` 的显式 Pass-2 未被传入） |
| 内存复制 map，改为 27 + 真实 authorized_ranges | **ACCEPTED** |
| offset 26 源 Run | ordinal 5，段落 `[135,162)`，`vertAlign=None`（普通 H） |
| offset 27 源 Run | ordinal 6，段落 `[162,163)`，`vertAlign=subscript`（数字 2） |

结论：新 guard 对真实错误 map 的拒绝与对修正 map 的接受均符合要求；显式 Pass-2 豁免也生效。本项 **PASS**，但未执行 Apply/Clean/Verify/Final Gate（按 comment §4 禁止，且当前授权 Plan 含已知错误 map，拒绝是预期 fail-closed）。

---

## 5. SHA 审计

`PR3_ACCEPTANCE_R6\reports\sha_audit.json`：17 项固定文件（原授权 Plan、receipt、Coverage、原始三 DOCX 中的 Manuscript、R4 新旧 Marked/Clean、R4 报告、旧 Marked 备份）前后 SHA **全部未变（changed=0）**。`Round_01` 未发生任何写入或移动；生产仓库与 R1–R5 工作树未改动。

---

## 6. 未通过 / 未完成事项

1. **FAIL**：`test_mt11_path_b.py` 2 项新增错误，导致全量 5 项失败（3 既有 + 2 新增）；不满足 PASS 条件。
2. 未对真实文档执行 Apply/Clean/Verify/Final Gate；本轮不证明真实 H2O 修复，也不代表 PR #3 可合并。
3. 未修改任何测试/fixture 以适配新 guard（comment 禁止）。
4. PR #3 保持 Draft，未推送代码分支、未改 PR 元数据、未合并。

## 7. 最终判定

**FAIL — 出现新增回归。** 新 guard 的核心行为（真实 26 拒绝、内存 27 接受、O2/20 显式 Pass-2 正常、长段无扩散）已验证；但 `test_mt11_path_b.py` 的 2 项新增错误使定向与全量测试未达“无新增失败”要求。失败证据与性质已在 §2/§3 记录，建议由实现方判断是更新 fixture 还是调整守卫的显式 Pass-2 识别边界；本轮未实施任何修复。
