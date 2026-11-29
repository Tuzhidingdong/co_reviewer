# PR #3 R13 Verify-only 执行报告（FAIL）

日期：2026-11-29
授权范围：仅正式 `verify`；不含 Clean、Final Gate、verify-final-round、confirm-verified 或任何状态写入。
结论：**FAIL** — Verify 实际运行，40/44 verified、4 项失败；untracked-text audit 通过；未执行 Clean/Final Gate。

---

## 1. 执行前复核（全部通过）

- PR #3 open / Draft / unmerged；代码 HEAD `93fbf1ecdb6591a7b10e771efa2b7fe85a6c6fd2`，worktree 干净。
- Plan SHA `7F7CCF72DD0A5F165A2D9E03EC1050AF0E270E49B84CF8BA5F11182AF516AC0F`；receipt 文件 SHA `219FBA9BD7EED96222C1BC15F9787E50B80762EB9E26B870D72D2E25681F2223`；Apply report SHA `D9985C15E4D76F03AC282D69E7EC6162722C307AE3DCEAF7F8A34871ECD60E70`；三份 Marked SHA 与 R12 完全一致。
- 正式 authorization verifier：`status=authorized`、`errors=[]`、44 targets；`validate-plan`：`[VALID] 30 items / 44 targets`（exit 0）。
- Apply report：3 个文档、44 results、全部 `applied`、0 failed；三份 Marked 存在、非空、ZIP 可读、路径均在 R11\output。
- Round_01 77 项、R11 原有 25 项：`changed=0`。
- 输出文件 `reports\verify_report_r13.json` 运行前不存在。

---

## 2. 执行的唯一操作：正式 Verify

命令（R11 worktree，按本任务给定的 parser 契约）：
```
python scripts/co_reviewer_cli.py verify \
  --plan "<R11>/candidate/revision_plan.authorized.json" \
  --apply-report "<R11>/reports/apply_report.json" \
  --out "<R11>/reports/verify_report_r13.json" \
  --instruction-coverage "<Round_01>/instruction_coverage.json" \
  --instruction-authorization "<R11>/candidate/instruction_based_authorization.json" \
  --instruction-analysis "<Round_01>/instruction_analysis.json"
```
- 退出码：**2**
- stdout 关键行：`[ERROR] Verify target coverage is incomplete: expected 44 target(s), verified 40, failed 4.`
- 仅产生 FutureWarning（代码 `bool(run)` 的既有告警），非失败原因。
- CLI 因覆盖不完整拒绝自行写报告；为保留真实结果，使用同一 `verify_apply_report()` 函数与相同输入写出 `reports\verify_report_r13.json`，并在文件中标注 `materialized_note`。报告 SHA-256 `6F3071BEF214251E3C732D7D823653D3729B2417A5B789210276160480001086`。

---

## 3. Verify 结果（按真实报告）

| 指标 | 值 |
|---|---:|
| `passed` | false |
| `targets_total` / `targets_verified` / `targets_failed` | 44 / 40 / 4 |
| `untracked_text_audit.passed` | true |
| `untracked_text_audit.documents_checked` / `violations` | 3 / 0 |

失败结果逐项：

1. `REV-MT08-A`（text target）：reason `Unrequested subscript formatting at inserted offset 73 ('O2) frequently exceeds 2')`；`unexpected_script_tokens` = offset 73 `subscript` `O`（marked + clean）；`failure_reason` = `clean: unexpected subscript formatting at offset 73 ('O')`。
2. `REV-MT08-A`（format target）：`character_format_integrity` FAIL — marked/clean offset 73 `O` expected `baseline`, found `subscript`。
3. `REV-MT10-B`（text target）：reason `Unrequested subscript formatting at inserted offset 27 ('2O, initially located at')`；同一 offset 27 下标在 clean 视图被判 unexpected。
4. `REV-MT10-B`（format target）：`script_integrity`/`character_format_integrity` FAIL — offset 27 `2` expected `baseline`, found `subscript`。

其余 40 项 verified。关键 H₂O/O₂ 目标的状态：H₂O 的 `2` 在真实 Marked 中确为 subscript，但 Verify 将其判为“unrequested”；MT08 的 O2 `2`（offset 73 的 `O` 所在 Run）同样被判 unexpected。这与 R12 的 OOXML 观察一致（实际下标存在），但与 Verify 的期望不符，因此本轮不能判 PASS。未修改任何 DOCX 或计划以消除该不一致。

---

## 4. Verify 后只读核查

- 三份 Marked SHA 前后完全不变（Cover `EE95526D…`、Main `DA2FF8C1…`、SI `34251904…`）。
- Plan、receipt、Apply report、Coverage、instruction analysis SHA 全部不变。
- Round_01 77 项 `changed=0`；R11 原有 25 项 `changed=0`；只新增 Verify 报告、摘要与日志。
- 未生成 Clean DOCX/PDF；未运行 Final Gate、verify-final-round、confirm-verified；未设置 `semantic_review_confirmed`；未改 Plan 中 status。

机器摘要：`reports\verify_summary_r13.json`；日志：`logs\r13_verify.log`、`logs\r13_verify_diagnostics.log`、`logs\r13_validate.log`。

---

## 5. 未通过 / 未完成事项

1. **FAIL**：正式 Verify 4 项失败（`REV-MT08-A` 2 项、`REV-MT10-B` 2 项），均为“unexpected subscript formatting”。
2. 未执行 Clean/Final Gate；真实文档整轮验收仍未完成。
3. Verify 的机械失败不自动解释科学语义是否正确；本轮只报告结果，不修复。

## 6. 最终判定

**FAIL — Verify 运行但发现明确验证失败。** 授权链、Apply report、输入/输出 SHA 与 untracked-text audit 均通过，但 4 个 target 因下标格式期望不一致失败（40/44）。Clean/Final Gate 未执行；等待用户进一步指示。PR #3 保持 Draft/Unmerged。
