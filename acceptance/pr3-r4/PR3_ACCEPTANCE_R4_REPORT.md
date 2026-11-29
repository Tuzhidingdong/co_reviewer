# PR #3 R4 真实 Apply 闭环验收报告（FAIL）

日期：2026-11-29
任务来源：PR #3 issue comment `issuecomment-7251572629`
结论：**FAIL** — 真实 Apply、Verify、Final Gate 均成功执行并通过机械检查，但**新 Marked/Clean 中 H2O 的数字 `2` 仍不是下标**，未满足 PASS 条件。

---

## 1. 基线与前置完整性

| 项 | 结果 |
|---|---|
| PR #3 | GitHub API：`open`、`draft=true`、`merged=false`，head `5c9c49d091badf7196726863eaac6e81f3823541`，base `abf5a7f` |
| R2 报告 | `PR3_ACCEPTANCE_R2\PR3_ACCEPTANCE_R2_REPORT.md` SHA-256 `E569DE411ADFB309C84B5051F815EE53318E7BF9E822A9A26F96D50D6073A0FD`，一致 |
| R3 工作记录 | 本地 R3 报告 SHA `97F89F03DE791B23941FDF48E7BE4126FE40E11C74FB3B9C764C19D75A238BD8`；`original_hashes_before.json` SHA `B102ADE3D95FEAE6473BDB7545AD6F12F778DE2F9857E36BEB71AE6DC8645A50` |
| R4 工作树 | `E:\Writting\CoReviewer_BlindTest_20261129\repo_pr3_acceptance_r4`，HEAD `5c9c49d…`，分支 `fix/verify-script-map-alignment-20261129`，`git status --porcelain` 空 |
| 真实授权工作区 | `E:\Writting\CoReviewer_BlindTest_20261129\Round_01`（未误用 `repo\Round_01`） |
| 未改动 | R1/R2/R3 工作树、原盲测 `repo`、`E:\skills_maker\Co_reviewer` |

### Coverage SHA 争议解决（按 comment 要求重算）
- 当前 Coverage 文件 `Round_01\instruction_coverage.json` 用仓库函数 `instruction_coverage_sha256()` 重算 = `ebecbb83cab8a54f77ec0ded2e6ca54edd2f52682d7b6b9774420f622447454b`。
- 文件自身声明 `coverage_sha256` = 同值；原始授权 receipt `instruction_based_authorization.json` 的 `coverage_sha256` = 同值。
- `validate_instruction_based_authorization(...)` 返回 `errors=[]`，授权校验通过。
- R3 Markdown 中的 `2ae471f918f16302f6914470aa45204c73a8a81d53189b1ec5ba5cdedd6a6cd0` 是**过期记录**（来自更早期 Coverage 版本）；R3 的 `authorization_chain.json` 记录的 `ebecbb83…` 才是正确值。未修改 Coverage 或 receipt。

### Apply 前文件 SHA（移动前）
- 36 项 R3 快照逐项重算：`mismatches=0`。
- Plan `2393946658bd34f78957939abaae488f1992557832f9a770aaef8b8fab4fc600`；receipt `dd75a51b86e3d2c57298168a578b47001bf7a14126276ccb6d1933df8552caaf`；三份源输入 SHA 与 comment 指定一致。

---

## 2. 旧 Marked 备份（唯一允许的 Round_01 移动）

备份目录：`PR3_ACCEPTANCE_R4\backup\old_marked\`（新建且为空）。移动后逐项核对：

| 文件 | 备份 SHA = 预期 | 原授权输出路径已释放 |
|---|---|---|
| `CoverLetter.marked.docx` | ✔ `5447890D…CFB781` | ✔ |
| `Manuscript.marked.docx` | ✔ `AA7D1C9F…38B` | ✔ |
| `SI.marked.docx` | ✔ `31AB68F3…6E7` | ✔ |

旧 Clean、历史 Apply/Verify/Final Gate 报告、原始输入、Plan、Coverage、receipt 均未移动或改动。

---

## 3. 真实 Apply（仅执行一次）

命令（R4 worktree，原 author/flags，仅 `--report` 改为 R4 新路径）：
```
python scripts/co_reviewer_cli.py apply \
  --plan "E:\Writting\CoReviewer_BlindTest_20261129\Round_01\revision_plan.instruction_authorized.json" \
  --author "Co_Reviewer Blind Test Agent" \
  --report "E:\Writting\CoReviewer_BlindTest_20261129\PR3_ACCEPTANCE_R4\reports\apply_report.json" \
  --instruction-coverage "...\Round_01\instruction_coverage.json" \
  --instruction-authorization "...\Round_01\instruction_based_authorization.json" \
  --instruction-analysis "...\Round_01\instruction_analysis.json"
```
- 退出码：**0**
- stdout：`[DONE] CoverLetter.marked.docx: 7/7 edits`、`[DONE] Manuscript.marked.docx: 32/32 edits`、`[DONE] SI.marked.docx: 5/5 edits`、`[STATE] Execution record saved: 30 revision item(s) applied; authorized Plan unchanged.`
- 日志：`PR3_ACCEPTANCE_R4\logs\apply.log`
- Apply report：3 个文档条目、44 个 target 全部 `status=applied`；`authorized_plan_sha256` 与 receipt 一致；输出文件存在且 ZIP 可打开（后续 Clean/Verify 成功读取）。
- Plan SHA 前后不变（`23939466…`），未改 Plan/output_file/fingerprint/授权。

新 Marked SHA：
- CoverLetter `3F88A74768C92B85A83F0537F73AA3F5ABC494BB17CC0CFED99DBBD5DF59C6A3`
- Manuscript `8433B1B5F42D803A72264729654E721FECDDCE10A4C056DEE115569960A9142C`
- SI `4409B71BDB62B81B0492CD567F8D891FCBEC3AB92B869175087F597A2F668A0D`

三个新 Marked 与旧备份 SHA 均不同；差异来自重新 Apply 生成的修订记录/格式属性，**不等于** H2O 修复（见 §5）。

---

## 4. 新 Clean

命令：`compile-clean-from-marked --marked <R4 新 Marked> --out <R4 clean> --report <R4 report> --apply-report <R4 apply_report>`，3/3 退出码 0。日志：`logs\clean_*.log`。

| 文档 | 新 Clean SHA | 与旧 Clean 相同？ |
|---|---|---|
| CoverLetter | `F24EA442249316B2EA98AF5F0DE937832B5F4AB1A259D443CF72D8136FCBA9B3` | 是 |
| Manuscript | `EFB983B7A8CB29A9F84D91E5A2438CFB7B14F2A6F4B0C2A622E1D31D91ACC858` | 是 |
| SI | `820D05125213263030B71CBF8B5E98ABC7C114E729CEBCFDFB554FBFAF7994215` | 是 |

旧 Clean 未被覆盖（仍在 `Round_01\output\*.clean.docx`，SHA 不变）。新 Clean 与旧 Clean 字节相同，说明本轮 Apply 没有改变 Clean 视图中的有效格式。

---

## 5. 真实格式核查（FAIL 依据）

### 5.1 H2O 下标（Manuscript p_idx=28，insert revision id 50）
源 Run：find 内索引 27 的 `2` 为 `vertAlign=subscript`；但该 Plan 目标 map 段 `[27,28)` 的 `source_offset=26` 指向 find 内索引 26 的普通 `H` Run（段落绝对偏移 135–162，无 `vertAlign`），不是下标 `2` Run（162–163）。

新 Marked 的 `w:ins id=50` Run 证据：

| replacement offset | 文本 | vertAlign |
|---:|---|---|
| 27–28 | `2`（H2O） | **baseline（未恢复下标）** |
| 59–61 | `-1` | superscript |
| 134–136 | `-1` | superscript |

新 Clean 对应 `2` Run 同样为 baseline。R2 合成端到端测试 `test_long_mapped_segment_restores_only_source_script_token` 使用**正确指向下标 Run 的 map**（`source_offset=old.index("2")`）时能通过并只恢复该 `2`；本真实 Plan 的 map 偏移错位一位，因此新 Apply 的 provenance-constrained 对齐不产生该下标，也没有显式 Pass-2 操作覆盖它。

**结论：真实文档的 H2O 下标未被修复，FAIL。**

### 5.2 O2 / 20 重复数字（CoverLetter p_idx=8，insert revision 13；Manuscript p_idx=24，insert revision 26）
- CoverLetter：offset 29–30 `2`（O2）= subscript；`20` 的 `2` 位于基线 Run `[30,77)`（`translational speeds frequently exceed 20 Å ps`），vertAlign=baseline；`−1`（77–79、130–132、193–195、296–298、313–315）与 `Å²` 的 `2`（189–190、309–310）为 superscript。作用范围正确。
- Manuscript：offset 63–64 与 74–75 的 O2 `2` = subscript；`20` 位于基线 Run `[75,103)`；`ps-1` 的 `-1` 为 superscript。作用范围正确。
- 该项通过，但不能抵消 H2O 失败。

### 5.3 文本 / Track Changes 完整性
- 44/44 Verify PASS；`untracked_text_audit.violations=0`；三段 Marked 均可由 Clean 编译器成功接受修订。
- 未发现丢字、重复、错位或 Track Changes 结构损坏的证据。
- MT11 Path B（reference transaction）在本真实 Plan 中不存在对应目标：**不适用**；R2 的 `test_path_b_full_lifecycle_and_real_docx_output` 已 PASS，本轮未重跑。

---

## 6. 新产物 Verify

命令：与 R2 原始 Verify 相同参数，`--apply-report` 指向 R4 新报告、`--out` 指向 R4 新报告文件。
- 退出码：**0**
- 输出：`[VERIFY] 44/44 targets verified; 0 failed.`、`[UNTRACKED TEXT AUDIT] 3 document(s) checked; 0 untracked-text violation(s).`
- 报告：`PR3_ACCEPTANCE_R4\reports\verify_report.json` SHA `4BE808CC1DB59BD0503E1086DA14D81C5338A9A299C281532ACC81DFF3D0DB9A`
- 日志：`logs\verify.log`

| Target | status | format_integrity | script_integrity | lost / unexpected |
|---|---|---|---|---|
| `REV-CL04-A` | verified | PASS | PASS | 0 / 0 |
| `REV-MT08-A` | verified | PASS | PASS | 0 / 0 |
| `REV-MT10-B` | verified | PASS | PASS | 0 / 0 |

**关键说明**：Verify 的 PASS 不代表 H2O 下标已恢复。由于该 map 段 `source_offset` 选中普通 Run，`mapped_script_alignments()` 不产生 offset 27 的下标期望，因此实际 baseline 不被判失败。机械检查通过但真实格式要求未满足。

---

## 7. Final Gate

为避免在 `Round_01\output` 生成新 PDF，Marked 使用 R4 `docs\` 下逐字节副本，Clean 使用 R4 新文件；参数/角色与 R2 原 Gate 一致。

- 退出码：**0**
- `status=PATCH_READY`、`verdict=READY`、`scope=patch`、`round_status=NOT_VERIFIED`
- `failed=0`、`manual_fallback=0`、`quality_status=PASS`、`pdf_render_status=PASS`
- `blockers=[]`
- gates：全部 PASS（`instruction_coverage`、`verify`、`instruction_lifecycle`、`character_format_integrity`、`format_operation_contract`、`docx_quality`、`word_com_pdf`、`zero_silent_fallback`）
- 报告：`reports\final_gate_report.json` SHA `AFA818359E6E9C22E64AF91B404753AF6CF97700D5B7F95AB1ACCEE99E8557C0`；`final_gate_report.md` SHA 另见文件
- 日志：`logs\final_gate.log`
- 未执行 `confirm-verified`，未声称 `ROUND_COMPLETE`。

---

## 8. SHA 审计

R3 原始快照 36 项：
- 获准移动并重生成的 3 个旧 Marked：备份 SHA 全部与预期一致，原路径已由新 Marked 占据，新 SHA 与旧不同（§3）。
- 其余 **33 项前后 SHA 完全一致**（`other_changed=0`）：包括三份源输入、Plan、Coverage、receipt、旧 Clean、历史 Apply/Verify/Final Gate 报告、PDF 和既有诊断报告。
- 新 Clean SHA 与旧 Clean 相同（§4）。
- Apply/Verify/Gate 报告 SHA 见 §3/§6/§7。

机器可读对照：`PR3_ACCEPTANCE_R4\github_sha_audit.json`（仅哈希/路径，无正文）。

---

## 9. 测试策略

按 comment §6，HEAD 与 R2 报告 SHA 一致，直接复用 R2 测试证据，**未在 R4 重跑全量/定向**：定向 7 文件 78/78 PASS；全量 778 项仅 3 项基线既有失败，无新增失败。本轮只执行真实 Apply/Clean/Verify/Final Gate 必需命令。

---

## 10. 未通过 / 未完成事项

1. **FAIL**：真实新 Marked/Clean 的 H2O `2` 仍为 baseline，未满足 PASS 条件；根因是原 Plan 的 `MT10-B` map `source_offset=26` 指向普通 `H` Run，而非下标 `2` Run。
2. Verify 44/44 与 Final Gate READY 通过，但未能检出上述真实格式缺失；不应以机械 gate 通过替代真实格式验收。
3. 未修改 Plan/授权/map 以修复该问题（本任务禁止）；未重新执行 Apply；PR #3 保持 Draft。
4. MT11 真实 true-doc Path B：不适用（无对应目标）。

## 11. 最终判定

**FAIL — 真实 Apply 已执行，但格式验收失败。** Apply/Clean/Verify/Final Gate 全部机械成功，唯一决定性失败是 H2O 数字 `2` 未恢复下标；旧 Marked 已完整备份，33 项其余原始文件保持不变。
