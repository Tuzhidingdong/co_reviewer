# PR #3 R10 正式重新授权报告（PASS — formally reauthorized）

日期：2026-11-29
结论：**PASS — formally reauthorized**。已由正式 CLI 签发新的 `instruction_based_authorization` receipt 并通过正式 verifier 读回核验；真实 H2O DOCX **未修复**，未执行 Apply/Clean/Verify/Final Gate。

---

## 1. 基线与授权依据

| 项 | 结果 |
|---|---|
| PR #3 | open / Draft / unmerged |
| 代码 HEAD | `93fbf1ecdb6591a7b10e771efa2b7fe85a6c6fd2`（R10 worktree 干净） |
| PR base | `abf5a7fb229dcb6d14f8a3435f478b3aca5aba3f` |
| R9 报告 SHA | `A140CD3F3689CC78E9AE98C702F06BC1970A1F3D0AC1184AF91DE3217668C7CF`（一致） |
| 原授权 Plan SHA | `2393946658bd34f78957939abaae488f1992557832f9a770aaef8b8fab4fc600` |
| 原 receipt SHA | `DD75A51B86E3D2C57298168A578B47001BF7A14126276CCB6D1933DF8552CAAF` |
| 原 Manuscript SHA | `2C7F55B85721F1F73ACF300E25367BDCC202E25F9AD3FEB3E5CF0205C0DFA051` |
| 原 intents SHA | `8A347990BDB17ACEE23D9AC15477A8ED683137463CB710BD829CCAC2D8249BF1` |
| 原 Coverage 文件 SHA | `87EE3324C161D43D2CD00B764C783C92D3FEAA5C7B6F20095293BA6097ACCFB5` |
| Coverage 内部 `coverage_sha256` | `EBECBB83CAB8A54F77EC0DED2E6CA54EDD2F52682D7B6B9774420F622447454B`，与旧 receipt 绑定值一致 |
| 旧授权链校验 | `validate_instruction_based_authorization(...)` → `errors=[]` |

R4 曾记录的 Coverage “不一致”是 R3 Markdown 中的过期值 `2AE471F9…`；真实文件与旧 receipt 绑定一致，不构成阻断。

**用户授权依据**：2026-11-29 用户明确回复“授权”，范围仅为正式重新授权；不包含 Apply/Clean/Verify/Final Gate。该依据已写入本轮 assessment 的 `review_notes`，未伪造人工签名。

---

## 2. 正式 Plan 生成与校验

- 从真实 Round_01 输入复制到 R10 候选目录；原始 `Round_01` 全程只读。
- 在 R10 intents 副本中清除 11 份陈旧显式 map；用产品正式 `build_auto_replacement_format_map(allow_dominant_replace_fallback=True)` 对真实源 DOCX 段落与原始 find/replace 重新生成 19 份 map。**未运行** `tools\fix_script_maps.py` 或任何 nearest-plain 重定位逻辑。
- `REV-MT10-B[0]` 官方输出：9 段，`[27,28) source_offset=27`；offset 26 = 普通 `H` Run（ordinal 5，`[135,162)`，无 `vertAlign`），offset 27 = 下标 `2` Run（ordinal 6，`[162,163)`，`vertAlign=subscript`）。
- 正式 CLI：`compile-plan` → 30 revision items / 44 targets（exit 0）；`preflight-plan` → **44/44 safe**（exit 0）；`validate-plan` → `[VALID] 30 revision item(s); 44 target(s)`（exit 0）。
- 语义校验：19 个带 map 的 target 全部通过（19 PASS / 0 FAIL，带真实 scoped authorized_ranges）；内存负向副本把 H₂O 改为 26 → `REPLACEMENT_FORMAT_MAP_SCRIPT_SOURCE_RUN_MISMATCH` 拒绝。
- 与旧授权 Plan 字段级差异：`UNEXPECTED_SEMANTIC_CHANGE = 0`；`EXPECTED_MAP_REGENERATION = 7`；`EXPECTED_CANDIDATE_ISOLATION = 44`（输入/输出路径指向 R10 副本）；`EXPECTED_RECOMPILE_ARTIFACT = 0`。无 find/replace/action/document/p_idx/operation_id/target_id/需求绑定/格式操作的意外变化。

机器证据：`reports\map_generation.json`、`reports\plan_validation.json`、`reports\preflight_report.json`。

---

## 3. 新 receipt 签发与读回核验

正式命令：
```
python scripts/co_reviewer_cli.py authorize-instruction-plan \
  --plan <R10>/candidate/revision_plan.r10.json \
  --instruction-coverage <R10>/candidate/instruction_coverage.json \
  --assessment <R10>/candidate/assessment.draft.json \
  --out-plan <R10>/candidate/revision_plan.authorized.json \
  --out-authorization <R10>/candidate/instruction_based_authorization.json \
  --instruction-analysis <R10>/candidate/instruction_analysis.json
```
- 退出码 **0**；输出 `[AUTHORIZED TARGETS] 44`，`[AUTHORITY] Machine authorization from explicit author instruction; not represented as human approval.`
- 本机新 Plan 完整路径：`E:\Writting\CoReviewer_BlindTest_20261129\PR3_FORMAL_REAUTHORIZATION_R10\candidate\revision_plan.authorized.json`
  SHA-256：`8B260C4838AE568DC29AC47E10CC97D43D789A1F515174268E198B5DCE9CE`
- 本机新 receipt 完整路径：`E:\Writting\CoReviewer_BlindTest_20261129\PR3_FORMAL_REAUTHORIZATION_R10\candidate\instruction_based_authorization.json`
  文件 SHA-256：`953BF3954902D61DA709B13C9E95BCB56276A1CAD66F0A21B24949BD40B9BEF6`
  内部 `authorization_sha256`：`C523342499FD21D970871D6F3D430748059816892F8612EC601F03D6131BE6E3`
- receipt 字段：`authorization_type=instruction_based_authorization`、`status=authorized`、`issued_by=Co_Reviewer automated instruction-scope policy`、`authorized_at_utc=2026-11-29T11:47:03.429676+00:00`、44 targets、32 requirements。
- 绑定核验：`plan_sha256` = 新 Plan 文件 SHA；`coverage_sha256` = Coverage 内部 SHA；`coverage_file_sha256` = Coverage 文件 SHA；`source_instruction` 指向真实 TXT 且 SHA 一致；3 份输入 DOCX SHA 一致；`authorized_targets=44`、`authorized_requirement_ids=32`。
- 正式 verifier 读回：`validate_instruction_based_authorization(...)` → **`errors=[]`**，状态为 `authorized`（不是 eligible/preview）。
- 旧 Plan 与旧 receipt 原样保留（SHA 见 §1）；未覆盖、重命名、移动或删除。

机器摘要：`reports\authorization_summary.json`（仅哈希、计数、offset/Run 元数据，不含 receipt/Plan 正文）。

---

## 4. SHA 审计与写入边界

- `reports\round01_before.json` / `round01_after.json`：Round_01 全部 **77** 个文件逐一重算，**changed = 0**。
- 未执行 Apply、Clean、Verify、Final Gate；未生成或修改任何真实 Marked/Clean DOCX。
- 未修改代码、测试、Skill、配置、PR 代码分支或生产仓库；未改 PR 状态；PR #3 仍 Draft/Unmerged。

---

## 5. 未通过 / 未完成事项

1. 真实 H2O DOCX **仍未修复**；新授权只提供正确的授权链，Apply 需另行派单批准。
2. 新 receipt 绑定的是 R10 隔离副本路径；后续真实 Apply 需由正式流程在真实工作区按其授权要求执行，本轮不代做。
3. receipt 为机器授权记录，按设计不描述为人工签名；用户授权依据仅写入 assessment 的 review_notes。

## 6. 最终判定

**PASS — formally reauthorized。** 官方 helper 在真实原始输入上产出 `source_offset=27`；compile/preflight/语义校验/正式 verifier 全部通过；新 Plan 与新 receipt 真实签发且 SHA 绑定一致；旧授权与 Round_01 77 项文件未变；完全未执行真实文档写入。PR #3 保持 Draft/Unmerged。
