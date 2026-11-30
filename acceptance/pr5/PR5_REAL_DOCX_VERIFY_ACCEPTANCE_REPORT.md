# PR #5 — real-DOCX Verify-only acceptance (PASS)

日期：2026-11-30
角色：**tester only**；范围：**仅正式 Verify**，不执行 Apply / Clean / verify-final-round / confirm-verified / Final Gate / 语义审批。
结论：**PASS — 44/44 targets verified, 0 failed; untracked-text audit 3 documents / 0 violations.**
代码 HEAD：`f71975814081eee101107d53a629ff8f9ced34fb`（PR #5 `feat/paragraph-insert-reference-unified-clean-20261129`，open / Draft / unmerged）

---

## 0. 前置条件（全部通过后才运行任何 DOCX 命令）

- 任务来源：PR #5 评论 `issuecomment-7257734879`，其 CI/SHA 前置条件由更新评论 `issuecomment-7266991499` 明确取代（仅替换 SHA/run，其余文档路径、哈希、命令、验收标准与证据发布要求保留）。
- **HEAD 校验**：GitHub API 返回 PR #5 head SHA `f71975814081eee101107d53a629ff8f9ced34fb`，与要求完全一致；HEAD 若漂移则停止（未漂移）。
- **CI 校验**：[run 46339408262](https://github.com/Tuzhidingdong/co_reviewer/actions/runs/46339408262)，`head_sha=f719758…`，`status=completed`、`conclusion=success`；4 个 job 全部成功：`Python unit tests (3.10)` PASS、`Python unit tests (3.13)` PASS、`test (3.10)` 的 `Run PowerShell 5.1 quality-check script` PASS、`test (3.13)` 的同名步骤 PASS。
- **隔离**：独立 clone `E:\Writting\CoReviewer_BlindTest_20261129\PR5_VERIFY\repo_pr5_pinned`，`git checkout f719758…` 固定到提交，工作树干净（0 个改动）。未触碰 `E:\skills_maker\Co_reviewer` 及其未提交修改；未编辑/提交/推送代码分支。
- 环境：Windows 11（build 26200）、PowerShell 5.1 宿主、Python 3.13.9、lxml 6.1.1（CLI 运行所需主要依赖）。
- **Verify 输出路径运行前不存在**：`PR3_EXECUTION_READY_R11\reports\verify_report_pr5.json`（未覆盖 R13 报告）。

---

## 1. 不可变真实文档基线（执行前逐项 SHA-256 校验，全部 OK）

| Artifact | 解析后路径（相对 Round_01 或 R11） | SHA-256 | 结果 |
|---|---|---|---|
| Main source DOCX | `Round_01/input/art_file_water_WangChunli_clean.docx` | `2c7f55b85721f1f73acf300e25367bdcc202e25f9ad3feb3e5cf0205c0dfa051` | OK |
| Cover source DOCX | `Round_01/input/Cover_Letter_Nature_Water.docx` | `9fbf54eba50d7080405babc6630640077f7ad88d0654ffb64b54499156964cd5` | OK |
| SI source DOCX | `Round_01/input/SI_water_WangChunli_clean.docx` | `bdd617faa4aa158e038f7ab32cae0aa6d2763088928ff555a4199b8f58f84c78` | OK |
| Authorized Plan | `R11/candidate/revision_plan.authorized.json` | `7f7ccf72dd0a5f165a2d9e03ec1050af0e270e49b84cf8ba5f11182af516ac0f` | OK |
| Authorization receipt file | `R11/candidate/instruction_based_authorization.json` | `219fba9bd7eed96222c1bc15f9787e50b80762eb9e26b870d72d2e25681f2223` | OK |
| Apply report | `R11/reports/apply_report.json` | `d9985c15e4d76f03ac282d69e7ec6162722c307ae3dceaf7f8a34871ecd60e70` | OK |
| CoverLetter Marked DOCX | `R11/output/CoverLetter.R11.marked.docx` | `ee95526d36da4b04bcf23c7aff49bf8d7900fd025a0a40982e71652b1cacf2c2` | OK |
| Manuscript Marked DOCX | `R11/output/Manuscript.R11.marked.docx` | `da2ff8c150d34e1318367e4d7a3e2d54d34be45cf85ec49dc6cb4f09eeda9cf5` | OK |
| SI Marked DOCX | `R11/output/SI.R11.marked.docx` | `342519040380e89caa725da5034ffd0948a6932850f4e06fc59a1ec1f76f8c11` | OK |
| Original R13 Verify report | `R11/reports/verify_report_r13.json` | `6f3071bef214251e3c732d7d823653d3729b2417a5b789210276160480001086` | OK |
| Instruction Coverage | `Round_01/instruction_coverage.json` | `87ee3324c161d43d2cd00b764c783c92d3feaa5c7b6f20095293ba6097accfb5` | OK |
| Instruction analysis | `Round_01/instruction_analysis.json` | `d171cea6a9e50543f225301ba158f7465986d60e93d466bef0b324454c034b51` | OK |
| Original instruction source | `E:\Writting\Capillary_bridge\08\pre_revision_backup_20261127\text_revision_instructions.txt` | `d544523bf733add1bfeff5fc4d0112ba9caacaada592652268d3051c30fcdb5f` | OK |

清单链接复核（对照 R12/R13 既有报告）：`path_audit.json` 44 行输入路径与 Plan 逐项一致、`inputs_ok=true`、`outputs_in_r11=true`、`auth_status=authorized`、`auth_plan_sha_match=true`、`validator_errors=[]`；`execution_package_summary.json` 的 Plan/receipt/instruction SHA 与实文件一致、3 个真实输入存在、3 个 Marked 输出均在 R11；`apply_summary.json` 的 Apply report SHA 与 3 个 Marked 文档 SHA/大小一致，44/44 applied、0 failed；`round01_after.json` 77 文件 `changed=0`。独立基线快照复核：Round_01 77 项 `changed=0`，R11 原有 25 项 `changed=0`。正式 authorization verifier：`status=authorized`、`errors=[]`、44 targets。

路径均从 R11 清单/报告解析，无猜测、无替换。机器清单见 `precheck_manifest.json`。

---

## 2. 实际执行的唯一命令与结果

在固定提交 `f719758…` 的隔离 clone 中执行（原样使用任务给出的 parser 契约）：

```powershell
python scripts/co_reviewer_cli.py verify `
  --plan "E:\Writting\CoReviewer_BlindTest_20261129\PR3_EXECUTION_READY_R11\candidate\revision_plan.authorized.json" `
  --apply-report "E:\Writting\CoReviewer_BlindTest_20261129\PR3_EXECUTION_READY_R11\reports\apply_report.json" `
  --out "E:\Writting\CoReviewer_BlindTest_20261129\PR3_EXECUTION_READY_R11\reports\verify_report_pr5.json" `
  --instruction-coverage "E:\Writting\CoReviewer_BlindTest_20261129\Round_01\instruction_coverage.json" `
  --instruction-authorization "E:\Writting\CoReviewer_BlindTest_20261129\PR3_EXECUTION_READY_R11\candidate\instruction_based_authorization.json" `
  --instruction-analysis "E:\Writting\CoReviewer_BlindTest_20261129\Round_01\instruction_analysis.json"
```

- **exit code = 0**；报告由 CLI 正常写出。
- stdout/stderr 关键行：
  - `[VERIFY] 44/44 targets verified; 0 failed.`
  - `[UNTRACKED TEXT AUDIT] 3 document(s) checked; 0 untracked-text violation(s).`
  - `[OK] report: ...\verify_report_pr5.json`
- 仅有 `bool(run)` 的既有 `FutureWarning`（非致命，不影响结果）；完整日志见 `verify_stdout_stderr.log`。
- Verify 报告 SHA-256：`02a19d50c01f92edd5af5b0217f655b3a263e598ed898aa151553a5636eed4f2`。

---

## 3. 覆盖与总体结果（按真实报告，不强制期望）

| 指标 | R13 基线 | 本轮 PR5 |
|---|---:|---:|
| `passed` | false | **true** |
| `targets_total` | 44 | **44** |
| `targets_verified` | 40 | **44** |
| `targets_failed` | 4 | **0** |
| `results` 状态分布 | 40 verified / 4 failed | **44 verified / 0 failed** |
| `untracked_text_audit.passed` | true | **true** |
| `untracked_text_audit.documents_checked / violations` | 3 / 0 | **3 / 0** |

**剩余失败项：无。** 其余 40 项在 R13 中已通过，本轮仍全部通过；本轮新增通过项正是 R13 失败的 4 个结果（MT08-A 与 MT10-B 各 2 个 target）。

---

## 4. 两个根因 target 的逐项结果

### REV-MT08-A

| 项 | target 0（prose，`find→replace`） | target 1（format-only） |
|---|---|---|
| `script_scope_integrity` | `checked=true, passed=true, errors=[]` | `checked=false, passed=true, errors=[]` |
| `script_integrity` | `passed=true`；expected offsets = `63 sub, 73 sub, 74 sub, 103 sup, 104 sup, 160 sup, 161 sup, 250 sup, 251 sup`；preserved 覆盖上述全部 offset（marked + clean）；`unexpected=[]`、`lost=[]`、`failure_reason=null` | 同左（expected 同样含 **73 subscript**；preserved 覆盖 marked + clean；无 unexpected/lost） |
| `character_format_integrity` | `status=PASS, passed=true, checked_characters=562, violations=[]` | 同左 |
| target result | **verified**（`reason=null`） | **verified**（`reason=null`） |

R13 对照：target 0 与 target 1 均 `failed`，`source_script_tokens` **缺少 73**、`unexpected_script_tokens` 含 offset 73 `subscript`（`O`），`failure_reason="clean: unexpected subscript formatting at offset 73 ('O')"`。本轮 73 已进入 expected 并在 marked/clean 双视图 preserved，假失败消除。

OOXML 只读探针（Marked Manuscript，p_idx 24，replacement-relative）：offset 73 = `O`，inserted run，段落绝对 `[1595,1596)`，`w:vertAlign="subscript"`；offset 74 = `2` 同 subscript；相邻 offset 72 = `v` baseline、offset 75 = `)` baseline —— **精确 token 范围未被扩散到普通文字**。

### REV-MT10-B

| 项 | target 0（prose，`find→replace`） | target 1（format-only，`applies_to_target_index=0`） |
|---|---|---|
| `script_scope_integrity` | `checked=true, passed=true, errors=[]` | `checked=false, passed=true, errors=[]` |
| `script_integrity` | `passed=true`；expected = `27 sub, 59 sup, 60 sup, 134 sup, 135 sup`；preserved 全部 marked + clean；无 unexpected/lost | **同左**：expected 同样含 **27 subscript**，preserved 全部 marked + clean，无 unexpected/lost |
| `character_format_integrity` | `status=PASS, passed=true, checked_characters=334, violations=[]` | 同左 |
| target result | **verified**（`reason=null`） | **verified**（`reason=null`） |

R13 对照：target 0 已通过；target 1 `failed`，`source_script_tokens` 只有 59/60/134/135 上标、**缺少 27**，`unexpected_script_tokens` 含 offset 27 `subscript`（`2`），`character_format_integrity` 亦为 FAIL（offset 27 expected_format=[] found subscript），`failure_reason="clean: unexpected subscript formatting at offset 27 ('2')"`。本轮 format-only target 通过绑定解析到 prose target 的 source map，27 被正确期望并 preserved。

OOXML 只读探针（Marked Manuscript，p_idx 28，replacement-relative）：offset 27 = `2`，inserted run，段落绝对 `[162,163)`，`w:vertAlign="subscript"`；相邻 offset 28 = `O` baseline —— 未扩散。

完整逐字段对照见 `target_diagnostics_pr5.json`。

---

## 5. Verify 后只读核查（不可变产物全部未变）

- 第 1 节 13 项 SHA 全部前后一致（`before_after_sha_table.json`：`all_unchanged=true`）。
- Round_01 77 项 `changed=0`；R11 原有 25 项 `changed=0`。
- 仅新增：`reports\verify_report_pr5.json` 与本地 PR5_VERIFY 证据目录；未生成 Clean DOCX/PDF。
- 未运行 Apply、Clean、`verify-final-round`、`confirm-verified`、Final Gate、语义审批或任何 approval 命令；未修改任何源码、测试、Skill、配置、Plan、receipt、Coverage、analysis、Apply report 或 DOCX；未改动 PR #3 / main；PR #5 保持 Open / Draft / Unmerged。
- 机械验证不等于科学语义批准（`[SCOPE]` 行已明确）。

## 6. 结论

**PASS**：在固定提交 `f719758…`、CI 全绿的前提下，正式 Verify 一次运行即达 44/44 verified、0 failed、untracked-text audit 0 violations。两个根因 target 的 4 个假失败全部消除：MT08-A 的 offset 73 `O` 与 MT10-B 的 offset 27 `2` 均为“expected subscript、marked+clean preserved、无扩散”，对应 `script_scope_integrity`、`script_integrity`、`character_format_integrity` 均通过。无剩余失败。等待后续授权再决定 Clean/Final Gate。
