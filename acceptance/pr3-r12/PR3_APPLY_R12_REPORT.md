# PR #3 R12 Apply-only 执行报告（PASS — Apply completed）

日期：2026-11-29
授权范围：用户 2026-11-29 明确回复“授权”，**仅**批准使用 R11 已验收授权包执行 Apply 并生成 3 份新 Marked；不含 Clean/Verify/Final Gate。
结论：**PASS — Apply completed**。三份新 Marked 生成并可读，44/44 target applied，H₂O 下标正确且无扩散，Round_01 77 项未变。Clean/Verify/Final Gate **未执行**。

---

## 1. 执行前复核（全部通过）

- PR #3：open / Draft / unmerged；代码 HEAD `93fbf1ecdb6591a7b10e771efa2b7fe85a6c6fd2`，worktree 干净。
- 授权 Plan SHA `7F7CCF72DD0A5F165A2D9E03EC1050AF0E270E49B84CF8BA5F11182AF516AC0F`；receipt 文件 SHA `219FBA9BD7EED96222C1BC15F9787E50B80762EB9E26B870D72D2E25681F2223`，内部 `authorization_sha256` `3D7F63B23EF1897802BEA17EDDCF157E4B91D48251EF9B14F0E0804EB23B615`。
- 正式 verifier 读回 receipt：`status=authorized`、`errors=[]`、44 targets。
- `validate-plan`：`[VALID] 30 revision item(s); 44 target(s)`（exit 0）。
- `preflight-plan` 在**授权 Plan 的只读副本**上运行（避免写回 R11 授权文件）：44/44 safe；授权 Plan SHA 前后不变。
- 路径审计：44 target 输入全为真实 `Round_01\input\` 文件且 SHA 匹配；3 个 Marked 输出唯一、位于 R11\output、父目录为空。
- Round_01 77 项 SHA 与 R11 基线一致（`changed=0`）；R11 控制文件快照 25 项。

---

## 2. 执行的唯一操作：Apply

正式 CLI（R11 worktree）：
```
python scripts/co_reviewer_cli.py apply \
  --plan "<R11>/candidate/revision_plan.authorized.json" \
  --author "Co_Reviewer Blind Test Agent" \
  --report "<R11>/reports/apply_report.json" \
  --instruction-coverage "<Round_01>/instruction_coverage.json" \
  --instruction-authorization "<R11>/candidate/instruction_based_authorization.json" \
  --instruction-analysis "<Round_01>/instruction_analysis.json"
```
- 退出码：**0**
- stdout：`[DONE] CoverLetter.R11.marked.docx: 7/7 edits`、`[DONE] Manuscript.R11.marked.docx: 32/32 edits`、`[DONE] SI.R11.marked.docx: 5/5 edits`、`[STATE] Execution record saved: 30 revision item(s) applied; authorized Plan unchanged.`
- Apply report：`reports\apply_report.json`，SHA-256 `D9985C15E4D76F03AC282D69E7EC6162722C307AE3DCEAF7F8A34871ECD60E70`；3 个文档条目、44 results、全部 `status=applied`、0 failed。

新 Marked 产物：

| 文件 | 大小 | SHA-256 | targets |
|---|---:|---|---:|
| `output\CoverLetter.R11.marked.docx` | 27,143 | `EE95526D36DA4BCF23C7AFF49BF8D7900FD025A0A40982E71652B1CACF2C2` | 7/7 applied |
| `output\Manuscript.R11.marked.docx` | 4,482,296 | `DA2FF8C150D34E1318367E4D7A3E2D54D34BE45CF85EC49DC6CB4F09EEDA9CF5` | 32/32 applied |
| `output\SI.R11.marked.docx` | 5,002,603 | `342519040380E89CAA725DA5034FFD0948A6932850F4E06FC59A1EC1F76F8C11` | 5/5 applied |

三份均可由 ZIP 正常读取（`testzip() is None`），非空，且全部位于 R11\output；无输出写入 `Round_01\output`。

---

## 3. 新产物的只读格式检查

### H₂O（Manuscript p_idx=28，新插入 revision id 50）
OOXML `w:ins id=50` 的 Run 边界与 `w:vertAlign`：

| replacement offset | 文本 | vertAlign |
|---:|---|---|
| `[0,27)` | 句首普通文本（含 H） | 无（baseline） |
| **`[27,28)`** | **`2`（H2O）** | **subscript** |
| `[28,59)` | `O, initially located at 1697 cm` | 无 |
| `[59,61)` / `[134,136)` | `-1` | superscript |

结论：H₂O 的 `2` 已被正确恢复为下标；相邻普通文本未被扩展为下标；`cm-1` 的上标保留。

### O2 / 20 重复数字范围
- CoverLetter `REV-CL04-A`（insert id 13）：offset 29 的 O2 `2` = subscript；offset 70 的 `20` 的 `2` = baseline；offset 77 的 `−1` = superscript；offset 189 的 `Å²` 的 `2` = superscript。
- Manuscript `REV-MT08-A`（insert id 26）：offset 63、74 的 O2 `2` = subscript；offset 75 的 `20` 的 `2` = baseline；offset 103 的 `-1` = superscript。

未发现格式扩散或错位。

---

## 4. 范围与 SHA 审计

- Round_01 全部 **77** 文件重新哈希：`changed=0`。
- R11 运行前 25 个文件全部未变（`changed=0`）；仅新增 12 项：3 份 Marked、Apply report、R12 日志、只读检查日志、Apply 前快照与 preflight 副本。
- 未修改 Plan、receipt、Coverage、analysis、intents 或授权状态；未改代码、测试、PR 分支、生产仓库。
- 未生成 Clean DOCX、未运行 Verify 或 Final Gate、未生成任何验证报告或最终门状态。

机器摘要：`reports\apply_summary.json`；日志：`logs\r12_apply.log`、`logs\r12_readonly_checks.log`、`logs\r12_o2_20_check.log`、`logs\r12_preflight_copy.log`、`logs\r12_validate.log`。

---

## 5. 未通过 / 未完成事项

1. **未执行** Clean、Verify、Final Gate；本轮不宣称整轮或真实文档验收完成。
2. 未生成 Clean 文档或 PDF；三份 Marked 仅完成文件/格式只读检查。
3. PR #3 仍 Draft / Unmerged；本轮不构成合并批准。

## 6. 最终判定

**PASS — Apply completed。** 仅执行了用户授权的 Apply；三份新 Marked 可读且目标全部 applied；H₂O 下标正确、O2/20 无扩散；原始 77 项文件未变。Clean/Verify/Final Gate 尚未执行，等待用户进一步指示。
