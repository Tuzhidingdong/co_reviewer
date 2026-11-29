# PR #3 R9 H2O 重新授权候选包生成报告（PASS — candidate only）

日期：2026-11-29
结论：**PASS — candidate ready for user review**。已用产品正式 helper 生成正确 map，候选 Plan 通过 compile/preflight/语义校验，原始 `Round_01` 全部不变。**未签发新授权、未执行真实 Apply/Clean/Verify/Final Gate，PR #3 仍 Draft/Unmerged。**

---

## 1. 基线与隔离

| 项 | 结果 |
|---|---|
| PR #3 | open / Draft / unmerged |
| 代码 HEAD | `93fbf1ecdb6591a7b10e771efa2b7fe85a6c6fd2`（clone `repo_pr3_reauth_candidate_r9`，工作区干净） |
| 真实工作区 | `E:\Writting\CoReviewer_BlindTest_20261129\Round_01` |
| 候选目录 | `E:\Writting\CoReviewer_BlindTest_20261129\PR3_REAUTH_CANDIDATE_R9\candidate\` |
| 原始快照 | `reports\round01_before.json`：77 个文件 SHA-256 |
| 关键原始 SHA | Plan `23939466…`；receipt `dd75a51b…`；源 Manuscript `2c7f55b8…`；intents `8a347990…` |

所有写操作仅发生在候选目录与 R9 报告目录；未改写、移动或删除 Round_01 任何文件。

---

## 2. 官方 map helper 生成结果（非手工 26→27）

- 先尝试只移除 `REV-MT10-B` 的显式 map 后 compile：被另一份陈旧显式 map 阻断（`MT08` offset 73 语义错位）。
- 随后在**候选 intents 副本**中移除全部 11 份显式 map，使用产品正式 `build_auto_replacement_format_map(allow_dominant_replace_fallback=True)`（`scripts/co_reviewer/document_engine.py`，经候选 harness 调用）按真实候选 DOCX 段落与原始 find/replace 重新生成。
- **未运行** `tools\fix_script_maps.py`，未运行任何 nearest-plain/nearest-ordinary-Run 重定位逻辑。
- `REV-MT10-B[0]` 官方输出：9 段，`[27,28) source_offset=27`；offset 集合 `[0,27,28,59,61,134,136,162,166]`，规范化 map SHA `7cc44d5526a9…`。
- Run 证据（`reports\candidate_run_evidence.json`）：源段落 `p_idx=28`，find 起点 135；offset 26 = Run ordinal 5 `[135,162)`、`vertAlign` 缺失（普通 `H`）；offset 27 = Run ordinal 6 `[162,163)`、`vertAlign=subscript`（数字 `2`）。
- 旁证：`Round_01\evidence\failed_authorization_02\revision_plan.instruction_authorized.json`（SHA `c38f0d2b…`）中该段也为 27；仅作历史旁证，**未复制旧 receipt 作为新授权**（候选目录中旧文件重命名为 `reference_old_authorization.json`）。

机器证据：`reports\candidate_map_generation.json`、`reports\candidate_run_evidence.json`。

---

## 3. compile / preflight / 语义校验

| 步骤 | 命令要点 | 退出码 | 结果 |
|---|---|---:|---|
| compile-plan | 候选 intents + 候选 coverage/analysis → `candidate\revision_plan.candidate.json` | 0 | 30 revision items |
| preflight-plan | 候选 Plan → `reports\preflight_report.json` | 0 | **44/44 targets safe** |
| 语义校验 | 对候选 Plan 全部 19 个带 map 的 target 调用正式 `validate_replacement_format_map_in_paragraph`（带真实 scoped authorized_ranges） | — | **19 PASS / 0 FAIL** |
| 负向副本 | 内存副本中仅把 `[27,28)` 改为 26 | — | **REJECTED**：`REPLACEMENT_FORMAT_MAP_SCRIPT_SOURCE_RUN_MISMATCH: replacement offset 27 aligns to source offset 27 (subscript)…` |

机器结果：`reports\candidate_validation.json`。

---

## 4. 候选 Plan 与现授权 Plan 字段级差异

`reports\candidate_validation.json` 的 `diff_summary`：

| 类别 | 数量 | 说明 |
|---|---:|---|
| UNEXPECTED_SEMANTIC_CHANGE | **0** | find/replace/action/document/p_idx/operation_id/target_id/需求绑定/格式操作/契约均无意外变化 |
| EXPECTED_MAP_REGENERATION | 7 | 用官方 helper 重新生成的 mixed-format map（含 MT10-B 的 26→27 修正） |
| EXPECTED_CANDIDATE_ISOLATION | 44 | 输入/输出路径改为候选目录副本 |
| EXPECTED_RECOMPILE_ARTIFACT | 0 | preflight fingerprint 未发生意外变化 |

逐条 diff 已机器可读保存；无不明语义差异，因此不触发 BLOCKED。

---

## 5. 授权预览（未签发）

候选目录中生成 `instruction_authorization_assessment.candidate.json`（`status=eligible`，绑定候选 preflight Plan SHA、coverage SHA、source SHA、全部 requirement/target refs，问题列表为空）。**没有**生成或签发 `instruction_based_authorization` receipt；旧 receipt 仅作只读参考并已改名。该候选包**未获用户批准**，不得当作重新授权。

---

## 6. SHA 审计

`reports\round01_after.json`：对 `round01_before.json` 中全部 **77** 个 Round_01 文件逐一重算，**changed=0**。原始 Plan、receipt、intents、Coverage、源 DOCX、Marked/Clean、历史报告与备份均未变化。

---

## 7. 未通过 / 未完成 / 边界

1. 本轮只生成候选包；**未重新授权**、未执行真实文档 Apply/Clean/Verify/Final Gate，不声称真实 H2O 已修复。
2. 候选 Plan 的输入/输出路径指向隔离副本，若用户批准后续真实重授权，需要由正式流程在真实工作区重新生成并签署 receipt；本候选不能直接替换现有授权。
3. 7 份 map 再生属预期变化，已逐项审计；无其他语义差异。
4. PR #3 保持 Draft / Unmerged；本轮未提交代码、未推送 PR 分支。

## 8. 最终判定

**PASS — candidate ready for user review。** 官方 helper 自动产出正确 `source_offset=27`，候选 Plan 通过 compile/preflight/语义校验，26 被正确拒绝，无未解释语义差异，原始 77 项文件 SHA 全部不变。仅供用户审阅，不构成重新授权或真实文档验收。
