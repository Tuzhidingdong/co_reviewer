# PR #3 R11 可执行授权包报告（PASS — execution package ready, not applied）

日期：2026-11-29
结论：**PASS — execution package ready (not applied)**。新 Plan 绑定真实 `Round_01\input\` 输入与 R11 全新输出路径；新 receipt 由正式 CLI 签发并通过 verifier；未执行 Apply/Clean/Verify/Final Gate，PR #3 仍 Draft/Unmerged。

---

## 1. 基线与前置核对

| 项 | 结果 |
|---|---|
| PR #3 | open / Draft / unmerged |
| 代码 HEAD | `93fbf1ecdb6591a7b10e771efa2b7fe85a6c6fd2`（R11 worktree 干净） |
| PR base | `abf5a7fb229dcb6d14f8a3435f478b3aca5aba3f` |
| R11 输出根目录 | `E:\Writting\CoReviewer_BlindTest_20261129\PR3_EXECUTION_READY_R11`（运行前不存在，新建） |
| R10 Plan SHA | `8B260C4838AE568DC29AC47E10CC97D43D789A1F515174268E198B5DCE9CE`（本机核对一致） |
| R10 receipt SHA | `953BF3954902D61DA709B13C9E95BCB56276A1CAD66F0A21B24949BD40B9BEF6`（本机核对一致） |
| Round_01 三份输入 DOCX | Cover `9FBF54EB…`、Main `2C7F55B8…`、SI `BDD617FA…` |
| Coverage 文件 / 内部 SHA | `87EE3324…` / `EBECBB83…` |
| Round_01 快照 | 77 文件，运行前基线 |

---

## 2. 路径绑定（本轮核心）

最终 Plan 的文档路径逐项审计（`reports\path_audit.json`，44 targets）：

**输入路径全部为真实 Round_01 输入**：
- Cover Letter → `Round_01\input\Cover_Letter_Nature_Water.docx`
- Manuscript → `Round_01\input\art_file_water_WangChunli_clean.docx`
- SI → `Round_01\input\SI_water_WangChunli_clean.docx`
- 44/44 target 的 `input_file` 存在，且 SHA 与各自 `source_sha256` 一致（`inputs_ok=True`）。

**输出路径全部为 R11 新位置**：
- `PR3_EXECUTION_READY_R11\output\CoverLetter.R11.marked.docx`
- `PR3_EXECUTION_READY_R11\output\Manuscript.R11.marked.docx`
- `PR3_EXECUTION_READY_R11\output\SI.R11.marked.docx`
- 44/44 output 的父目录都是 R11\output（`outputs_in_r11=True`）；唯一输出 3 个；`output_dir_file_count=0`；无任何输出已存在、无输出指向 `Round_01\output`。

Coverage/Analysis/TXT 继续使用真实 Round_01 文件（只读）。

---

## 3. 映射生成与 Plan 校验

- 在 R11 intents 副本中清除 11 份陈旧显式 map；用产品正式 `build_auto_replacement_format_map(allow_dominant_replace_fallback=True)` 对**真实源 DOCX** 与原始 find/replace 重新生成 19 份 map。**未运行** `tools\fix_script_maps.py` 或 nearest-plain 逻辑。
- `REV-MT10-B[0]`：9 段 map，`[27,28) source_offset=27`；Run 证据：offset 26 = 普通 H Run ordinal 5 `[135,162)` 无 vertAlign；offset 27 = 下标 `2` Run ordinal 6 `[162,163)` vertAlign=subscript。
- 19/19 带 map target 通过正式 `validate_replacement_format_map_in_paragraph`（带真实 scoped authorized_ranges）；内存负向 26 副本被 `REPLACEMENT_FORMAT_MAP_SCRIPT_SOURCE_RUN_MISMATCH` 拒绝。
- 正式 CLI：`compile-plan` 30 revision items（exit 0）；`preflight-plan` 44/44 safe（exit 0）；`validate-plan` 授权后 `[VALID] 30 items / 44 targets`（exit 0）。
- 差异审计：相对 R10 Plan，map 变化 0、路径变化 44、意外语义变化 0；相对旧授权 Plan，map 变化 7（R9 已审计的官方再生）、路径变化 44、意外语义变化 0。find/replace/action/document identity/p_idx/operation_id/target_id/requirement refs/format operations 均无意外差异。

---

## 4. 新 receipt 签发与读回核验

由正式 `authorize-instruction-plan` 签发（exit 0），用户授权依据沿用 R10 已明确范围（正式重新授权，不含 Apply），并在 assessment review_notes 中记录 R11 仅做路径重绑定。

- 新 Plan：`PR3_EXECUTION_READY_R11\candidate\revision_plan.authorized.json`
  SHA-256 `7F7CCF72DD0A5F165A2D9E03EC1050AF0E270E49B84CF8BA5F11182AF516AC0F`
- 新 receipt：`PR3_EXECUTION_READY_R11\candidate\instruction_based_authorization.json`
  文件 SHA-256 `219FBA9BD7EED96222C1BC15F9787E50B80762EB9E26B870D72D2E25681F2223`
  内部 `authorization_sha256` `3D7F63B23EF1897802BEA17EDDCF157E4B91D48251EF9B14F0E0804EB23B615`
- receipt 状态 `authorized`、类型 `instruction_based_authorization`、44 targets、32 requirements。
- 绑定：`plan_sha256` 与新 Plan 文件 SHA 一致；`coverage_sha256=EBECBB83…`；instruction SHA `D544523B…`；三份真实输入 DOCX SHA 一致。
- 正式 verifier 读回 `validate_instruction_based_authorization(...)` → **`errors=[]`**；`validate-plan` 对授权后 Plan → VALID。

机器摘要：`reports\execution_package_summary.json`、`reports\path_audit.json`、`reports\plan_validation.json`。

---

## 5. 后续执行的准确参数路径（本轮未执行）

- 授权 Plan：`E:\Writting\CoReviewer_BlindTest_20261129\PR3_EXECUTION_READY_R11\candidate\revision_plan.authorized.json`
- receipt：`…\candidate\instruction_based_authorization.json`
- Coverage：`E:\Writting\CoReviewer_BlindTest_20261129\Round_01\instruction_coverage.json`
- instruction analysis：`Round_01\instruction_analysis.json`
- 新 Apply report 预定：`…\PR3_EXECUTION_READY_R11\reports\apply_report.json`
- 新 Marked 输出：`…\PR3_EXECUTION_READY_R11\output\{CoverLetter,Manuscript,SI}.R11.marked.docx`
- 新 Clean 预定：`…\PR3_EXECUTION_READY_R11\output\{CoverLetter,Manuscript,SI}.R11.clean.docx`

任何后续 Apply 必须另获用户明确授权；本轮只准备包，不运行。

---

## 6. SHA 审计与边界

- `reports\round01_before.json` / `round01_after.json`：Round_01 全部 **77** 文件，`changed=0`。
- 旧 R9/R10 目录、原授权 Plan/receipt 未改动；代码、测试、PR 代码分支、生产仓库未改动。
- 未执行 Apply/Clean/Verify/Final Gate；未生成任何 DOCX（R11\output 为空）；未上传完整 DOCX/Plan/receipt/正文。

---

## 7. 未通过 / 未完成事项

1. 真实 H2O DOCX 仍未修复；本轮只准备可执行授权包。
2. Apply 未获批准、未执行；需用户单独明确授权。
3. 不宣称 PR #3 可合并；PR 保持 Draft/Unmerged。

## 8. 最终判定

**PASS — execution package ready (not applied)**。真实输入路径、R11 新输出路径、30 items / 44 targets、19 项 map、H₂O 27、正式 receipt 及 verifier 全部通过；Round_01 77 项文件不变；完全未执行真实文档写入。等待用户单独批准 Apply。
