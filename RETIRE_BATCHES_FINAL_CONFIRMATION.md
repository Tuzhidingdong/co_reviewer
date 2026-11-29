# Batch 1–4 退役收尾确认报告

## 最终结论

**`READY_FOR_MERGE_REVIEW`**

两项收尾确认均通过：实际工作环境中未发现对退役 Batch 1–4 的活动调用；隔离输出目录下的 Final Gate 实际执行返回 `verdict=READY`、`status=PATCH_READY`，八项检查全 PASS，且所有原始产物哈希未变。是否合并由用户决定；本任务未创建 PR、未合并、未修改任何代码或原始产物。

---

## 1. 固定审查对象与 SHA 核验

| 对象 | 要求值 | 实测值 | 结果 |
|---|---|---|---|
| 实施分支 | `refactor/retire-batches-20261128` | `abf5a7fb229dcb6d14f8a3435f478b3aca5aba3f` | 一致 |
| 回滚分支 | `archive/pre-batch-retirement-20261128` | `32e08dd42613c38a101b720cbf420e33fcff4813` | 一致 |
| 既有回归报告分支 HEAD | `5f56fa3ce77d8addd0a6357bb0e8d0345ab4bca8` | 同名远程引用实测一致 | 一致 |
| 实施 worktree HEAD（沿用上轮隔离目录） | `abf5a7f…` | `abf5a7fb229dcb6d14f8a3435f478b3aca5aba3f` | 一致 |
| 本地工作目录 | 回归报告分支 | `5f56fa3…`，`git status --porcelain` 为空 | 干净 |

开始前先 `git fetch origin`，远程三个引用均与要求 SHA 一致；实施 HEAD 未变化，故未停止。

---

## 2. 确认一：实际外部依赖

### 2.1 检查范围与入口

按“只检查用户实际使用 Co_Reviewer 的环境”限定，未做全盘扫描：

1. `E:\Writting\.agents\skills\co-reviewer`：已部署的实际 Skill/Workflow 目录，162 个 `.py/.ps1/.md/.json/.txt` 文件。
2. 该目录的实际启动脚本：`Start-CoReviewerRound.ps1`、`Invoke-CoReviewerBatch.ps1`、`Reconcile-CoReviewerRound.ps1`、`Refresh-CoReviewerRound.ps1`、`Complete-CoReviewerRound.ps1`、`run_quality_checks.ps1`。
3. 这些脚本调用的 `scripts/co_reviewer_cli.py` 及 `scripts/co_reviewer/*.py`（共 29 个模块文件）。
4. 用户实际稿件工作目录 `E:\Writting\Capillary_bridge\08`（10 个文件：原始/标记 DOCX、指令 TXT 等）。
5. `E:\Writting` 下排除上述项目目录后的 731 个同类文件（补充确认无其他启动入口）。

搜索记号：`analyze-run-formats`、`--run-format-analysis`、`--format-run-analysis`、`--format-preflight-out`、`--format-execution-record-out`、`--format-execution-record`、`--format-verification-out`、`co_reviewer.run_format_analysis`、`co_reviewer.format_compiler`、`co_reviewer.format_execution`、`co_reviewer.format_requirements`。

### 2.2 逐项结果

| 检查对象 | 实际路径 | 命中内容 | 是否活动调用 | 结论 |
|---|---|---|---|---|
| 已部署 Skill 全部脚本/文档 | `E:\Writting\.agents\skills\co-reviewer`（162 文件） | **0 命中**；无 `format_requirements.py`/`run_format_analysis.py`/`format_compiler.py`/`format_execution.py` 模块文件 | 否 | 无退役依赖 |
| 实际启动 PS1 入口 | 上述 6 个 `Start/Invoke/Reconcile/Refresh/Complete/run_quality_checks.ps1` | 仅调用通用 `scripts\co_reviewer_cli.py`（`Complete:164`、`Invoke:273`、`Reconcile:190` 等）；无 `--format-*` 参数 | 否 | 启动流程不触及退役接口 |
| 部署侧 CLI 与模块 | 部署 `co_reviewer_cli.py`、`co_reviewer/*.py` | 0 命中；模块清单中无四个 Batch 模块 | 否 | 无活动调用 |
| 用户稿件工作目录 | `E:\Writting\Capillary_bridge\08`（10 文件） | 无 BAT/PS1/Python 启动脚本；无命中 | 否 | 无活动调用 |
| `E:\Writting` 其余同类文件 | 731 文件（排除项目目录） | 0 命中 | 否 | 无其他本地入口 |
| 历史报告/旧代码副本 | 旧 `isolated_repo`、`test_worktrees/baseline_32e08dd`、`docs/reports/*batch*.md`、此前审计 Markdown | 88 处文字命中（历史 CLI 示例、旧代码、审计描述） | 否（历史记录） | 不作为活动依赖，不阻断 |

### 2.3 兼容入口（实施分支仍保留）

| 入口 | 证据 | 状态 |
|---|---|---|
| `--instruction-analysis`（compile-plan / apply / verify） | `co_reviewer_cli.py:12035,12172,12180` | 保留 |
| `--format-gate-report` 外部报告输入 | `co_reviewer_cli.py:12100,12100-12101`；`final-gate --help` 第 15、57 行 | 保留 |
| 旧回执 `format_requirements_present` | `instruction_coverage.py:269,339,350,396` | 保留；本轮旧回执为 `false`，未触发 FR 锚 |
| 旧 Coverage/Plan Schema 字段 | `schemas/instruction-coverage.schema.json:35-55`；`schemas/revision-plan.schema.json:18,590` | 保留 |

**结论**：本地实际工作环境（已部署 Skill + 启动脚本 + 用户稿件目录）无活动退役依赖；**`COMPATIBILITY_BLOCKER` 不成立**。

**覆盖说明**：已覆盖本地真实启动流程（6 个 PS1 入口及其 CLI/模块调用）。**未覆盖**：其他机器、CI 或仓库外协作者的调用环境（[UNKNOWN]）；本任务按范围要求未扩大扫描。

---

## 3. 确认二：Final Gate 隔离验证

### 3.1 接口与隔离方式

- CLI 检查：`co_reviewer_cli.py:11847` 硬编码 `skip_word_com=False`；`final_gate.py:612` 将 PDF 路径设为 `docx_path.with_suffix(".pdf")`，`:646` 调用导出器 → **CLI 路径会在原 DOCX 旁写入/覆盖 PDF，不能安全隔离**。
- API 检查：`evaluate_final_gate(..., skip_word_com=True, out_json/out_md)` 支持独立输出路径；`skip_word_com=True` 时只校验既有 PDF（`:630-639`），不执行 Word COM 导出。
- 采用方式：调用 Python API `co_reviewer.final_gate.evaluate_final_gate`，`skip_word_com=True`；DOCX/PDF 使用**字节相同的副本**置于临时目录；报告写入临时目录。**未修改 CLI/API 源码**，未执行 Word COM 导出。

### 3.2 输入与输出证据

| 项目 | 结果 |
|---|---|
| Final Gate 接口 | Python API：`evaluate_final_gate` + `write_final_gate_reports`（实施 HEAD `abf5a7f`） |
| 是否支持隔离输出 | **是**（API 支持；CLI 不支持，故未用 CLI） |
| 输入产物 | 18 个文件：Plan、Coverage、授权回执、Apply Report、Verify Report、原 Final Gate 报告各 1；6 份 Marked/Clean DOCX；6 份对应 PDF。路径与 SHA-256 记录在临时 `input_hashes.json`，关键值见 §4 |
| 输出目录 | `C:\Users\Administrator\AppData\Local\Temp\opencode\retire_finalgate\isolated` |
| 生成文件 | `final_gate_report.json`(5,474 B)、`final_gate_report.md`(2,666 B)、12 份 DOCX/PDF 副本 |
| 执行退出码 | **0** |
| Gate 判定 | `verdict=READY`、`status=PATCH_READY`、`verification_scope=patch`、`round_status=NOT_VERIFIED`、`blockers=[]` |
| 八项检查 | `instruction_coverage=PASS`、`verify=PASS`、`instruction_lifecycle=PASS`、`character_format_integrity=PASS`、`format_operation_contract=PASS`、`docx_quality=PASS`、`word_com_pdf=PASS`、`zero_silent_fallback=PASS` |
| 对账 | 30 inputs / 30 text edits / 15 format changes / 0 failed / 0 manual fallback / 0 blocked / 0 skipped format ops |
| 六份 DOCX | 全部 `quality_status=PASS`、`pdf_render_status=PASS`，角色绑定与原运行一致 |
| 原始产物 SHA 复核 | 18/18 全部一致（`changed: []`，退出码 0） |
| 是否发生原件写入 | **否**；原 PDF mtime 仍为 2026-11-28 21:04:xx，未重新导出 |

### 3.3 与既有证据一致性

新 Gate 报告与原 `reports/final_gate_report.json` 对比：`verdict`、`status`、`verification_scope`、`round_status`、`gates`、`reconciliation`、`blockers` **逐项相同**；六份文档的 quality/pdf 状态序列相同。文档路径为临时副本路径，属预期差异。

`word_com_pdf=PASS` 的含义：在 `skip_word_com=True` 下校验了既有 PDF 副本的有效性并将其用于质量检查，**不是**重新执行 Word COM 导出；这一区分已在报告中如实记录。

---

## 4. 原始产物 SHA-256 前后核对

| 文件 | SHA-256 | 前后一致 |
|---|---|---|
| `plan/revision_plan.instruction_authorized.json` | `148C6D4C14D372B5E29B28066665B02E5EDADC7866DF9274469A376903C51F14` | 是 |
| `plan/instruction_coverage.json` | `8C8CF7A9AABE2B0AB69D1E6A6649ED784AA91E7D51B83D7713B6205F54915878` | 是 |
| `plan/instruction_based_authorization.json` | `7FEC7362B139F978C23265F27EFDACFBC574CF62A5EA4420A13B8A92ABF6B172` | 是 |
| `reports/apply_report.json` | `167528E698FEAE9B26F5149316317FCDA4D6B5F75624F4D58EF0865090CD7C31` | 是 |
| `reports/verify_report.json` | `27F0C869FA6A6944CBF009EC75B97F95AF3F20818F5FBAB197AFE43D304D83B5` | 是 |
| `reports/final_gate_report.json` | `EF8831510D4B55BC20054D69FBC5981B0EF6A8D7027992A7F2A741A42187A174` | 是 |
| 6 份 Marked/Clean DOCX | 见 `reports/hashes.json`，全部一致 | 是 |
| 6 份 PDF | 见 `reports/hashes.json`，全部一致 | 是 |

---

## 5. 与既有回归报告的衔接

沿用 `audit/retirement-regression-20261128` @ `5f56fa3…` 的 `RETIRE_BATCHES_REGRESSION_REPORT.md`，本轮未重复测试：

- 定向测试：144 passed。
- 全量测试：实施 776 passed / 3 failed；基线 854 passed / 同样 3 failed，逐字相同。
- 真实 DOCX 只读 Verify：45/45；字符级格式完整性 PASS；格式操作契约 PASS；未跟踪文本 0。
- 4,459 文件扫描活动调用 0；本轮补充了**实际部署环境**（`.agents/skills/co-reviewer`）覆盖确认。
- 58 项文本检查、25 项格式检查沿用既有报告，未重跑。

---

## 6. 未解决的限制与风险

1. 仓库外/其他机器/CI 的调用环境未纳入扫描（[UNKNOWN]，按任务范围未扩大）。
2. 三个全量测试失败是基线原有问题，已在既有回归报告中登记；本轮未修复、未更改断言。
3. Final Gate 隔离验证使用 API 的 `skip_word_com=True`，未重新执行 Word COM PDF 导出；CLI 仍固定导出 PDF 到 DOCX 同目录，这是既有的隔离限制，本任务未修改。
4. `format_requirements_present:true` 的旧回执在 Final Gate 会要求 FR 文件锚（预期兼容行为）；本轮回执为 `false`，未触发。

以上均不构成收尾确认的阻断，但应在合并决策时保留在案。

---

## 7. 结论与边界

**判定：`READY_FOR_MERGE_REVIEW`。** 依据：实际工作环境无活动退役依赖；隔离 Final Gate 实际执行 READY/PATCH_READY 且与既有证据一致；所有原始产物哈希未变。

本任务**未**修改代码/Schema/测试/Skill/Workflow/CLI，**未**创建 PR，**未**合并，未推送到 main；仅提交本报告到独立分支。合并与否由用户决定。

报告首次提交 SHA：`12acfc22d4f0ed3db31d734277b9624976ba79ea`
报告链接：`https://github.com/Tuzhidingdong/co_reviewer/blob/audit/retirement-final-confirmation-20261129/RETIRE_BATCHES_FINAL_CONFIRMATION.md`
