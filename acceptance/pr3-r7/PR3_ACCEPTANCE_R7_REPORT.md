# PR #3 R7 MT11 夹具修正验收报告（FAIL）

日期：2026-11-29
结论：**FAIL** — R6 的两项 MT11 ERROR 已消除，但 `test_path_b_full_lifecycle_and_real_docx_output` 仍以 FAIL 结束；相对 R2 基线仍有 1 项新增失败，不满足 PASS 条件。

---

## 1. 基线核对

| 项 | 结果 |
|---|---|
| PR #3 | GitHub API：`open`、`draft=true`、`merged=false` |
| 验收 HEAD | `f8d7e8c8ea2d94a1eeb3746631358e2646fa6b03` |
| 父提交 | `git rev-parse HEAD^` = `81a8a1a2d8b94fa4ead52463b450e6efef87122d`（R6 已验收代码） |
| 相对父提交 diff | **仅** `M tests/test_mt11_path_b.py`（+26/-8），无产品代码改动 |
| R7 worktree | `E:\Writting\CoReviewer_BlindTest_20261129\repo_pr3_acceptance_r7`，HEAD 正确，工作区干净 |

全部符合 comment 指定；未换文件、未换 HEAD。

---

## 2. 夹具修正内容核验（只读）

`git diff 81a8a1a..f8d7e8c -- tests/test_mt11_path_b.py` 与 comment §1 四项逐项一致：

1. `925 cm-1` 的 `-1` 在 replacement 中单独分段 `[script_out, script_out+2)`，`source_offset=source_script_out`（`self.find.index("-1")` = 源上标 token 局部 offset 51）；前后普通 prose 段仍 `source_offset=0`。旧注释“cm-1 script is authorized explicitly by inline markup”被替换为准确说明。
2. 新插入的 `1023 cm-1` 没有新增 inline markup / Pass-2 段，保持 baseline，未凭空获得 superscript。
3. OOXML 断言从“段落内任意 w:vertAlign=superscript”改为只收集 `w:ins` 内 superscript Run 的文本，并 `assertEqual(inserted_superscript_runs, ["-1"])`；`w:del` 中旧源上标不再能通过该断言。
4. citation 负向测试按 `replacement_start == r37` 查找真实段索引，不再用固定 `[1]` 下标。

未发现与描述不符之处，因此继续测试。

---

## 3. 定向测试

命令：`python -m unittest discover -s tests -p <file> -v`

| 文件 | 退出码 | 数量 | 结果 |
|---|---:|---:|---|
| **`test_mt11_path_b.py`** | **1** | 3 | **FAILED (failures=1)** |
| `test_script_format_integrity.py` | 0 | 17 | OK |
| `test_character_format_integrity.py` | 0 | 13 | OK |
| `test_format_mapping_two_defects.py` | 0 | 16 | OK |
| `test_format_preservation.py` | 0 | 7 | OK |
| `test_format_operation_integrity.py` | 0 | 11 | OK |
| `test_plan_compiler.py` | 0 | 7 | OK |
| `test_revision_engine.py` | 0 | 27 | OK |
| `test_target_scoped_format.py` | 0 | 12 | OK |
| `test_minfix_baseline_regression.py` | 0 | 14 | OK |

R6 定向回归（H2O guard、O2/20 Pass-2、字符格式等）9 个文件全部通过，无倒退。

### MT11 三项指定用例
- `test_negative_anchor_offset_and_ownership_contracts`：**通过**（R6 ERROR 已消除）。
- `test_format_scope_fail_closed_variants`：**通过**。
- `test_path_b_full_lifecycle_and_real_docx_output`：**FAIL**，不再在 preflight 阶段报错，走到 reference graph 断言后失败：
  ```
  File tests/test_mt11_path_b.py, line 290, in test_path_b_full_lifecycle_and_real_docx_output
      self.assertEqual(set(mentions), {"35", "36", "37"})
  AssertionError: Items in the first set but not the second:
  '1-1'
  ```
  即从输出 DOCX 重建的 reference graph 中，citation mentions 集合多出一个 `1-1`。该测试在 R2 基线为 PASS、R6 为 ERROR（preflight 被新 guard 拒绝）、R7 为 FAIL（推进到 graph 断言）。**两项 ERROR 已消除，但该测试仍未通过。**

---

## 4. 全量测试

命令：`python -m unittest discover -s tests -v`
- 退出码：**1**
- 结果：**Ran 779 tests … FAILED (failures=3, errors=1)** → 775 通过、3 failures、1 error

与 R6（779 tests，2 failures + 3 errors）及 R2 基线逐项比较：

| 失败/错误测试 | R2 基线 | R6 | R7 | 判定 |
|---|---|---|---|---|
| `test_revision_workflow...test_repreflight_of_changed_approved_source_requires_renewed_approval` | ERROR | ERROR | ERROR | 历史基线，未消除、未新增 |
| `test_numbering_transaction...test_author_decision_can_be_patch_provenance_without_fabricating_comment_ids` | FAIL | FAIL | FAIL | 历史基线 |
| `test_two_pass_overlap...test_two_target_compiled_plan_text_then_format_change_passes_verify` | FAIL | FAIL | FAIL | 历史基线 |
| `test_mt11_path_b...test_path_b_full_lifecycle_and_real_docx_output` | PASS | ERROR | FAIL | **相对基线仍新增失败**（形态由 ERROR 变为 FAIL） |
| `test_mt11_path_b...test_negative_anchor_offset_and_ownership_contracts` | PASS | ERROR | PASS | R6 新增 ERROR 已消除 |

因此：R6 的两项 MT11 ERROR **已消除一项、另一项转为 FAIL**；剩余三项与 R6/R2 记录的历史基线一致。不能写成“全套通过”；仍有 1 项相对基线的失败未消除。

---

## 5. 真实数据保护与只读边界

- 未执行 Apply、Clean、Verify、Final Gate；未改任何 Plan/intents/Coverage/receipt/DOCX；未移动/覆盖 `Round_01`。
- 17 项受保护文件（原授权 Plan、receipt、Coverage、源 DOCX、R4 新旧 Marked/Clean、R4 报告、旧 Marked 备份）逐项与 R6 SHA 审计对照：`changed=0`（`reports\sha_audit.json`）。
- R6 已证明的真实 H2O map 拒绝/修正接受结论继续沿用，本轮未重复执行真实只读调用，也未改动授权数据。

---

## 6. 未通过 / 未完成事项

1. **FAIL**：`test_path_b_full_lifecycle_and_real_docx_output` 仍失败（reference graph mentions 多出 `1-1`），相对 R2 基线属新增失败。
2. 全量测试仍有 4 项未通过（3 项历史基线 + 1 项 MT11）；未消除任何历史基线失败。
3. 未测试真实文档 Apply 闭环；本轮不证明 PR #3 可合并或真实 H2O 修复。
4. PR #3 保持 Draft；未提交代码、未推送 PR 分支、未改 PR 元数据、未合并。

## 7. 最终判定

**FAIL — MT11 两项新增 ERROR 未全部消除。** 夹具修正使 preflight 通过、`test_negative_anchor_offset_and_ownership_contracts` 恢复，但 `test_path_b_full_lifecycle_and_real_docx_output` 转为 FAIL；其余 R6 定向回归无倒退，受保护真实文件 SHA 全部不变。是否继续调整夹具或实现方判定，等待用户决定；本轮未实施修复。
