# 智能安全合规与等保测评助手 · Compliance RAG Assistant

[![Tests](https://github.com/carb6661/compliance-rag-assistant/actions/workflows/tests.yml/badge.svg)](https://github.com/carb6661/compliance-rag-assistant/actions/workflows/tests.yml)
[![MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

**0.14支持普通读者按引用核对原文。** 新接口在当前来源授权下返回精确片段、行号和同块有限上下文，帮助审阅者查看引用前后的限制条件。换版、撤权或恢复后的旧引用需要重新获取。[接口与运行步骤](docs/EVIDENCE_REPLAY.md) · [合成流程](examples/evaluation/evidence-replay.json)

0.13的离线双人标注校对继续提供问题包、来源清单和逐题分歧报告，供资料负责人组织独立审阅。[校对流程](docs/QUALITY_REVIEW.md)

**0.12支持条件化字段证据。** 同一字段支持按运维条件查询。服务端绑定条件原文坐标，遇到漏选、同键原文冲突或缺少依据时整组拒答。[接口、复现与升级步骤](docs/FACT_CONTEXT.md) · [合成报告](examples/evaluation/fact-context.json)

升级到schema6前停掉所有旧读写进程并私有备份。升级不重写旧卡片，不自动推断条件，也不改变自由问答；旧版本不能重新打开schema6库。

[验证记录](docs/VALIDATION.md)：本地658项测试通过，含35项引用核验专项；真实回环HTTP完成引用读取和换版后拒绝，wheel构建与路由导入通过。

0.11的知识库恢复流程继续保留：SQLite一致快照包含已提交WAL，严格manifest/摘要/结构/外键/历史核验，恢复只写全新私有目录；新身份使旧标签和游标失效，恢复事件与清权同事务。[恢复手册](docs/RECOVERY.md)和[合成报告](examples/evaluation/private-recovery.json)记录切换、故障与重新审阅验证。

这是可信本地管理员工具。bundle含完整私有资料和授权摘要，不是公开示例或陌生数据库导入器；SHA-256不是签名，没有加密、自动隔离旧服务/选主、硬RPO/RTO或掉电持久保证。维护者/可信本地读取仍可访问全库；API身份策略需另行复核。满10,000事件仍拒绝恢复新增事件，不绕过审计上限。

0.10仍保留每字段显式`comparison: fixed-duration`：完整标记值按有界语法换算精确秒，原quote/value不改写；所有授权候选先比较，再限制引用数量。月/年/工作日/上下限表达等不比较，任一字段不可比较则整组空answers。[语法/API与限制](docs/DURATION_COMPARISON.md)及[单位对照报告](examples/evaluation/fixed-duration.json)保留。

**这是操作者标记的显式字段查询，不是自然语言理解或事实真伪证明。** 维护者可能标错字段/否定句，系统不验证语义蕴含；新模式不调用LLM、不把旧评测gold或题目关键词装入线上。自由问答`/v1/ask`保持原样，不能用新模式的确定性演示冒充自由问答准确率提升。

0.10的天仅指固定24小时，不是任意日历、时区或法规语义的一天。若操作者从“至少3天”中只标记“3天”，程序不会补回遗漏条件；数量相同不证明两条要求等价。默认literal仍将72小时/3天视为不同字符串，定长比较必须显式选择。

0.3条件维护、0.4角色/租约、0.5来源ACL、0.6生成预算、0.7评测、0.8事务维护事件继续保留。0.9升级schema5，新增空标记表，不自动审核旧资料，迁移保留原来源/ACL ETag、向量/revision和审计边界；先停旧写者并私有备份。标记变更也受审计10,000事件上限约束，满后实际写入失败回滚。无自动归档、真实IdP、租户、全请求硬截止或费用预算，仍限单worker回环。

0.7新合成18题的事实/拒答合同继续回归：完整事实引用10/10、无答案仅拒2/8，**6题不充分返回和质量门禁失败仍保留**。[评测方法](docs/QUALITY_EVALUATION.md)及[历史逐题报告](examples/evaluation/quote-quality.json)保留，标注AI辅助原创、非独立人工盲测。真实LLM尚未联调，协议模拟与真实BGE分开报告。

使用 Python、FastAPI、SQLite 和 LangChain Document，在原有标题层级入库上补齐资料导入、持久查询、更新/删除、范围过滤、BM25/真实中文向量/RRF检索、证据回答、引用校验与追踪。适合安全工程师先定位资料依据、再人工核验的私有本地工作流。

默认BM25和原文抽取无需模型密钥；可选本地512维中文BGE和服务端环境变量配置的OpenAI兼容生成服务。真实BGE已运行，真实LLM服务尚未配置联调，不将适配层Mock当成真实模型结果。解析过程不执行文档指令、不渲染HTML、不抓取链接、不读取API请求指定的服务器文件。公开样本均原创合成，**不是等保标准条文，不能作为测评依据**。

## 本次做深了什么

- 普通读者可以核验当前获准引用。服务端核对来源版本与字符区间，返回同块上下文和高亮坐标，发布前复核修订与读权。
- 知识库可以演练恢复：真实WAL快照、摘要/结构/历史检查、全新目录和同事务恢复事件；新instance与ACL/标记重审避免旧权限、旧草稿复活。
- 单位比较有明确合同：严格非负十进制+秒/分钟/小时/天/周，不抽取句中数字、不近似月/年，Fraction全程不经过float；有理数分子/分母用字符串返回，避免客户端精度丢失。
- 显式字段必须全部有依据：最多5字段，任何缺失/字面冲突都返回空answers；不是选一段相近原文就判问题已回答。
- 标记接入真实来源生命周期：独立集合ETag防覆盖/ABA，正文或配置换版清除旧标记，标记/revision/审计同事务，发布前撤权/取消标记丢弃旧值。
- 知识维护留下事务证据：新增/替换/删除/授权变更与事件一起提交；日志写失败回滚，提交后断线不伪装成未提交，来源删除不级联擦除历史。
- 管理历史保持私有、有界、可导出：仅maintainer可读，稳定序号上界隔离后续提交；导出检查游标/字节/页数且不覆盖文件，满额不静默丢日志。
- 质量指标区分检索、完整事实引用和无答案拒答：空引用不算引用有效，超时/未配置模型不算成功识别无答案；报告绑定来源与标签指纹，逐题比较防止总分掩盖退化。
- 生成阶段有预算和回收：持续来字节也不能无限延长等待；真实子进程/本地协议实验验证超时、回收、取消及下一请求恢复，不把它冒充真实LLM。
- 资料级权限接入真实检索：SQL阶段排除未授权块及向量，BM25统计也限于授权语料；同标准/版本/级别的不同文件可分别授权。
- 权限与内容生命周期绑定：令牌轮换不继承、正文/配置变更清空读者、删除级联；授权CAS及修订复核覆盖旧授权和中途撤权。
- 将权限和容量边界接入真实RAG接口：reader不能维护或外传生成，默认锁定、正文前拒绝、逐身份滚动窗口、全局/身份/生成任务上限与取消后占用保留。
- 入库不再结束于JSONL：SQLite保存来源、规范化原文、块与可选向量；同源事务替换和级联删除，重启可查。
- 不靠大模型猜适用范围：标准编号、版本和安全级别必填，先过滤再计算检索分数。
- 不盲信生成答案：模型只选连续原文，服务端核对citation ID/quote/区间，生成期间知识变更则拒绝旧答案。
- 不用随机向量冒充语义：真实运行BGE-small-zh ONNX，模型及分词器摘要绑定索引，超512 token拒绝静默截断。
- 不只展示成功：20问开发集保留“相关但缺少事实”的拒答失败，混合检索也没有被包装成必然优于Dense。

详细入口：[固定时长比较](docs/DURATION_COMPARISON.md) · [字段证据合同/API](docs/STRUCTURED_FACTS.md) · [维护审计](docs/MAINTENANCE_AUDIT.md) · [事实评测](docs/QUALITY_EVALUATION.md) · [生成预算](docs/GENERATION_WORKERS.md) · [来源授权](docs/SOURCE_AUTHORIZATION.md) · [令牌启动](docs/ACCESS_CONTROL.md) · [实际运行](docs/RAG_GUIDE.md) · [背景/问题/方案/亮点/简历模板](docs/PROJECT_STORY.md) · [验证记录](docs/VALIDATION.md)

### 先验证一个完整业务流程

安装下面第1节的基础依赖后：

```bash
python -X utf8 -m compliance_rag.rag_cli evaluate
python -X utf8 -m compliance_rag.live_smoke
python -X utf8 -m compliance_rag.conditional_demo
python -X utf8 -m compliance_rag.access_demo
python -X utf8 -m compliance_rag.source_access_demo
python -X utf8 -m compliance_rag.generation_demo
python -X utf8 -m compliance_rag.audit_demo
python -X utf8 -m compliance_rag.facts_demo
python -X utf8 -m compliance_rag.durations_demo
python -X utf8 -m compliance_rag.recovery_demo
```

以上命令使用临时资料库，自动验证后退出。手动启动API请先按[权限指南](docs/ACCESS_CONTROL.md)在本机初始化随机令牌、加载服务端摘要策略，再用维护令牌运行 `examples/rag_api_client.py`；已有来源即停止且不覆盖。查询v2第三级进入记录返回含“180天”的原文与来源区间，数字只是虚构练习。模型配置仍仅服务端，不公开令牌或真实标准。

维护者演示不代表普通用户能查整库。reader/analyst使用前，按[来源权限指南](docs/SOURCE_AUTHORIZATION.md)审阅正文，再用 `examples/manage_source_access.py`读取ACL并携带access_etag设置读者；未授权返回no_evidence，合法内容更新后也需重审。

### 已测结果与没有解决的问题

新18题回归集（10有答案/8无答案，与下方旧开发集不同）：BM25、真实BGE Dense及Hybrid均全事实检索10/10、完整事实引用10/10、无答案拒答2/8。固定报告：[BM25](examples/evaluation/quote-quality.json)、[Dense](examples/evaluation/quote-quality-dense.json)、[Hybrid](examples/evaluation/quote-quality-hybrid.json)。`python -X utf8 -m compliance_rag.quality_eval run --gate`实际退出3；**绿色Tests验证复现，不等于质量门禁通过**。没有真实LLM生成质量或独立人工标注效果结论。

在12块原创资料、20个手写开发问题上（16可回答、4不可回答；非独立测试集）：

| 模式 | Hit@3（16题） | MRR@3 | 不可回答拒答（4题） |
| --- | --- | --- | --- |
| BM25 | 16/16 | 0.96875 | 3/4 |
| BGE Dense（真实本地模型） | 16/16 | 1.0 | 3/4 |
| RRF Hybrid | 16/16 | 0.96875 | 3/4 |

过高0.72阈值曾使Dense仅命中1/16，调整开发阈值0.50后恢复；[修正前记录](examples/evaluation/semantic-before.json)保留原始分数。未过滤的BM25基线有38个越版本/级别hit，正确过滤后为0。以上不是生产准确率、真实LLM答案质量或“消除幻觉”的证明；拒答仍有反例，详见项目复盘。

## 为什么有实用价值

等保知识入库的常见错误不是“没有切成足够小的块”，而是把第二级条款带到第三级、把不同安全类混在一起，或回答时无法回到原文。此模块优先解决这些问题：

| 实际问题 | 本项目处理 | 可核验证据 |
| --- | --- | --- |
| 不同资料标题深度不同 | 语义别名 + 标题栈，不固定 H3 必须是安全类 | 任意标题深度、编号及 Setext 标题测试 |
| 级别切换后误继承 | 同级出栈，标准/级别变化时重置下级字段 | 缺失安全类的错误样本及修复样本 |
| 同名条款被合并 | 标题位置、源文件及配置摘要参与块 ID | 第二级/第三级同名条款测试 |
| 切分后找不到原文 | 字符区间、行号、源码摘要和内容摘要 | 每个块都做源码切片比对 |
| 表格或围栏被硬切 | 以 Markdown 块为原子，超长保留并警告 | 超长表格、列表和代码测试 |
| 有一部分错误仍被当成入库成功 | 严格模式阻止整体成功；部分模式显式标注 | CLI/API 门禁测试 |

可用于：知识库入库预检、标准目录结构修复、向量化前准备、按级别/安全类过滤、检索结果引用。**不能替代标准合法获取、原文审校、人工测评或法律判断。**

## 1. 安装与快速运行

Python 3.11—3.13；推荐独立虚拟环境。安装依赖需要网络，入库不调用外部服务。

```bash
git clone https://github.com/carb6661/compliance-rag-assistant.git
cd compliance-rag-assistant
python -m venv .venv
```

Windows PowerShell：

```powershell
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.lock
```

macOS/Linux：

```bash
source .venv/bin/activate
python -m pip install -r requirements.lock
```

若不便激活，Windows 使用 .venv/Scripts/python.exe，macOS/Linux 使用 .venv/bin/python。requirements.lock 固定本次测试版本，requirements.in 和 pyproject.toml 保留版本范围；升级应重新验证，不盲目覆盖锁文件。

解析合成样例：

```bash
python -X utf8 -m compliance_rag parse examples/standards --out output/demo.jsonl --diagnostics output/diagnostics.json
python -X utf8 -m pytest -q
```

预期：1 个文件，6 个可入库块，0 个错误，0 个警告；前言被明确排除并留下 info 诊断。完整预期结果见 [documents.jsonl](examples/expected/documents.jsonl)。

重复写同一输出默认拒绝；需要覆盖自己已确认的报告时添加 --force。output/ 与 private-docs/ 被 Git 忽略，但忽略规则不是访问控制。

## 2. 真实标准如何接入

1. 自行合法取得并核对 Markdown；不要将受限标准全文、客户资料或测评证据上传公开仓库。
2. 复制 [真实标准配置模板](examples/real-standard-config.template.json)，保存到 private-docs/config.json。
3. 将 standards 中的键改成 Markdown 实际标准标题；name/code/edition 填经核对的名称、编号和版本，真实材料设置 synthetic=false。
4. 确认级别、要求类型和安全类标题的实际写法；需要时配置 level_aliases、security_classes、requirement_types。
5. 先只检查，不输出入库文件：

```bash
python -X utf8 -m compliance_rag parse private-docs --config private-docs/config.json
```

6. 逐项修复诊断，再导出：

```bash
python -X utf8 -m compliance_rag parse private-docs --config private-docs/config.json --out output/real-documents.jsonl --diagnostics output/real-diagnostics.json
```

目录递归处理所有 .md 文件，最多 32 个；请使用专门的标准目录，不把普通 README 混进去。解析器不根据正文猜测安全级别，不根据文件名猜测标准版本，也不默认所有内容都是“安全通用要求”。

[国家标准公开页面](https://openstd.samr.gov.cn/bzgk/std/newGbInfo?hcno=BAFB47E8874764186BDB7865E8344DAF)列出 GB/T 22239-2019《信息安全技术 网络安全等级保护基本要求》。模板只示范元数据映射，不转载条文，也不证明任何本地文件等同于官方原本；具体适用版本应另行核实。

更多配置及限制见[入库说明](docs/INGESTION.md)。

## 3. Document 与元数据

输出每行一个 LangChain 兼容对象：

```json
{
  "page_content": "原创教学正文……",
  "metadata": {
    "标准名称": "教学等保结构样例",
    "标准编号": "DEMO",
    "标准版本": "synthetic-v1",
    "安全级别": "第三级",
    "安全类": "安全物理环境",
    "要求类型": "安全通用要求",
    "条款标题": "8.1.1.1 进入记录（原创练习）",
    "标题路径": ["教学等保结构样例", "8 第三级安全要求", "..."],
    "来源文件": "synthetic-standard.md",
    "起始行": 43,
    "结束行": 44,
    "起始字符": 0,
    "结束字符": 10,
    "源文件SHA256": "...",
    "内容SHA256": "...",
    "配置SHA256": "...",
    "块ID": "...",
    "子块序号": 1,
    "是否教学示例": true,
    "来源信任": "unverified",
    "解析器版本": "0.1.0"
  }
}
```

上面仅为字段说明，省略号和位置数字不是可验证样例；实际值请查看检入的 JSONL。所有输出块都经 Pydantic 检查必填标准、级别及安全类；无法确定的正文进入诊断而不伪造字段。

源码先移除开头 BOM 并将 CRLF/CR 统一成 LF。字符区间为**规范化文本的 Python Unicode 字符索引 [start, end)**，行号从 1 起且首末均包含。page_content 是该区间的原样切片，不额外加入父标题；源文件 SHA-256 则对应原始文件字节。因此“规范化切片”和“原始字节摘要”用途不同。

标题路径包含原始标题文字及编号，所属标题行可定位其上下文。长段落的子块有各自精确位置；同一原子块过长则保持完整。块 ID 绑定解析器版本、配置、来源标签、原始文件摘要及位置，不是跨版本的语义去重 ID。

## 4. 接入现有 RAG

Python 中直接取得 Document：

```python
from compliance_rag.parser import parse_file, embedding_text

result = parse_file("examples/standards/synthetic-standard.md")
if result.errors:
    raise RuntimeError("先修复诊断，不要将不完整批次送入向量库")

documents = result.documents
# 你的向量化流程可以使用：
texts = [embedding_text(doc) for doc in documents]
metadatas = [doc.metadata for doc in documents]
```

embedding_text 显式加入标准、版本和标题路径，避免外接向量化时丢失父标题。它不修改原始 page_content。0.2另提供持久知识库、本地BGE及证据选摘流程，见 [RAG使用指南](docs/RAG_GUIDE.md)；本节仍保留第一阶段对外Document接口。

不接任何外部模型也可验证元数据过滤：

```bash
python examples/filter_chunks.py output/demo.jsonl --level 第三级 --security-class 安全物理环境
```

预期找到 1 个块并显示来源区间。这是精确字段过滤演示，不是语义检索，也不是等保结论。

## 5. FastAPI 本地接口

```powershell
python -m compliance_rag.access output/access
$env:RAG_ACCESS_JSON = Get-Content -Raw -Encoding utf8 output/access/access.json
python -m uvicorn compliance_rag.api:app --host 127.0.0.1 --port 8000 --workers 1 --no-access-log
```

- GET /health：版本与阶段。
- POST /v1/parse：接收 text、source_name、config 和 mode（strict/partial）。
- GET /openapi.json：维护者带Bearer令牌读取接口文档；浏览器Swagger页关闭。

另开终端（解析JSON格式保持不变，0.4新增认证）：

```powershell
$env:RAG_API_TOKEN = (Get-Content -Raw -Encoding utf8 output/access/maintainer.token).Trim()
python examples/api_client.py
```

API 使用同一解析模块。严格模式有结构错误返回 422 且 documents=[]；显式 partial 模式返回 200/status=partial，调用方必须检查 status，不能只检查 HTTP 成功。请求模式错误返回 422，非 JSON 返回 415，超过 2 MiB 请求体返回 413；文本本身还限制 UTF-8 1 MiB。

API不接受文件路径、远程URL或任意上传保存位置，不提供抓取功能。来源名称仅作相对标签，不用于读文件。接口与来源ACL见使用指南。**已有来源读ACL、静态角色、单进程额度及外部选摘预算，仍无租户命名空间、段落ACL、全请求硬截止或费用预算；保持单worker回环运行。** TrustedHost、版本过滤和ETag不能代替授权。

## 6. 修复前后实验

```bash
python -X utf8 -m compliance_rag parse examples/invalid/missing-class.md --out output/blocked.jsonl
python -X utf8 -m compliance_rag parse examples/repaired/missing-class-fixed.md --out output/repaired.jsonl
```

| 输入 | 实际预期 | 为什么 |
| --- | --- | --- |
| 缺少安全类的原始样本 | 返回 2，严格模式不创建新导出 | 第三级不能沿用第二级已退出作用域的类别 |
| 补充安全类的修复样本 | 返回 0，导出 2 块 | 两个级别各有明确安全类 |

这里修复的是**文档结构**，不是宣称修复了真实系统的安全控制。若已有旧输出，严格失败不会删除它；必须以本次状态和摘要判断，不把旧文件误认新结果。

默认严格是建议入库流程。--allow-partial 只导出已校验的有效块并返回 1；元数据不完整的部分依然不导出，也不能据部分结果宣称整个标准已覆盖。

## 7. 安全边界与限制

- 来源信任始终 unverified；哈希不证明标准真实、完整、有许可或适用。
- 文档中的命令、代码和链接作为数据保留，不执行。它们仍可能影响未来的大模型，本模块**不是提示词注入防火墙**。
- 标题结构错误、遗漏条文、图片内文字、OCR错误、未配置别名或不规范 Markdown 需要人工处理。
- 标准标题、级别及类别依赖显式配置和层级，不能保证原文语义正确；只有来源审核能进一步提高可信性。
- 暂不处理PDF、Word、跨文件标题继承或自动合规判断；0.2已补本地向量、检索与引用问答，但生成质量仍需真实服务及独立数据验证。
- 字符目标不是 token 上限；超长表格/列表/围栏可能超过目标，需要按下游模型容量复核。
- 每文件 1 MiB，每批最多32个文件及10,000个块；API请求体2 MiB。这些是保护上限，不是实测性能承诺。
- JSONL 与诊断为文件级原子写入，不是多文件事务。使用本地支持硬链接的文件系统；IO失败时检查各输出状态。
- 真实文件及结果可能含受限内容；不自动脱敏，不上传客户测评资料。

详细[威胁模型](docs/THREAT_MODEL.md) · [安全使用](SECURITY.md) · [实际验证记录](docs/VALIDATION.md)。

## 8. 工程结构与岗位能力

```text
compliance_rag/
  models.py       配置与中文元数据验证
  parser.py       语法树、标题栈、原文区间与Document
  __main__.py     批处理、入库门禁、JSONL与原子输出
  api.py          本地FastAPI与有界/无歧义JSON请求
  knowledge.py    SQLite事务来源/块/向量存储与范围过滤
  conditions.py   来源条件、严格If-Match/If-None-Match合同
  access.py       随机令牌初始化、角色、滚动频率和双生命周期租约
  authorization.py  服务端只读身份与凭据绑定的来源授权
  source_access_demo.py  真实RAG来源隔离/撤权/更新重审实验
  access_demo.py  实际RAG路由的权限/容量合成实验（本地selector替身）
  conditional_demo.py  旧草稿/ABA/并发写真实合成验证
  retrieval.py    中文词项BM25、余弦、RRF
  embeddings.py   可选真实中文BGE、文件摘要、token门禁
  generation.py   兼容模型、原文引用验证、revision复核、trace
  isolated_generation.py  生成预算、固定进程、管道边界与回收容量隔离
  provider_worker.py  私有JSON协议、单次兼容选摘，不持有数据库
  generation_demo.py  真实进程/回环模拟服务与RAG恢复实验，非LLM
  rag_api.py      知识库/检索/问答/追踪接口
  rag_cli.py      持久知识库CLI与评测入口
  evaluation.py   20问合成对照评测
  quality_eval.py 来源绑定事实/拒答评分、原始响应重放和逐题比较
  audit.py        schema4维护事件、事务写入、固定上界分页
  audit_export.py 维护者回环API私有导出，原子创建文件
  audit_demo.py   实际SQLite/ASGI故障、删除重启与分页实验
  facts.py        来源切片标记、集合CAS、授权后全字段覆盖/冲突检查
  facts_demo.py   新合成灯塔规程的结构化证据流程，非独立人工审核
  durations.py    有界固定时长语法、精确有理数和无损JSON规范量
  durations_demo.py  同范围多来源单位表达对照，非语义质量评测
examples/
  standards/      原创合成标准
  invalid/        结构缺陷样例
  repaired/       结构修复样例
  expected/       精确可重现输出
  quality/        4份新合成手册、18题、来源摘要与逐项事实锚点
tests/            溯源、作用域、切分、CLI和API测试
docs/             使用、威胁模型及验证记录
```

可展示安全知识工程、RAG数据准备、数据来源治理、输入校验、API边界和自动化回归能力；不虚构真实测评经验或企业部署。面试可解释：为什么不能固定每一层的语义、为何默认拒绝不完整入库、如何验证源码位置、以及切分正确为什么不等于结论正确。

许可证 MIT，仅覆盖本项目原创代码、文档和合成样本；不自动覆盖用户导入的标准或第三方资料。
