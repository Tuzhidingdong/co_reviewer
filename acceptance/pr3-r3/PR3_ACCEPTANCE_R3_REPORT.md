# PR #3 R3 真实文档 Apply 闭环验收报告（BLOCKED）

日期：2026-11-29
任务来源：PR #3 issue comment `issuecomment-7251031103`
结论：**BLOCKED** — 前置约束（正式支持的隔离输出能力）不满足，未执行 Apply，未生成新 DOCX，未进行新产物 Verify/Final Gate。

---

## 1. 基线与读前完整性

| 项 | 核对结果 |
|---|---|
| PR #3 状态 | GitHub API：`state=open`、`draft=true`、`merged=false`，head SHA `5c9c49d091badf7196726863eaac6e81f3823541`，base `refactor/retire-batches-20261128` = `abf5a7fb229dcb6d14f8a3435f478b3aca5aba3f` |
| 远端分支 | `git ls-remote --heads origin fix/verify-script-map-alignment-20261129` → `5c9c49d091badf7196726863eaac6e81f3823541` |
| R2 报告 | `PR3_ACCEPTANCE_R2\PR3_ACCEPTANCE_R2_REPORT.md` SHA-256 `E569DE411ADFB309C84B5051F815EE53318E7BF9E822A9A26F96D50D6073A0FD`，与 comment 指定一致 |
| 原盲测 repo | `abf5a7f`，工作区干净 |
| R1 / R2 工作树 | `6448665` / `5c9c49d`，均干净 |
| 生产仓库 | `E:\skills_maker\Co_reviewer` = `f8b7132`，两个未提交修改原样保留 |
| R3 独立工作树 | `E:\Writting\CoReviewer_BlindTest_20261129\repo_pr3_acceptance_r3`，HEAD `5c9c49d091badf7196726863eaac6e81f3823541`，分支 `fix/verify-script-map-alignment-20261129`，`git status --porcelain` 为空 |
| 输出目录 | `E:\Writting\CoReviewer_BlindTest_20261129\PR3_ACCEPTANCE_R3\` |

基线全部一致，因此按 comment §6 直接复用 R2 测试证据，**未在 R3 重跑** 7 个定向文件（78/78）和全量 778 项（仅基线 3 项失败，无新增失败）。R2 测试日志见 `PR3_ACCEPTANCE_R2\logs\`。

---

## 2. 原始授权链与目标确认（只读）

机器可读摘要：`PR3_ACCEPTANCE_R3\authorization_chain.json`（44 个 target 的 item/target_index、document、p_idx、find/replace 长度、map 段数/offset 集合、format op 数、输入输出哈希；不含完整稿件文本）。

| 项 | 值 |
|---|---|
| Plan | `Round_01\revision_plan.instruction_authorized.json` SHA-256 `2393946658bd34f78957939abaae488f1992557832F9A770AAEF8B8FAB4FC600` |
| 授权 receipt | `Round_01\instruction_based_authorization.json` SHA-256 `DD75A51B86E3D2C57298168A578B47001BF7A14126276CCB6D1933DF8552CAAF` |
| 授权类型 | `instruction_based_authorization`，覆盖 44 个 authorized targets |
| Coverage SHA | `2AE471F918F16302F6914470AA45204C73A8A81D53189B1EC5BA5CDEDD6A6CD0`（来自 R2 已核验链） |
| 输入 DOCX | Cover `9FBF54EB…`、Main `2C7F55B8…`、SI `BDD617FA…`，与 plan target `source_sha256` 一致 |
| 旧 Marked 输出 | Cover `5447890D…`、Main `AA7D1C9F…`、SI `31AB68F3…`，与 R2 报告一致 |

三个重点目标（沿用 R2 同一真实文档目标，未另选）：

| Target | doc / p_idx | map 段数 / offset 集合 | format ops | 旧 Marked 输出 |
|---|---|---|---:|---|
| `REV-CL04-A[0]/[1]` | Other / 8 | 17 段，offsets `{0}` / 0 段 | 0 / 8 | `CoverLetter.marked.docx` |
| `REV-MT08-A[0]/[1]` | Manuscript / 24 | 10 段，offsets `{0,33,35,45,46,49,65,68,128,131}` / 0 段 | 0 / 6 | `Manuscript.marked.docx` |
| `REV-MT10-B[0]/[1]` | Manuscript / 28 | 9 段，offsets `{0,26,28,58,61,133,136,162,166}` / 0 段 | 0 / 2 | `Manuscript.marked.docx` |

输入 SHA、授权 SHA、Plan SHA 全部保持一致；没有发现可复用的、能把输出改到 R3 目录而不改 Plan 字节的正式机制。

---

## 3. Apply 阻断（精确原因）

**未执行 Apply。** 按 comment §2/§3，若 Plan 将输出路径固定绑定且程序没有正式支持的隔离输出方式，必须停止。

证据链：

1. `apply` CLI 参数（`python scripts/co_reviewer_cli.py apply --help`，R3 HEAD）仅有：`--plan`、`--author`、`--report`、`--revision-ledger`、`--instruction-coverage`、`--instruction-authorization`、`--instruction-analysis`。**没有** `--out-dir` / `--output-root` / 输出路径重映射参数。
2. 全部 Python 脚本中检索 `os.environ` / `os.getenv` / `getenv(`：**无匹配**。没有环境变量形式的输出根覆盖。
3. `co_reviewer_cli.py:3109` 按 `(target["input_file"], target["output_file"])` 分组；`:3110-3113` 直接用 plan 中的输出路径，只检查组内冲突和输入输出冲突，没有任何重定位逻辑。
4. Plan 的三个 `output_file` 固化在 `Round_01\output\*.marked.docx`，且这些文件**已存在**（R2 旧产物，SHA 见 §2）。
5. `scripts/co_reviewer/document_engine.py:2176`（R3 HEAD）：
   ```python
   if target.exists(): raise ValueError(f"Output already exists; choose a new output path: {target}")
   ```
   即使用原 Plan 直接 Apply，也会在所有写入发生前被拒绝；不能靠"先移走旧文件"绕开，因为 comment 禁止覆盖/改动 `Round_01` 文件。
6. 仓库正式支持的"新输出路径"机制是 immutable batch：SKILL.md:433、WORKFLOW.md:141 说明 `build-revision-ledger` / `export-revision-plan` 会为新 batch 分配 `runs/batch-{id}/documents/` 下的新 Marked 路径。但这条链需要重新编译 plan 并重新做 Patch 授权/approval fingerprint；comment 明确禁止改写 Plan、重算/替换 fingerprint 或伪造授权。
7. 任何"复制 Plan 到 R3 后修改 output_file"的做法都会改变 Plan 字节与授权绑定，属于被禁止的绕过路径，未采用。

**阻断点结论**：正式支持的隔离 Apply 输出能力不存在于该授权链；在不改变 Plan/授权的前提下无法把新 Marked/Clean 输出到 R3。满足 comment 的 `BLOCKED` 条件，因此停止，不试跑、不改代码、不写原始 DOCX。

---

## 4. 新 DOCX 真实格式检查（不适用）

由于未执行 Apply，R3 没有生成任何新 Marked/Clean DOCX：
- H2O 长替换段的 subscript 恢复、无格式扩散：`不适用`（本轮无新产物）。可引用的合成证据仅为 R2 报告 §5 的 `test_long_mapped_segment_restores_only_source_script_token`（78/78 定向测试之一），**不得视为真实文档验证**。
- O2 与 `20` 重复数字格式作用范围：`不适用`（本轮无新产物）。
- Track Changes 结构完整性、丢字/错位：`不适用`。
- 最小化 XML/Run 摘录：`PR3_ACCEPTANCE_R3\authorization_chain.json` 仅含机器可读目标元数据，不含完整稿件内容或新 DOCX 证据。

不能以 R2 旧 DOCX 的 44/44 代替本项。

---

## 5. 新产物 Verify / Final Gate（不适用）

未生成新 Apply report / Marked / Clean，因此：
- 未对本轮新产物运行 Verify；无总项数、通过/失败数、退出码可报。
- 未运行 Final Gate；无 status / verdict / blockers / gates / round_status 可报。
- R2 的 Verify 44/44 和 Final Gate `PATCH_READY/READY` 是**旧版 Apply 产物**的历史结果，仅作参照，不构成本轮结论。
- 原始 `Round_01\reports\verify_report.json`、`final_gate_report.json`、`revision_apply_report.json` 均未改动。

---

## 6. 原始 36 项文件 SHA-256 前后对照

快照：`PR3_ACCEPTANCE_R3\original_hashes_before.json`（与 R2 快照逐项一致）。

验收结束重算：**36/36 完全一致，changed = 0**。关键项：

| 文件 | SHA-256（前 = 后） |
|---|---|
| `Round_01\reports\verify_report.json` | `8FA97BAB0268335CFAD8D9C87B7920FBC9376AAFB7A3B157AFB9A5C06F7228A9` |
| `Round_01\reports\final_gate_report.json` | `6B0437157352AC86841BF2CFDC6DC2A93F9DEB0C7214C8C5E0252A290B19F876` |
| `Round_01\reports\revision_apply_report.json` | `6E22D4A67590618A881465309E87823D5467B9DEBF05352466DB64E4B2C6B34E` |
| `Round_01\output\CoverLetter.marked.docx` | `5447890DFC7BB3494B4F74FFF743DC5A1B69B8BEB242A99A32F1234098CFB781` |
| `Round_01\output\Manuscript.marked.docx` | `AA7D1C9F040B8CC834DEE510776D945EDE2C6AFFE12C4BC781761B6D5D6DC38B` |
| `Round_01\output\SI.marked.docx` | `31AB68F3D09508318D09FB5C4171EF048B48EE5FE69BBE9D3AEEA0F3114826E7` |
| `Round_01\input\text_revision_instructions.txt` | `D544523BF733ADD1BFEFF5FC4D0112BA9CAACAADA592652268D3051C30FCDB5F` |

Git 状态复核：原盲测 repo、R1、R2、R3 工作树均干净；生产仓库两个未提交修改原样保留。

---

## 7. GitHub 交付

本地完成后按 comment §7 执行（诊断分支、报告与机器可读证据、PR #3 回贴）。交付信息见 PR #3 评论；本文件不含凭据或个人信息。

---

## 8. 未通过 / 未完成事项

1. **BLOCKED**：未在真实文档副本上执行 R3 Apply；没有新 Marked/Clean，也没有新产物的 Verify / Final Gate。
2. R2 遗留缺口（"真实 DOCX 新 Apply 产物未复验"）**未被补齐**；本轮结论为 `BLOCKED`，不是 PASS 或 FAIL。
3. 未修改代码/测试/Plan/授权；未提交 PR #3 分支；未合并；PR #3 保持 Draft。
4. 若后续要解除阻断，需要产品提供正式支持的"保持授权绑定且输出到隔离目录"的 Apply 机制，或由用户明确授权重建一轮新的授权链。本轮无权自行决定。

## 9. 最终判定

**BLOCKED — 授权绑定/隔离输出能力前置约束不满足。** 精确阻断点：`apply` 无输出根参数、无环境变量覆盖，Plan 输出固化于已存在的 `Round_01\output\*.marked.docx`，`document_engine.py:2176` 会拒绝，且唯一正式的 batch 新路径机制会改变 Plan/授权，属于禁止的绕过。原始 36 项文件全部保持不变。
