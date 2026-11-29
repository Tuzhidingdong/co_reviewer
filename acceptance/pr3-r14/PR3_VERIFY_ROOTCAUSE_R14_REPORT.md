# 任务 002 — R13 Verify 40/44 跨模块根因诊断（只读，不修复）

日期：2026-11-29
判定：**PASS — ROOT CAUSE FOUND**。两个失败目标均已逐字符追踪到真实 Plan / OOXML / Verify 证据，并定位 first bad state；未执行修复、未修改任何源码/测试/Plan/receipt/DOCX/既有报告。

---

## 0. 依赖与边界

- 任务 001 已完成：PR #3 回帖 `issuecomment-7256444628`，报告 `SOURCE_PARITY_REPORT.md` SHA-256 `9A27599D2B916E7F74895CC9763AF7FA6CCCE1C8BC88BAE78B69F0217D9F463D`，同步分支 `sync/local-latest-source-20261129`，源码快照 commit `fc6e35491e9b432de9b2ee471cd606422cacf468`，分支头 `d74ecd3862eed38592673394f7d96814673b449a`，154/154 回读一致。
- 本文**所有代码检查**均使用 commit `fc6e354...` 的源码（从该 commit 逐文件 `git show` 取出，未使用浮动本地工作目录）；`93fbf1ecdb6591a7b10e771efa2b7fe85a6c6fd2` 仅作对照版本。9 个相关源码文件在两版本中全部字节不同（谱系无关，对称差 1293/26），因此函数名/行号按各自 SHA 标注。
- 真实证据 SHA 全部复核一致：Plan `7f7ccf72dd0a5f165a2d9e03ec1050af0e270e49b84cf8ba5f11182af516ac0f`、receipt `219fba9bd7eed96222c1bc15f9787e50b80762eb9e26b870d72d2e25681f2223`、Apply report `d9985c15e4d76f03ac282d69e7ec6162722c307ae3dceaf7f8a34871ecd60e70`、R13 Verify JSON `6F3071BEF214251E3C732D7D823653D3729B2417A5B789210276160480001086`、Marked Manuscript `da2ff8c150d34e1318367e4d7a3e2d54d34be45cf85ec49dc6cb4f09eeda9cf5`、源 DOCX `2c7f55b85721f1f73acf300e25367bdcc202e25f9ad3feb3e5cf0205c0dfa051`。
- 未重跑正式 Apply / Clean / Verify CLI / Final Gate / confirm-verified；只用纯函数与既有 JSON/OOXML 做只读复现。PR #3 保持 Open / Draft / Unmerged。

---

## 1. 逐字符证据链

### 1.1 REV-MT08-A — replacement offset 73 的字符 `O`

| 环节 | 实际值 | 证据 |
|---|---|---|
| 源 DOCX | 段 `p_idx=24`，`find` 匹配起点 = 段内偏移 **1517**，`find` 长 160、`replace` 长 281 | 源 DOCX SHA `2c7f55b8…` |
| 源 Run | find 相对偏移 47 = `O`，所在 **第 34 个 `w:r`**，段内 `[1564,1566)`，`run_text="O2"`（2 字符），`w:vertAlign val="subscript"`；即源文档中 `O2` 两个字符同在一个下标 Run | `target_format_trace.json` → `source_probe_find_relative["47"]` |
| Plan text target | `replacement_format_map` 段 `[73,75) → source_offset=47`；相邻段 `[63,64)→34`、`[72,73)→46`、`[74,75)` 不在 map 而在 format contract | Plan SHA `7f7ccf72…` |
| Plan format target | `format_operations`: `2`@scope_offset 63/74→subscript、`v`@72→italic、`-1`@103/160/250→superscript；`format_operation_contract` = `[63,64) subscript`、`[72,73) italic`、`[74,75) subscript`、`[103,105)/[160,162)/[250,252) superscript`。**没有任何显式操作覆盖 offset 73** | 同上 |
| Apply report | text target `inserted_run_formats`：插入 Run 中 `O` 所在段保持源 rPr，`2` 为 `subscript`；format target 6 条 `format_changes` 全部 `passed` | Apply report SHA `d9985c15…` |
| R12 Marked OOXML | 插入视图中 replacement offset 73 = `O`，Run `[1595,1596)`，`w:vertAlign="subscript"`，`w:ins`；74 = `2` 同为 subscript；相邻 72=`v` baseline、75=`)` baseline，**未扩散** | Marked SHA `da2ff8c1…`，`target_format_trace.json` |
| R13 Verify | `script_integrity.source_script_tokens` = 63/74 subscript、103/104/160/161/250/251 superscript；**73 缺失**；`unexpected_script_tokens` = 73 `subscript`（marked + clean，`O`）；`expected_vertAlign=null`、`actual_vertAlign="subscript"`、`failure_reason="clean: unexpected subscript formatting at offset 73 ('O')"`；两个 target 均失败 | Verify JSON SHA `6F3071BE…` |
| 结论 | 该字符的 subscript **来自源 Run 继承**：map 段 `[73,75)→source_offset=47` 命中下标 Run `O2`，Apply 克隆该 Run 的 `w:rPr`；**不是**显式 format operation 要求（contract 只授权 `[74,75)`）。Verify 把它当作“未授权 baseline”是错误预期 | 字段与 OOXML 均已引用 |

### 1.2 REV-MT10-B — replacement offset 27 的字符 `2`

| 环节 | 实际值 | 证据 |
|---|---|---|
| 源 DOCX | 段 `p_idx=28`，`find` 起点 = 段内偏移 **135**，`find`/`replace` 均长 167 | 源 DOCX SHA `2c7f55b8…` |
| 源 Run | find 相对偏移 27 = `2`，所在 **第 7 个 `w:r`**，段内 `[162,163)`，单字符 Run，`w:vertAlign="subscript"`；偏移 28 = `O` 在 baseline Run | `target_format_trace.json` → `source_probe_find_relative["27"]` |
| Plan text target | `replacement_format_map` 段 `[27,28) → source_offset=27`（**R5/R9 修正后的正确值，不是旧 offset=26**）；其余段 0/28/59/61/134/136/162/166 均为同偏移对齐 | Plan SHA `7f7ccf72…` |
| Plan format target | `format_operations` 仅 two `-1`@scope_offset 59/134 → superscript；`format_operation_contract` = `[59,61)`、`[134,136)` superscript；**无 offset 27 的操作** | 同上 |
| Apply report | text target `inserted_run_formats`：`2` 为 `subscript`，`-1` 为 `superscript`；`w:ins id=50` | Apply report SHA `d9985c15…` |
| R12 Marked OOXML | replacement offset 27 = `2`，插入 Run `[162,163)`，`w:vertAlign="subscript"`；28=`O` baseline；59/60、134/135 `-1` superscript；162-166 `[35]` baseline，**无扩散** | Marked SHA `da2ff8c1…` |
| R13 Verify | **text target 通过**：`source_script_tokens` 含 27 subscript 且 preserved（marked+clean）。**format target 失败**：`source_script_tokens` 只有 59/60/134/135 superscript；27 出现在 `unexpected_script_tokens`（marked+clean）；`expected_vertAlign=null`、`actual_vertAlign="subscript"`、`failure_reason="clean: unexpected subscript formatting at offset 27 ('2')"`；`character_format_integrity` 同时 FAIL（offset 27 expected_format=[] found subscript） | Verify JSON SHA `6F3071BE…` |
| 结论 | 该字符 subscript **来自源 Run 继承**：map `[27,28)→source_offset=27` 命中单字符下标 Run `2`，Apply 克隆其 rPr。不是显式 format operation，也不是任意规则生成；与 R5/R9 的旧 offset=26 问题无关 | 字段与 OOXML 均已引用 |

**共同点**：两个字符都是“授权 Plan 中 `replacement_format_map` 明确指定的源 Run 格式继承”，Apply 忠实执行；Verify 的 script 期望却未把它们算作授权，故判为 unexpected baseline。

---

## 2. 精确实现差异（行号按 SHA 归属）

### 2.1 任务 001 快照 `fc6e354...`（唯一代码基线）

- Apply：
  - `scripts/co_reviewer/document_engine.py:461-544 build_auto_replacement_format_map()`：`source_offset` 是相对 `old`（find）的下标；`insert` opcode 用 `anchor=max(0,i1-1)`（`:518-521`），即插入文本继承插入点前一个源字符的 Run 签名，即使它是上/下标。
  - `:547-628 _build_mapped_insert_runs()`：`:573-574` 校验 `source_offset < len(find)`；`:575` `absolute_source_offset = match_start + source_offset`；`:576-583` 从 `spans` 取包含该绝对偏移的源 Run；`:589-590` `make_insert_runs(source_run, segment_text)`；`make_run` 在 `:379-387` 深拷贝源 `w:rPr`；`:601-620` 只有“源 Run 有 script 且段内有空白或 `len(segment_text) != selected_source_length`”才强制写 baseline。MT08-A 段 `[73,75)` 长 2、selected_source_length 也为 2（源 Run `O2` 与 find 重叠 2 字符）→ **不重置**，两字符均继承 subscript；MT10-B 段 `[27,28)` 长 1、selected_source_length 1 → **不重置**，继承 subscript。
  - `prepare_document` Pass 1 `:1885-1903`、Pass 2 `:1909-1972`；`apply_plan` 把 map 从 Plan 复制到 edit（CLI `:2793-2794`）。
- Verify：
  - `scripts/co_reviewer_cli.py:3542-3621 _verify_inserted_script_scope()`（本快照中对应“script integrity”）：`:3554-3557` 只收集 `properties.vertAlign ∈ {superscript,subscript}` 的显式 `format_operations`；`:3561-3594` 仅由此构建 `expected_by_offset`；`:3611 expected = expected_by_offset.get(offset)` → 未覆盖即为 `None`（隐式 baseline）；`:3617-3620` 对 `expected is None and actual in {superscript,subscript}` 报 `Unrequested … at inserted offset …`；调用者 `:4081-4109` 进一步只传入能在插入文本中唯一定位的 scoped script ops。
  - `:3221-3539 _verify_paragraph_format_integrity()` 是**另一条**期望构建路径：`:3232` 读原始 DOCX 字符/Runs，`:3378-3417 append_expected_segment()` 会按 `replacement_format_map`（`:3419-3445`）解析 source_offset 并克隆源 Run rPr（`:3362-3376 expected_run_node`），仅在 `:3395-3405` 的长度/空白规则下写 baseline。也就是说**同一 Verify 内部两条路径语义不一致**：format-integrity 承认 map 继承，script-scope 不承认。
  - `verify_apply_report` `:3624-4160`，失败原因路由 `:4157-4160`。
- Plan/compiler：`plan_compiler.py:292-487 compile_revision_plan()`，`:458-470` 对显式 map 只做“非空数组”类型检查，无语义校验；CLI `:953-987` 仅做连续性/范围结构校验。

### 2.2 PR head `93fbf1ec...`（R13 实际执行版本，对照）

- `co_reviewer_cli.py:3389-3428 _independent_script_expectation()`：用完整 find/replace 对齐源 script token，`replacement_format_map.source_offset` 只用于校验目标段是否选中同一源 Run；用 text target 的 map 单独调用时返回 73/27 的 subscript（只读复现已确认）。
- `:3571-3762 verify_script_integrity()`：`:3600-3605` 先取上述期望；`:3606-3647` 再用显式 scoped ops 精炼——**`:3642-3644` 对 `alignment != "baseline"` 的 op 把整个词范围 `word_start..word_end` 从 `expected_by_offset` 中 `pop`，然后只在 `:3645-3647` 写回精确 token 范围**。MT08-A 的兄弟 op `2`@scope_offset 74 的词范围正是 `O2` = offsets 73-74，于是 73 的 source 派生 subscript 被删除、只剩 74；这正是 R13 text target 的期望集合。`:3743-3761` 对未覆盖但实际为 script 的偏移报 unexpected。
- format-only target（`find == replace`、`applies_to_target_index`）没有 `replacement_format_map`，其 `find` 是替换后文本，在原 DOCX 中找不到 → `_independent_script_expectation` 返回 `{}` → 期望只剩显式 contract 的 `cm-1` 上标（MT10-B 为 59/60、134/135；MT08-A 为 63/74/103/104/160/161/250/251）→ 源继承的 H2O `2`/O `O` 全部成为 unexpected。
- 调用与判定：`:5146-5149` 调用 `verify_script_integrity(..., authorized_format_operations=scoped_ops)`；兄弟 ops 在 `:5150-5178` 收集；通过条件 `:5220-5229` 要求 `script_integrity["passed"]`。
- `document_engine.py` 对照：`:627-788 validate_replacement_format_map()`、`:982-1072 mapped_script_alignments()`、`:1075-1192 _script_token_recovery()`、`:1195-1292 _build_mapped_insert_runs()`（script 段 fail-closed）；这些在快照中不存在或语义不同，见 `code_baseline_comparison.json`。

### 2.3 纯函数只读复现（精确匹配 R13 四类结果）

使用 PR head 的 `verify_script_integrity()` 与真实 Plan/源 DOCX/Marked/clean-view 输入：

| item | target | ops | expected offsets | unexpected | 与 R13 一致 |
|---|---|---|---|---|---|
| MT08-A | 0 | sibling | 63,74,103,104,160,161,250,251 | **73** | 是 |
| MT08-A | 1 | own | 63,74,103,104,160,161,250,251 | **73** | 是 |
| MT10-B | 0 | own | 27,59,60,134,135 | 无（PASS） | 是 |
| MT10-B | 1 | own | 59,60,134,135 | **27** | 是 |

这证明四项失败来自同一个期望构造缺陷，而不是随机误报。

---

## 3. 八个必答问题

1. **Apply 决定两个字符 subscript 的直接依据**：`replacement_format_map` 段的 `source_offset` → `document_engine.py:575-583` 找到源 Run（MT08-A 为第 34 个 `w:r` "O2"，MT10-B 为第 7 个 `w:r` "2"）→ `:589-590 make_insert_runs` / `make_run:379-387` 深拷贝其 `w:rPr`（含 `vertAlign=subscript`）；快照 `:611-620` 的 baseline 重置条件未触发（段长与 selected_source_length 相等、无空白）。即**源 Run 继承**，非显式 format operation。
2. **Verify 期望 baseline 的来源**：来自 `expected_by_offset.get(offset) is None` 的**默认值**，不是原始 DOCX（原文两处正是 subscript）、不是 Plan map（该检查路径不使用/被精炼删除）、不是显式 format operation（两处都没有）、不是授权范围。PR head 中 MT08-A 是“先有期望、被兄弟 op 的词范围 pop 删除”；MT10-B 是“format-only target 的 find 无法在源定位，期望根本未生成”。
3. **语义是否一致**：不一致。Apply 把 map 的 `source_offset` 派生 Run 格式视为授权；Verify 的 script 路径只把显式 Pass-2 `format_operations` 视为授权。差异发生在 Verify 的期望构建函数（`fc6e354` 的 `_verify_inserted_script_scope:3561-3594`；`93fbf1ec` 的 `verify_script_integrity:3600-3647`），尤其词范围 pop 与 format-only target 缺少 map/find 定位。
4. **是否因复用/忽略/过滤 map、source Run alignment、authorized range、expected segment 而漏掉格式**：是。PR head `_independent_script_expectation` 只在 text target 用 map；`verify_script_integrity:3606-3647` 的 scoped-op 精炼会 `pop` 掉 map 派生期望；format-only target 无 map 且 `find=replace` 无法在源定位；调用者 `:4081-4109`/`:5146-5149` 只传显式 ops。快照侧更彻底：`_verify_inserted_script_scope` 完全不读 map/源 Run（只有另一条 format-integrity 路径读）。
5. **text + format 双失败是两个异常还是同一不一致重复报告**：**同一字符格式不一致被两个 target 结果重复报告，但成因按 target 不同**。MT08-A：text target 的 73 期望被兄弟 op 删除，format target 从未生成 73 期望；两者都报同一个 73。MT10-B：text target 完全通过（27 被正确期望并 preserved），只有 format target 失败（27 无期望）；同时 `character_format_integrity` 因只认显式 ops 也把 27 判违规。所以不是两个独立异常，也不是纯粹“两类检查重复报告”——它是**一个结构性 Verify 缺陷在不同 target 形态下的差异表现**。
6. **MT08-A 与 MT10-B 是否同源**：**同源**。共同 first bad state = Verify 的“插入字符 script 期望只由显式 format operation/contract 决定，源 Run 继承不被计入”这一授权模型差异。差异只是触发方式：MT08-A 为词范围 pop 删除已存在的 73 期望；MT10-B 为 format-only target 无 map/源定位导致 27 期望从未生成。
7. **其余 40 项为何通过**：它们的实际 script 要么没有源 Run 继承（普通 baseline 文本），要么其 script 恰好被显式 format operation/contract 覆盖并与输出一致（例如 MT08-A 的 63/74/103/104/160/161/250/251、MT10-B text target 的 27/59/60/134/135、cm-1 上标、O2/20 的下标位置）。关键结构差异是：**失败两项的 script 是唯一仅由 `replacement_format_map.source_offset` 从源 Run 继承、且没有对应显式 scoped op 覆盖的插入字符**。
8. **R8/R9/R11 测试为何没覆盖**：快照测试（`test_format_preservation.py:66-392`、`test_plan_compiler.py:34-250`、`test_revision_engine.py`、`test_two_pass_overlap.py`）均用合成输入：`θ is 10/20 degrees`、`Å ps-1`、`PlainItalicSubSup`、内联 `H~2~O`（由 markup 生成显式 op，而非原生下标 Run 经 map 继承）。没有用例同时具备：真实 15/9 段 map、原生下标 Run 跨 2 字符（源 `O2`）、`find==replace` 的 format-only target 兄弟 ops、以及“词范围 pop 删除 `O` 的继承期望”；`cm-1` 在测试中只作为纯文本出现。PR-only 的 `validate_replacement_format_map`/`_script_token_recovery` 等守卫在快照中不存在，快照测试也覆盖不到其 fail-closed 路径。

---

## 4. 因果图与结论

```
源 DOCX (2c7f55b8…)  原文 "O2" 整 Run 下标 / H2O "2" 单字符下标
  → 授权 Plan (7f7ccf72…)  text target replacement_format_map
        MT08-A [73,75)→source_offset=47 ; MT10-B [27,28)→source_offset=27
  → Apply document_engine.py:575-583 解析 source_offset 到源 Run
  → make_run:379-387 克隆 w:rPr(vertAlign=subscript)
  → :611-620 重置条件未触发 → R12 Marked OOXML 插入 Run 为 subscript（正确执行）
  → R13 Verify 期望构建：
        fc6e354: _verify_inserted_script_scope:3561-3594 只认显式 ops → 两处缺失期望
        93fbf1ec: MT08-A 词范围 pop(:3642-3644) 删除 73；
                  MT10-B format-only target find 不可定位 → 27 期望未生成
  → expected=None(baseline) vs actual=subscript → 4 failed → Verify 40/44
```

- **first bad state**：Verify 的 script 期望构建层——快照 `_verify_inserted_script_scope`（`fc6e354:co_reviewer_cli.py:3554-3594, 3611, 3617-3620`）与 PR head `verify_script_integrity`（`93fbf1ec:co_reviewer_cli.py:3606-3647, 3743-3761`）。最早产生错误预期的是“显式 op 独占授权 + 默认 baseline”的选择，以及词范围 pop / format-only target 无 map 定位。
- **downstream amplifiers / detection gaps**：① `:4110-4118`/`:5146-5149` 调用只传显式 ops；② 兄弟 format target 的词范围精炼把合法继承一起 pop；③ format-only target 被当作独立 replacement 验证；④ `character_format_integrity` 同样只认显式 ops（PR head `:3774-3778` 文档串明确“Apply-written replacement_format_map is never used as source of truth”），把 27 再报一次；⑤ 通过条件 `:5220-5229` 要求 script_integrity 通过，使单个假阳性直接导致整 target 失败。
- **not root cause**：Apply 的 `_build_mapped_insert_runs`、`make_run`、Plan 的 map、源 DOCX 本身——它们都正确执行了上游给定规则（真实下标确实存在于源 Run 与授权 map 中）。不得为了 PASS 而修改 DOCX、放宽 Verify 或改 expected result。
- **共同/独立**：共同根因（同一授权模型差异），两个不同的触发子路径。
- **仍无法确定的部分**：MT08-A 的字符 `O` 化学上是否应为 baseline，不能仅凭代码/字符是化学式判断——源 Run `O2` 两字符同为下标、map 忠实继承，而显式 contract 只授权 `[74,75)` 的下标，二者存在**上游授权内部不一致**。这需要作者决策并重新授权，不属于本次 Verify 缺陷，也不得在 R14 中“修复”。

---

## 5. 最小修复边界（只建议，不实施）

1. **主修复（PR head `93fbf1ec:co_reviewer_cli.py:verify_script_integrity`）**：把 `:3642-3644` 的词范围 `expected_by_offset.pop` 限制为“仅清除由其他显式 op 写入的期望”，不得清除由 `_independent_script_expectation`（即 Plan map + 源 Run 对齐）写入的期望；显式 op 仍按 `:3645-3647` 精确覆盖其 token。这样 MT08-A offset 73 的合法继承期望保留，offset 74/63/103/104/160/161/250/251 不变。
2. **format-only target**：当 `find == replace` 且 `applies_to_target_index` 存在时，script 期望应借用被绑定 prose target 的 `find/replace/replacement_format_map`（或直接跳过该 target 的独立 script_integrity，沿用 prose target 结果 + `format_operation_contract_integrity`）——现有 `character_integrity` 已有类似免重复逻辑（`:5179-5192`），应扩展到 script。这样 MT10-B offset 27 不再因 `find` 不可定位而丢失。
3. **快照 `fc6e354` 对应修复**：`_verify_inserted_script_scope` 要把 `_verify_paragraph_format_integrity`/`append_expected_segment` 已承认的 map 派生期望纳入 `expected_by_offset`（或在 map 存在且源 Run 可解析时跳过该检查），消除同一 Verify 内部两条路径的语义分裂。
4. **不破坏其他目标的原因**：改动只影响“期望集合”的构建，不触碰 Apply、DOCX 或任何授权文件；O₂/20、H₂O `2`、`cm-1` 的所有显式 op 期望保持原值；40 个通过项本无 actual/expected 不一致，补充合法期望只会消除假阳性。须保留 `validate_replacement_format_map` 的 `REPLACEMENT_FORMAT_MAP_UNAUTHORIZED_INHERITANCE` / `REPLACEMENT_FORMAT_MAP_SCRIPT_SOURCE_RUN_MISMATCH` 等 fail-closed 守卫，防止无源 Run 凭据的 script 被误放行。

**必要回归用例**：MT08-A（offset 73 `O` 继承、74 `2`、63 `2`、72 `v`、103/104、160/161、250/251 `-1`）；MT10-B（27 `2`、59/60、134/135 `-1`、162-166 `[35]`）；H₂O `2` 单字符下标 Run；O₂/20 下标与 `20` baseline 的边界；`cm-1` 上标；源 Run 对齐（多字符 `O2` Run vs 单字符 `2` Run）；插入增长段；兄弟 format-only target 无 map；`find==replace` 的 format-only target；显式 baseline op 与源继承冲突时的优先级。

---

## 6. 保护边界

- 未修改本地仓库、`E:\skills_maker\Co_reviewer`、PR 代码分支或 base；未新建 PR、未合并、未转 Ready。
- 未修改任何 Plan/receipt/Coverage/analysis/DOCX/既有报告；所有真实产物只读，SHA 前后不变。
- 未执行任何正式 CLI（Apply/Clean/Verify/Final Gate/confirm-verified）；只读复现仅调用纯函数。
- 仅提交脱敏诊断材料（offset、Run ordinal、格式状态、字段名、函数名/行号）；无源码、测试、Plan、receipt、论文正文、凭据。

**结论：ROOT CAUSE FOUND（PASS）。** 停止，等待在 GitHub 上设计最小代码修复；本任务不是开发授权。
