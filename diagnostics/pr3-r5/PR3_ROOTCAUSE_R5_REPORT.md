# PR #3 MT10-B H2O 映射偏移根因调查（R5）

日期：2026-11-29
性质：纯只读诊断；未修复、未执行 Apply/Clean/Verify/Final Gate、未改代码/测试/Plan/授权/DOCX。
结论：**ROOT CAUSE FOUND** — first bad state 已定位并有逐级证据与最小复现。

---

## 1. 基线与证据完整性

| 项 | 结果 |
|---|---|
| PR #3 | GitHub API：`open`、`draft=true`、`merged=false`，head `5c9c49d091badf7196726863eaac6e81f3823541`，base `abf5a7f` |
| R4 报告 SHA | `D4321AC68490432277EBCF0C7D0C7B3C4367334F45AEDC2B518CBBBF51D03839`，一致 |
| R4 最小证据 / SHA 审计 / 命令日志 SHA | `C095F335…` / `A2BE0C86…` / `9F336753…`，一致 |
| R5 worktree | `E:\Writting\CoReviewer_BlindTest_20261129\repo_pr3_rootcause_r5`，HEAD `5c9c49d…`，干净 |
| 真实授权工作区 | `E:\Writting\CoReviewer_BlindTest_20261129\Round_01`（未误用其他路径） |
| 结束前复核 | PR head/状态未变；Round_01 与 R4 的 8 项关键 SHA 全部未变（`changed=0`）；R5 worktree 仍干净 |

---

## 2. source_offset=26 的逐级来源

机器可读证据：`PR3_ROOTCAUSE_R5\mapping_lineage.json`。

| 环节（保留文件） | 文件 SHA（前16） | `[27,28)` 段 source_offset | map 规范化 SHA（前12） |
|---|---|---|---:|
| `failed_authorization_01`（周期1，10:12） | `c38f0d2b…` | **27（正确，选中下标 Run）** | `7cc44d5526a9` |
| `failed_authorization_02`（周期2，10:14） | `c38f0d2b…` | **27（正确）** | `7cc44d5526a9` |
| `failed_authorization_03`（周期3，10:15） | `de53863c…` | **26（错误首次出现）** | `673fdb6ab45f` |
| `failed_cycle_5` / `failed_cycle_6` | `ae0b2197…` / `cfdb2a31…` | 26 | `673fdb6ab45f` |
| 当前 `intents.json` | `8a347990…` | 26 | `673fdb6ab45f` |
| `revision_plan.json` | `a99961de…` | 26 | `673fdb6ab45f` |
| `revision_plan.preflight.json` | `27bde6b1…` | 26 | `673fdb6ab45f` |
| `revision_plan.instruction_authorized.json` | `23939466…` | 26 | `673fdb6ab45f` |

结论（逐级证据，非推断）：
1. 26 **不是** `compile_revision_plan()` 自动 map 产生的：最早保留的计划中该段是 27，来自仓库 helper `build_auto_replacement_format_map()` 的正常输出。
2. `intents.json`、Plan 三快照、授权 Plan 中该字段**逐字段完全相同**（规范化 SHA 都是 `673fdb6ab45f…`），中间没有重排/归一化/偏移。
3. 首次改变发生在盲测 Agent 的辅助脚本 `tools\rebuild…` 链中的 **`tools\fix_script_maps.py`**（SHA `7B83D59F3F455C438531BB995B04B4F6379E520CE53BCE9CE233D4275DE575F8`）：
   - 源码第 70–72 行收集“无 vertAlign、无 i/b”的普通源偏移；第 77 行检测段 `source_offset` 对应源 Run 带脚本格式；第 86 行 `min(plain_offsets, key=lambda k: (abs(k - seg["source_offset"]), k))`；第 89 行覆盖写入。
   - 日志 `Round_01\logs\07a_fix_script_maps.log` 原文：`('REV-MT10-B', 27, 28, 'subscript', 27, 26)`。因 26 与 28 到 27 的距离同为 1，规则按较小 k 取 26。
4. 该脚本直接原地覆盖 `Round_01\intents.json`（第 90 行），随后正式 `compile-plan` 读取该值；因此错误进入授权链，而非产品代码生成。

**first bad state**：盲测 Agent 的辅助 map 重定位脚本把 `[27,28)` 的 `source_offset` 从 27（下标 Run）改为 26（普通 H Run）。这是上游数据/Agent 工具环节，**不是** PR #3 产品代码引入。

---

## 3. 原始 DOCX Run 边界复算

机器可读证据：`PR3_ROOTCAUSE_R5\source_run_map.json`（只有 p_idx、Run ordinal、offset、格式元数据，无完整正文）。

- 源 DOCX `art_file_water_WangChunli_clean.docx` SHA `2C7F55B8…`；`p_idx=28`；`find` 在段落可见文本中的起点 = 135，`find` 长度 167。
- `source_offset=26` → find 内字符 `'H'`，Run ordinal 5，段落偏移 `[135,162)`，`vertAlign` 缺失（普通 Run）。
- `source_offset=27` → find 内字符 `'2'`，Run ordinal 6，段落偏移 `[162,163)`，`vertAlign=subscript`。
- replacement `[27,28)` 字符 `'2'` 与 `find[27]` 的 `'2'` 在 `difflib.SequenceMatcher` 的 equal 块中一一对应（唯一非 equal opcode 是 `[33]→[35]` 的 replace）。
- 段落节点计数：`w:r=49`、`w:t=49`、`w:rPr=50`、`w:vertAlign=9`、`w:pPr=1`；`w:tab`、`w:br`、`w:instrText`、`w:hyperlink`、`w:bookmarkStart/End`、`w:proofErr`、`w:ins`、`w:del`、`w:fldChar` 均为 0。没有会让可见字符 offset 与 Run 字符计数产生差异的节点。
- `find` 无非 BMP 字符：Python code point 偏移 = UTF-16 code unit 偏移，本例不存在单位歧义。

因此 26 与 27 的 Run 身份差异是真实的、可从原始 DOCX 独立复算的，不是归一化造成的。

---

## 4. map 语义、校验与为何机械通过

关键代码（HEAD `5c9c49d`）：

| 环节 | 位置 | 行为 |
|---|---|---|
| Plan 显式 map 分支 | `plan_compiler.py:711-721` | 有 `replacement_format_map` 时原样采用 |
| 自动 map 分支 | `plan_compiler.py:723-731` | 无显式 map 时用 `_compute_auto_format_map_for_paragraph()` |
| 自动 map 计算 | `document_engine.py:774-878`、`2102-2161` | 按 `difflib` 对齐为每个 replacement 字符计算源偏移，按格式签名切段 |
| map 结构校验 | `document_engine.py:606-730`、`2026-2100` | 检查段连续性、覆盖完整、`source_offset` 在范围内、能落入普通 Run、继承的 i/b/script 标志是否被授权 |
| Apply 脚本对齐 | `document_engine.py:923-1014` `mapped_script_alignments()` | 字符对齐后，仅当段的锚点 Run 与对齐源字符所属 Run **为同一 Run** 才继承脚本格式；否则静默不继承 |
| Apply 写 Run | `document_engine.py:1136-1232` `_build_mapped_insert_runs()` | 未按 map 选中脚本 Run 的段按基线写入；`_script_token_recovery()`(:1016) 在显式脚本恢复失败时参与判断 |
| Verify 期望 | `co_reviewer_cli.py:3389-3424` `_independent_script_expectation()` | 复用同一 `mapped_script_alignments()` 与同一 source-Run gate |
| Verify 脚本完整性 | `co_reviewer_cli.py:3571-…` `verify_script_integrity()` | 从上述期望与显式 Pass-2 操作形成 `source_script_tokens` |
| Verify 格式完整性 | `co_reviewer_cli.py:4189-4513`、`append_expected_segment()`(:4344) | 期望 Run 也由同一 map 的 `source_offset` 选 anchor Run |
| Final Gate | `final_gate.py:363-…` `evaluate_final_gate()` | 消费 Verify 报告 + 授权链 + 文档质量/PDF，不独立回看源 Run 与用户目标格式 |

三种状态必须区分：
1. **map 结构/授权校验通过**：是。26 在范围内、落入普通 Run、无越权标志，validator 没有“replacement 字符 27 的精确对齐源字符是否属于锚点 Run”这一语义约束（代码全程未见该检查）。
2. **map 语义正确**：否。段选中普通 H Run，而该替换字符对应源下标 `2` Run。
3. **Apply/Verify 一致**：是。两端都把 map 当权威并用同一 Run-provenance gate，所以对 26 都不产生期望；baseline 输出被视为与 map 一致。

这也解释了 R4：Apply 成功、Verify 44/44、`format_integrity`/`script_integrity` PASS、Final Gate READY，但真实 H2O 下标缺失。

---

## 5. 最小复现（仅 R5/temp 合成夹具）

证据：`PR3_ROOTCAUSE_R5\minimal_repro.json`、`logs\minimal_repro.log`。未写真实 DOCX，未运行 `cmd_apply` 于真实文件。

| 实验 | 结果 |
|---|---|
| 真实 find/replace/map，`[27,28)` 用 26 | `mapped_script_alignments()` → `{}`（无 27 期望） |
| 同数据改为 27 | → `{27: "subscript"}` |
| 合成 `: source_offset=0`（普通 H，类比 26） | Apply 后 H2O `2` 全 baseline；`expected_script_tokens=[]`、`lost_tokens=[]`；`script_integrity=PASS`、`format_integrity=PASS` |
| 合成 `: source_offset=1`（下标 `2`，正确） | 仅输出 offset 13 的 `2` 为 subscript；`expected_script_tokens=[13:subscript]`；无扩散，两端 PASS |

结论：Run-provenance 约束本身在两种情况下都“按 map 行事”；错误的不是约束执行，而是喂给它的 map 语义。

---

## 6. 因果图与最小修复边界

```
原始 DOCX Run 分布（p_idx=28：26=普通 H，27=subscript 2）
  → 正常 helper 生成 map：[27,28) source_offset=27           [mapping_lineage: c38f0d2b…]
  → 盲测辅助 fix_script_maps.py 按“最近普通偏移”改写为 26   [脚本 :86/:89 + 07a 日志]
  → 原地覆盖 intents.json → compile-plan / preflight / authorized Plan 原样携带 26（map SHA 一致）
  → validate_replacement_format_map 只做结构/范围/标志检查，接受 26
  → Apply mapped_script_alignments 因 Run 身份不符，静默不继承 subscript → baseline 写入
  → Verify 复用同一 gate，期望为空 → format/script integrity PASS、44/44
  → Final Gate 消费 Verify 与质量/PDF，未见缺口 → PATCH_READY/READY
```

- **根因 / first bad state**：上游辅助 map 重定位把语义锚点从下标 Run 改到相邻普通 Run（§2）。
- **放大/漏检因素**：map validator 缺少“字符级对齐源 Run 与段锚点 Run 一致性”约束；Apply/Verify 都把 map 当权威且共享同一 gate；Final Gate 不独立回看源 Run 与用户目标格式。
- **不是根因**：R2/R4 的 Apply Run-provenance 约束行为正确——它忠实执行了传入的（错误）map；合成正确 map 时能精确恢复 H2O 下标且不扩散。

### 候选最小边界（仅建议，不实施）

| 边界 | 内容 | 证据优先级 |
|---|---|---|
| **A 上游 map 产生/intent 数据** | 修正或废弃会把合法 `source_offset` 重定位到“最近普通偏移”的辅助脚本；保证显式 map 的锚点由字符级对齐或官方 helper 产生。最接近 first bad state，但属于盲测 Agent 工具，不是产品代码 | 高（根因侧） |
| **B map validation / Plan preflight 语义检查**（推荐最小产品侧边界） | 在 `validate_replacement_format_map*` 或 preflight 增加：对产生脚本期望的替换字符，检查其 `find/replace` 对齐源字符所属 Run 是否就是该段 `source_offset` 选中的 Run；不一致则 fail closed。能最早拒绝 26，且不影响 O2/20（它们的段锚点与对齐 Run 一致） | 最高（最早可自动阻断） |
| **C Verify 独立源脚本意图检查** | 不依赖 map，独立从原始 DOCX 的脚本 token 与授权格式要求核对最终文档；作为兜底可发现 R4 这类格式缺失 | 中（较晚、与 B 部分重复，建议仅作 defense-in-depth） |

推荐：先 A（纠正上游数据来源），产品侧最小修复选 B；C 作为兜底而非首选，避免重复修复。该判断不要求在 R5 实施。

### 现有测试覆盖缺口
- `test_long_mapped_segment_restores_only_source_script_token` 用**正确** map（`source_offset` 指向下标 Run），所以只能证明“正确 map 下能恢复且不扩散”，无法捕获本例的错位 map。
- `test_format_map_source_offset_does_not_reanchor_script_to_duplicate_number` 用两个普通空 Run 段 + 显式 Pass-2 验证不误传格式，也不检查“段锚点与对齐源脚本 Run 不一致”是否应被拒绝。
- 未找到覆盖“结构合法但语义错位一位的 map”的测试。

---

## 7. 调查结论

**ROOT CAUSE FOUND**。first bad state 是可证明的：盲测辅助脚本 `tools\fix_script_maps.py` 在 10:13 左右把 REV-MT10-B `[27,28)` 的 `source_offset` 由 27 改为 26，日志逐字记录；此后所有 Plan 快照逐字段继承该值；结构 validator 与共享 Run-provenance gate 使 Apply/Verify/Final Gate 机械通过。最小合成复现完整封闭因果链。未修复任何问题，PR #3 仍为 Draft。

GitHub 发布信息见本 PR 诊断评论；发布材料仅含本报告与脱敏机器可读证据，不含完整 DOCX/Plan/receipt/原文。
