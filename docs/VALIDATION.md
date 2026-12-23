# 验证记录

## 0.14 按来源授权核验引用原文（2026-12-23）

Windows/Python3.12.8完整658项通过（135.78秒），新增35项，pip check通过。wheel隔离构建成功，从wheel导入FastAPI后确认新路由及请求schema可用。仅使用临时原创合成库，schema6沿用现有持久格式。

- [山谷流程](../examples/evaluation/evidence-replay.json)实际运行SQLite与ASGI。reader读取完整来源403，获准引用核验200，原文上下文含隔离演练条件且截掉相邻安全类。隐藏来源404，换版并重授后旧引用404，新引用显示47天，随后撤权404。
- 新增专项重放问答引用及字段引用、绝对字符/行号和相对高亮坐标，覆盖BOM/CRLF、emoji、重复句子第二个位置、零和最大上下文、跨块/范围/摘要/标签错误、隐藏元数据损坏、凭据轮换、恢复instance变化、读取不写trace/审计，以及发布复核撤权。三种查询角色均通过实际认证与来源权限验证。
- 真实Uvicorn回环HTTP新增引用读取200、换版后旧引用404，旧角色401/403/200/403、条件428/200/412/412、来源ACL及5条维护事件导出继续通过。新流程未调用真实LLM，没有新增语义生成效果测量。
- 125个拟公开文件经Local Secret Scanner检查，11个既有匹配逐项仍为运行时随机生成、配置/环境字段引用及合成变量。新增材料、标记和报告为AI辅助原创合成，未纳入实际凭据、私有数据库、个人数据或受限标准。MIT和.gitignore保留。Workflow Trust Auditor对当前工作流静态子集0发现，本地Markdown链接检查通过。

[接口、限制与复现](EVIDENCE_REPLAY.md) · [背景、技术问题、方案、亮点和简历模板](PROJECT_STORY.md)。来源读权是完整文件粒度，最终检查与发送之间仍有窗口。原文可核验后，来源真伪及条件语义仍由审阅者核对。

## 0.13 双人校对评测标注（2026-12-21）

Windows/Python 3.12.8 完整623项通过，新增20项（132.12秒）。pip check通过。隔离构建生成 `compliance_rag_assistant-0.13.0-py3-none-any.whl`，从wheel导入新CLI后可复现同一核验报告。原Uvicorn回环HTTP通过。

- [五题校对报告](../examples/evaluation/quote-review.json)由CLI实际产生，`--gate` 退出3。两份AI辅助模拟提交留下1题已接受、1题待定、1题答拒分歧、1题证据分歧和1题草稿分歧。归档目录应选90天的引用，草稿用了交接记录的45天。程序把这一项交回组织者处理。
- [专项](../tests/test_quality_review.py)覆盖正确意见、错包摘要、重复审阅标识或题号、缺题、伪造和跨范围锚点、重叠重复引文、备选证据与全事实区别、草稿修订、输出不覆盖及隐私回显。私有来源分类用同一合成材料模拟，真实本地抽取走现有SQLite问答，验证来源元数据及LLM分支在读取服务配置前停止。
- 拟公开119个文件运行Local Secret Scanner。11个既有匹配为随机生成、配置或环境字段引用和合成变量，逐项核对未见实际凭据。新增公开资料为原创合成手册及练习标注，MIT与.gitignore保留。Workflow Trust Auditor静态规则子集为0发现，工作流新增实际CLI报告和退出码复现。
- [工程CI](https://github.com/carb6661/compliance-rag-assistant/actions/workflows/tests.yml)同时回归旧18题门禁。双人核验检验标签一致性；独立人工审阅准确性、实际生成服务及原问答无答案拒答仍需单独验证。私有校对仅使用临时合成资料。

[操作与边界](QUALITY_REVIEW.md) · [技术复盘和简历模板](PROJECT_STORY.md)

## 0.12：条件化字段证据（2026-12-20）

Windows/Python3.12.8完整 **603项通过**（146.47秒），584项保留，新增19项；pip check无冲突，无新增依赖。只用临时合成库，未打开或迁移用户私有库。[工程CI](https://github.com/carb6661/compliance-rag-assistant/actions/workflows/tests.yml)包括全部测试、新演示与原诊断。

- [合成对照](../examples/evaluation/fact-context.json)实际使用FastAPI ASGI和SQLite：原两值冲突；重新审核后选条件得到72小时和6小时，分别换算259200和21600秒；漏选、未知键、未授权均无相关值，漏选答案不含已匹配的另一字段。条件与值的原文范围逐字复核。标记及数据AI辅助原创，非独立人审。
- 19项专项覆盖全部候选、第6条同键条件冲突、隐藏来源不影响可见候选、字面与显式定长比较、范围无回退、坐标/类型/伪造文本拒绝、改键CAS与换版清空、发布复核撤权，以及schema5/6备份恢复。原schema5记录、revision和审计保留；另从已提交0.11代码在临时目录实际启动Python，确认重新打开schema6报schema mismatch。旧进程仍需人工停掉。
- 原Uvicorn回环HTTP通过，维持原条件写入、ACL、审计及定长字段流程；新条件演示为ASGI，不把它写成公网联调。批准使用的真实本地512维BGE另在禁socket/DNS的既有smoke下验证：schema6恢复保留向量和身份，重授权前BM25/Dense/Hybrid无命中、重授权后hit与score保持。它不是本版新增的语义能力；未调用真实LLM。
- 拟公开111个文件经Local Secret Scanner检查，11条命中均为既有随机生成、配置字段/环境引用及合成测试变量；逐项检查未见真实凭据。新示例只含原创合成内容；MIT与.gitignore保留。Workflow Trust Auditor对本次工作流的静态规则子集报告0发现。

[接口、风险与升级](FACT_CONTEXT.md) · [背景、问题、方案、简历模板和面试复现](PROJECT_STORY.md)。同键同文不能证明完整语义，标记者可能选错或漏标。旧18题无答案拒答2/8仍为既有基线，CI验证其可复现并保留失败，不把新结构化条件演示计作自由问答质量改善。

## 0.11：私有快照与保守恢复（2026-12-14）

Windows/Python3.12.8完整 **584项通过**（142.55秒），原538项保留，新增46项；pip check无冲突，无新增依赖。应用0.11.0，schema5/parser0.1.0及原线上问答合同不变；仅在临时原创合成库恢复，未打开/迁移用户私有资料库。

[功能CI](https://github.com/carb6661/compliance-rag-assistant/actions/runs/49270949487)对应`b97338927a9abc0b86871f3894e36545c0a80083`：Windows/Linux × Python3.11/3.12/3.13六组全部成功，实际日志每组584 passed、pip check通过，新recovery_demo及原真实HTTP/业务演示通过。18题诊断明确quality_gate=FAILED与相同6题；绿色Tests仅验证工程/报告复现，不能写成问答质量达标。基础CI不装可选BGE或调用真实LLM，真实BGE为下述本地独立验证。

- [固定业务报告](../examples/evaluation/private-recovery.json)：实际SQLite/ASGI将备份revision3恢复为新instance的revision4，原库备份后撤权也为revision4；读ACL/字段集合各清1组，三个旧标签412、旧审计游标409。重授ACL仍无字段答案，再显式审阅后返回21天；6条历史包含原3事件、恢复及新2次审核，原bundle不变。AI辅助原创材料/标记计划，非独立人工审核或LLM。
- 真实WAL夹具固定未checkpoint提交进入备份，复制进度期间再提交被排除；另有未提交revision999排除。表级比对原设置/来源/块/读ACL/字段/trace/事件，备份过程不调用会建表/迁移的KnowledgeStore；恢复保留来源/块/向量字节与历史，删除当前授权/字段/trace、轮换instance并追加恢复事件。
- 摘要/计数/布尔类型/重复键/截断/超限/sidecar/多余文件，以及重算摘要后的旧schema/缺事件/不合理历史边界/外键损坏/额外表/view/trigger/缺表均拒绝；这是受信小型库的结构/意外损坏检查，不是恶意SQLite安全沙箱、完整语义校核或签名认证。
- 审计插入前后注入异常，候选库epoch/读ACL/字段/revision/序列全部回滚；满额仍失败、不绕过审计容量。回执模拟磁盘失败不发布canonical库；复制后字节变更拒绝；已有空目录/文件不覆盖，4个并发恢复只有1个目录创建者成功，原文件保留。
- 实际Python CLI子进程执行backup/verify/restore退出0，仅状态/计数；重复输出/缺源退出2，错误不回显私有路径，缺源不生成空源库。空库和同bundle两次独立恢复均创建不同instance；中文、空格、#路径URI编码及512/4096/65536页预算覆盖。
- 可选真实512维BGE在禁止socket connect/DNS下通过新恢复检查：实际vector BLOB及embedding身份保留，BM25/Dense/Hybrid恢复后未重授均无hit，重授后hit/score与原库一致；模型已在本地准备，无新下载。原20问Hit@3=1、无答案3/4及原ACL三模式回归通过，不作为新质量提升；二维向量单测明确仅协议夹具，不冒充真实模型。
- 原live_smoke实际Uvicorn回环HTTP通过：旧条件428/200/412/412、角色401/403/200/403、来源ACL、5事件导出及字段/时长流程保留。新恢复业务演示是进程内ASGI，未冒充另一轮真实HTTP恢复接口；没有公开恢复API，也没有真实LLM调用。
- 拟公开106个文件Local Secret Scanner有11条规则匹配，逐项仍是2处运行时随机令牌生成、2处配置字段引用、3处客户端环境取值、4处明确合成测试引用；新恢复demo令牌运行时随机生成，备份/回执只在临时私有目录。无真实凭据/客户或受限标准上传，不写成0匹配或完整泄漏证明。Workflow Trust Auditor对当前CI为0项静态子集发现，不能证明完整供应链安全；MIT/.gitignore保留。

[实现/限制与手工切换](RECOVERY.md) · [背景/实际问题/方案/亮点/简历与面试复现](PROJECT_STORY.md)。没有加密、自动隔离旧服务、硬RPO/RTO、掉电持久保证或正式审计归档；外部身份策略需人工复核，满额恢复仍失败。旧18题自由问答无答案仅拒2/8与6题不充分返回未改，不把工程恢复成功写成AI效果提升。

## 0.10：显式固定时长策略与精确派生值（2026-12-12）

Windows/Python3.12.8完整 **538项通过**（57.95秒），原479项保留，新增59项；pip check无冲突，无新增依赖。应用0.10.0，schema5/parser0.1.0保持，无资料迁移或旧卡/ETag/审计改写；仅操作临时合成库。

[功能提交CI](https://github.com/carb6661/compliance-rag-assistant/actions/runs/48965755343)对应`a88e3ea1a9569911e91b01d087707b436ad4b8b3`：Windows/Linux × Python3.11/3.12/3.13六组全部成功，逐项日志均538 passed、pip check通过，新durations_demo、真实HTTP和原业务演示通过。基础CI不下载BGE或调用LLM；旧18题诊断仍明确quality_gate=FAILED及相同6题，不把代码测试通过当作语义质量门禁通过。

- [新轨道样本](../examples/facts/duration-policy.md)/[固定报告](../examples/evaluation/fixed-duration.json)真实SQLite+ASGI：72小时/3天默认literal冲突，显式策略精确259200秒；90分钟/1.5小时精确5400秒；引用和值保留原表达。隐藏1月来源不影响可读数据，授权后fact_value_not_comparable，整组无部分值。计划AI辅助原创，不是独立人工或真实标准评测。
- 59项专项覆盖5固定单位/小数/零/前导零/最大有理数、29组非法类型或日历/上下限/指数/空白/Unicode/超限输入；0.1秒与0.100001秒不近似合并，分子377999999999999622以字符串往返JSON不丢位。
- 证明旧literal四字段响应及Slot对象SDK输入保持；同一请求可选不同策略、同字段重复策略拒绝；第6授权候选不能被引用上限隐藏；不可比较第二字段清空第一字段派生结果，发布前撤标也清空。查询前后标记集合、ETag、revision和审计相同。
- 明确保留“至少3天”只标“3天”仍被换算的accepted限制例；不是否定/条件/要求等价证明。策略非法值HTTP422且不回显输入，规范量JSON是字符串而非可截断大整数。
- live_smoke实际Uvicorn回环HTTP将原合成180天换为15552000秒，原值/引用、角色401/403/200/403、条件维护428/200/412/412、来源授权/换版清卡及5维护事件均保持。真实512维BGE在禁止socket/DNS下回归旧20问及来源ACL，旧指标保持；未调用真实LLM，旧18题仍2/8拒答/6题失败。
- 101个拟公开文件经Local Secret Scanner有11处匹配，逐项核查为运行时随机生成、环境/设置引用或明确合成测试，无真实凭据字面量；新样本/标记计划AI辅助原创，未纳入私有库/策略/权重/原始导出或受限资料。Workflow Trust Auditor对当前工作流0项静态子集发现，文档本地链接无缺失；这些检查不证明完整安全，未把规则匹配数写成0。

[设计/语法/API/局限](DURATION_COMPARISON.md) · [背景/问题/方案/亮点/简历/复现](PROJECT_STORY.md)。数量规范化不代替独立语义审核；真实生成、字段条件治理、IdP/归档/恢复等仍待完成。

## 0.9：显式字段、操作者标记与来源生命周期（2026-12-06）

Windows/Python3.12.8完整 **479项通过**（64.40秒），原440项按schema5及新审计状态合同回归，新增39项；pip check通过，无新增依赖。应用0.9.0，parser0.1.0不变；只操作临时夹具，未打开或迁移用户工作区私有库。

[功能提交CI](https://github.com/carb6661/compliance-rag-assistant/actions/runs/47608076509)对应`9943c55b3eadb7f5248d13a02f36e219188ea6ed`：Windows/Linux × Python3.11/3.12/3.13六组全部成功，逐项日志均479 passed、pip check通过，新facts_demo、真实HTTP及原业务演示通过。基础CI不下载BGE或调用LLM；真实BGE仅本机可选集成。旧18题诊断仍明确quality_gate=FAILED和相同6题清单，没有把测试绿色改称问答质量通过。

- 新原创灯塔规程/显式标记计划通过真实SQLite+ASGI完整演示：字段值21天/150天，缺失/部分/错版本整组空answers；无授权不见标记、未授权37天不影响21天，授权冲突后拒答；正文替换清2卡及原读者，旧集合标签412。2条source_facts_replaced事件来自服务端maintainer，事件无明文值。[固定JSON](../examples/evaluation/structured-facts.json)不含令牌/私有路径/随机标签。
- 39项专项覆盖精确引用/值区间及重开持久化、范围边界、来源读ACL/凭据轮换、隐藏损坏JSON证明SQL先过滤、独立集合CAS/ABA/no-op、8并发1更新/7冲突、正文换版/删除重建清除标记、事件插入前后/满额回滚、发布前撤权或清空集合时丢弃全部值。
- 严格卡片/请求模型拒绝伪造value/quote/actor、布尔或越界区间、跨source块、空白值、重复或超20卡；最多5唯一字段，普通用户不读维护上下文，401/403/no-store及前置条件428/412回归。字段标签/否定句是否支持值仍不由程序证明。
- 独立历史schema4 SQL夹具保留旧来源/块/向量/ACL/审计及revision，新增空标记表；故障回滚新表/schema及同次旧迁移，不回填审核人。旧schema1/2/3夹具继续迁移到5。卡片query函数本身不调用embedding/LLM。
- live_smoke实际Uvicorn回环HTTP走标记、字段查询、来源授权、正文换版清1卡、删除后5事件；原角色401/403/200/403和条件维护428/200/412/412保持。真实512维BGE在禁止socket/DNS下重跑20问及来源ACL三模式，原Hit@3=1/无答案3/4保持；未调用真实生成服务。新18题自由问答回归仍2/8拒答、6题失败，未换分母或把结构化演示冒充该集效果提升。
- 95个拟公开文件Local Secret Scanner有11处规则匹配，逐项复核为随机生成/环境读取/设置引用/明确合成测试，无实际凭据字面量；新增标记计划与样本为AI辅助原创，没有标准全文/客户资料/私有导出。Workflow Trust Auditor对当前工作流0项静态子集发现，不能当完整安全认证；文档本地链接无缺失，MIT和.gitignore保留。

[字段合同/操作/局限](STRUCTURED_FACTS.md) · [背景/设计/技术问题/方案/亮点/简历/复现](PROJECT_STORY.md)。新数据与标记计划AI辅助原创，非独立人工审核、真实标准或测评结论；来源可信性、字段语义、单位推理、独立自然语言映射仍待验证。

## 0.8：事务维护事件、分页及私有导出（2026-11-24）

Windows/Python3.12.8完整 **440项测试通过**（55.71秒），原385项按schema4/当前版本合同回归，新增55项。基础pip check无冲突，无新增第三方依赖；应用0.8.0，parser0.1.0不变。只迁移临时夹具，未打开/升级工作区私有资料库。

[最终功能CI](https://github.com/carb6661/compliance-rag-assistant/actions/runs/45423348444)对应`6c8f826c15e661869a08ad0d72802b0eb84e9fa7`：Windows/Linux × Python3.11/3.12/3.13六组全部成功，逐项日志均440 passed、pip check通过，真实HTTP/新audit_demo及旧业务演示通过。18题诊断仍明确quality_gate=FAILED及相同6题，测试绿色不代表回答质量通过。此前CI临时脚本导入失败已修复，未将取消的任务记为成功；默认导出页大小也已改为100以匹配默认准入额度，专项55项及真实HTTP复核通过。

- 实际SQLite/ASGI固定实验：创建→授权→替换清空1读者→删除后重开保留4事件，revision1..4、API actor来自服务端认证。读取401/403/200；旧标签412、no-op无事件。SQLite trigger在事件插入处ABORT时HTTP503，来源/ETag/revision/历史不变，解除故障后删除成功。[固定JSON](../examples/evaluation/maintenance-audit.json)无随机令牌/ETag/私有路径/原文。
- 四类变更在event插入前后故障，逐行快照核验sources/chunks/ACL/settings/事件/sqlite_sequence全部回滚；8个同旧标签只有1提交/1事件，6个独立来源提交获得唯一顺序revision；8并发争最后事件容量1成功/7失败。满额读/no-op保留，实际写HTTP503/CLI退出5。
- 维护者专属、no-store、伪造body actor422/伪造头不改变归属、强类型cursor及跨库409；提交后实际ASGI send异常仍保留已提交删除事件。逻辑配置身份不是IdP或自然人认证，没有记录失败尝试。
- 独立schema3 SQL夹具保留原文/块/向量/ACL/source ETag/revision/instance，起始revision=9、不虚构旧历史，首次后续事件revision10；迁移故障回滚表/边界/schema，8次并发打开一致。schema1/2旧夹具回归到schema4，schema4缺事件表不静默重建。
- 固定上界分页排除首轮之后的新提交。52事件通过真实ASGI导出50+2页；导出器拒绝重复/未来序号、换快照、卡住游标、提前结束、超512KiB页、非法URL/凭据；错误不回显输入。原始导出只写私有output，不公开。
- live_smoke另启真实Uvicorn回环HTTP，保留原401/403/200/403及428/200/412/412；导出器实际HTTP读取删除后4事件及服务端actor。真实BGE在禁止socket/DNS下重跑旧20问和两块ACL三模式，512维/token门禁通过，旧20问Hit@3=1、无答案3/4；未调用真实LLM或改动检索质量策略。新18题回归仍2/8拒答/6题失败，历史报告原样保留，版本归一化不放松其他字段检查。
- 89个拟公开文件Local Secret Scanner有11处匹配，逐项核查为2处运行时随机token生成、2处设置字段引用、3处客户端环境取值、4处明确合成测试引用；新增demo运行时随机令牌/导出客户端环境读取及合成测试也单独检查，无真实凭据字面量。不是0匹配或完整泄漏证明；未纳入私有策略、数据库、权重、原始导出或第三方受限资料。
- Workflow Trust Auditor对更新工作流0项静态子集发现，不能证明完整供应链安全；README/SECURITY及docs的本地链接检查无缺失。MIT和.gitignore保留，已有用户未提交内容未被覆盖。
- 首轮功能CI的测试/演示通过后，Python shell临时脚本直接import checkout包失败；这是脚本导入路径问题，非质量门禁通过。改为标准库tomllib读取pyproject版本，保持完整实质报告比较，再从仓库外临时脚本重放同一CI步骤。实际导出CLI子进程经回环HTTP成功写1事件，重复文件退出2且内容保持，stdout/stderr无凭据，临时导出未公开。

[完整设计与运行/升级/上限处理](MAINTENANCE_AUDIT.md) · [问题/方案/亮点/简历/复现](PROJECT_STORY.md)。这是已提交维护证据，不是不可篡改/拒绝尝试日志、真实IdP、生产性能或AI质量认证；正式归档/审批/请求幂等仍未完成。

## 0.7：来源绑定事实覆盖、拒答与可重放比较（2026-11-05）

Windows/Python3.12.8完整 **385项测试通过**（76.76秒）：原330项保留，新增55项；pip check无依赖冲突。应用0.7.0，未新增依赖，不改schema3/解析器0.1.0/ETag或线上检索生成策略。

[功能提交CI](https://github.com/carb6661/compliance-rag-assistant/actions/runs/41979010024)对应`e9819db7f84e04fa403191b00cebb19cb119b00e`：Windows/Linux × Python3.11/3.12/3.13六组全部成功，逐项日志均385 passed、pip check通过、原维护/权限/worker演示通过；质量诊断日志均明确`quality_gate: FAILED`及相同6题清单。这是实现/报告复现成功，不是问答质量门禁通过。另实际启动3个本地CLI进程运行run/score/compare，均退出3，run报告与固定JSON一致；观测/临时库未发布。

- 通过真实SQLite入库和RagService运行4份新原创合成资料、18题（10正例/8负例）。[BM25逐题报告](../examples/evaluation/quote-quality.json)全事实检索10/10、完整事实引用10/10，无答案语义拒答2/8、6题返回不充分原文、无操作性拒答、无非法响应。质量门禁**FAILED**，CLI `run --gate`实际退出3且保留报告，不宣称修复了线上拒答。
- 真实本地512维BGE在禁止socket connect/DNS条件下重跑同18题，使用已准备权重，未下载；[Dense](../examples/evaluation/quote-quality-dense.json)/[Hybrid](../examples/evaluation/quote-quality-hybrid.json)同样10/10、10/10、2/8与6题失败，记录实际embedding identity。生成模式均extractive，本轮未调用真实LLM；基础CI不装可选模型/下载权重。
- 新评分回归覆盖：gold不进入目标AskRequest且scope深拷贝；离线模式即使有启用外传环境也不读取生成配置；多事实只引用一项、全拒答、空引用、故障拒答、自由文本附加结论、无本次hit的真实引用均不能刷通过。
- 哈希/Unicode字符与行号/未知来源/错scope/伪造echo/块ID/ETag/布尔坐标/畸形hit/citation/schema等故障检查；BOM/CRLF规范化重跑来源绑定；不回显任意provider reason和问题。实际BGE初次集成暴露模型命名空间斜杠被过严身份格式拒绝，修正并补回归后重新运行成功；没有将失败运行计入成功。
- 重放拒绝错套件指纹、缺/多/重复case、把汇总报告当观测；比较重新评分两份原始观测，测试同时存在一题改进和一题退化时列出两者，门禁失败。该label-informed修改**仅评分器测试替身，不是已实现的目标质量提升**。CLI重放/比较实际退出3，既有报告/输入不覆盖，配置错误2。
- Tests工作流新增明确命名的“quality gate is expected to fail”诊断步骤，要求实际退出3及完整报告等于fixture；测试绿色只代表实现/基线可复现，不代表质量门禁通过。数据AI辅助原创、未独立人工复核，非生产/留出效果；与旧20问不同，不能比较成效果提升或下降。
- 83个拟公开文件经Local Secret Scanner有11处匹配，逐项核对：运行时随机token生成2处、模型设置字段引用2处、客户端环境取值3处、合成测试令牌/变量4处；未发现实际凭据字面量，不写成0匹配。原始观测只在ignored output，未发布私有文档、策略、数据库或权重。Workflow Trust Auditor对更新工作流0项静态子集发现，仅代表该工具规则未命中。

说明：[设计、指标分母、命令与边界](QUALITY_EVALUATION.md) · [背景/技术问题/方案/亮点/简历模板](PROJECT_STORY.md)。后续优先人工审阅/部分回答合同与独立未调优资料的真实生成或结构化证据验证；当前未提供真实生成质量结论，也未新增IdP/审计/崩溃恢复。

## 0.6：生成阶段子进程预算与回收（2026-11-03）

Windows/Python3.12.8完整 **330项测试通过**：原280项回归，新增50项。基础pip check无冲突，未新增第三方依赖，应用0.6.0；schema3和解析器0.1.0未变，没有迁移工作区私有数据。

- `generation_demo`实际运行固定Python -I worker、回环HTTP模拟服务、SQLite和FastAPI路径，输出与[固定JSON](../examples/evaluation/generation-worker.json)一致。正常原文选摘成功；模拟服务每50ms发字节，6秒预算耗尽后静态generation_deadline_exceeded、答案/引用空；重叠API请求429，进程/I/O确认后worker/API名额为0，下一正常请求再次成功。
- 模型侧是实际本地HTTP；API侧是**进程内ASGI**。模拟服务只复制原创合成资料，不运行LLM。没有真实模型/服务商质量、外部费用或生产延迟/吞吐承诺，不把协议模拟当生成服务联调。
- 实际无响应头的本地服务超时后，逐Popen对象确认进程已退出；真实不读stdin的自有子进程验证监督线程不被管道写堵住；实际ASGI取消+AnyIO同步线程+真实子进程组合验证取消后仍占1，预算回收后归0。
- 固定命令/隔离Python/最小环境测试确认API访问令牌、RAG路径、PYTHONPATH及其他生成凭据不继承，唯一模型凭据经私有stdin。只传问题、citation_id/正文，不传完整元数据或来源标签。
- 父进程实际限制stdout读取；包超限、重复JSON、非严格版本/布尔版本、额外字段、schema错误、非零退出，即使夹有合法选摘也拒绝。启动失败、I/O线程启动失败、迟到启动不发材料、迟到完成、协议验证耗尽预算均有回归。
- 回收/退出状态不确定的FakeProcess故障注入，occupied=1/quarantined=1并拒绝再启动；观察退出和I/O完成后归0。没有把这个替身写成“真实OS进程无法kill”证明。所有真实进程测试仅操作本次创建的Popen对象，不按PID/名称扫描清理其他进程。

本轮不改BGE、检索阈值、来源ACL或20问开发集，不重复运行真实语义模型并冒充新效果提升；此前实际BGE验证保留在0.5记录。仍无真实生成服务、OS资源沙箱/父进程崩溃恢复、全请求硬截止、持久任务/费用账本或IdP。

[0.6首发CI](https://github.com/carb6661/compliance-rag-assistant/actions/runs/41588269456)对应代码提交 `c1e80d16ba9fbb45bfd74944ba063619acabad51`，Windows/Linux × Python3.11/3.12/3.13六组全部成功，逐job日志各330项通过、pip check无冲突，并执行原离线评测、真实API回环HTTP、维护/权限/额度实验及新增真实进程/模拟服务恢复实验。CI不下载BGE权重，不调用真实LLM。

发布前对72个已跟踪/新公开候选文件逐文件运行Local Secret Scanner，**11处规则匹配**：运行时随机令牌/环境取值/服务端字段引用，以及明确合成的测试凭据和拒绝URL凭据的字符串构造。逐项查看源码确认无真实凭据字面量，不为躲规则改名、不写成0匹配。Git范围无本地令牌、真实访问配置、SQLite、权重或虚拟环境；原source-access.json是已公开的合成实验报告，不是私有access.json配置。Workflow Trust Auditor对自身CI为0条静态子集发现；规则与人工核查不是绝对安全证明。

## 0.5：持久来源授权与证据发布检查（2026-10-29）

Windows/Python3.12.8实际 **280项测试通过**：原227项按新来源权限合同回归，新增53项。基础pip check无冲突，无新增第三方依赖；应用0.5.0、schema3，Document/解析器仍0.1.0。公开样本新增2份/2块原创虚构资料，不含真实标准或组织记录。

- `source_access_demo`与[固定JSON](../examples/evaluation/source-access.json)一致：相同业务scope下Alice仅甲组180天，Bob仅乙组999天；本地selector只收到甲组。生成中经维护接口撤权后，reason=knowledge_changed，答案/引用/检索片段/候选数清空。旧授权标签412，正文更新清空1项读者，新内容重审授权后返回181天，重开SQLite保留授权。
- demo传输为**进程内ASGI**、selector为明确的本地受控替身；不是实际LLM生成、网络压测、生产攻击测试或语义质量评测。
- `live_smoke`实际启动临时Uvicorn回环HTTP。原角色状态401/403/200/403及条件维护428/200/412/412继续通过；新增来源无授权no_evidence→维护者授权evidence→正文替换后no_evidence。使用临时库与运行时随机令牌，固定输出无令牌/摘要。
- BM25/Dense/Hybrid三模式测试验证评分输入只含授权来源，分数/原文/溯源等同于只放授权语料的参考库；独立库的source ETag按设计不同。未授权候选为0且不调用查询嵌入；不是只过滤top_k输出。
- 撤权检查覆盖查询嵌入中、search结束与生成开始之间（selector调用0次）、selector运行中；直接search对无效快照HTTP409且不含旧文本。更新授权的同事务修订及当前读ACL共同验证，不保证最终检查后无发送窗口，也不撤回已传给模型的内容。
- 同ID新凭据不继承，原凭据失效绑定后不匹配；正文/配置变化清空ACL，no-op保留；删除/重建级联、ACL ABA、跨来源/错类标签、8连接同旧标签仅1提交/7冲突、触发器注入故障回滚ACL/修订/ETag均通过。
- 独立schema2夹具12个真实解析合成块，迁移后逐行相同、source ETag及revision不变、ACL默认空；迁移后注入故障则新列/授权表/schema标记一起回滚；8次并发初始化一致、模型不匹配时不迁移。没有升级工作区真实私有库。
- 真实BGE/FastEmbed/512维ONNX在禁止socket.connect/DNS下运行扩展semantic_smoke：新两块在BM25/Dense/Hybrid均仅1个授权候选、只引用teams/a.md；未授权0候选。原20问三模式Hit@3仍16/16、MRR仍0.96875/1/0.96875、不可回答仍3/4，超512 token仍拒绝。可选依赖仅本机Windows/Python3.12.8运行；CI不下载权重，不把Mock或两块授权检查算独立语义评测。

本轮仍无真实生成服务联调，不尝试未授权付费服务；没有IdP、令牌在线撤销、租户命名空间/段落权限、操作者审计、硬任务截止或持久额度。0.4整库查询风险来自原代码分析，未制造旧版联网利用或虚构攻击成功率。

[0.5首发CI](https://github.com/carb6661/compliance-rag-assistant/actions/runs/40893329824)对应代码提交 `9962fd2587dc2850964098e046a48b64d0324f08`，Windows/Linux × Python3.11/3.12/3.13六组全部成功，逐job日志各280项通过、pip check无冲突，均执行原离线20问、真实HTTP、条件维护、任务准入和新增来源授权实验。CI不下载BGE权重或调用真实LLM；本机BGE另按上文单独验证。

发布前对66个已跟踪/新公开候选文件逐文件运行Local Secret Scanner，**6处规则匹配**：三个客户端从环境读取本地API令牌、服务端随机生成令牌、测试辅助文件的明确合成常量、拒绝URL凭据测试的合成字符串构造。逐项人工核对无真实凭据字面量，不修改变量名躲规则、不写成0匹配。Git范围无本地令牌/access.json/SQLite/模型权重/虚拟环境，公开示例无真实个人或客户资料。Workflow Trust Auditor对自身CI为0条静态子集发现；这些不构成绝对无秘密或完整安全审计证明。

## 0.4：共享知识库访问与任务准入（2026-10-27）

Windows/Python3.12.8实际 **227项测试通过**：原167项更新为显式测试令牌，新增60项身份/角色/额度/取消/异常/配置/固定实验回归。未修改解析器版本或schema2；基础依赖无新增，pip check无冲突。

- `access_demo`运行临时SQLite与实际RAG路由，输出与[固定证据](../examples/evaluation/access-admission.json)逐字段一致。随机令牌仅内存保留，不进入报告。ASGI客户端与受控selector是本地测试替身，没有真实生成服务。
- 未认证读库401、reader删除403、reader抽取200、reader llm403；拒绝写入前后revision保持不变。另在有可用生成器时验证reader不会调用它。
- 一次analyst工作持槽时，另外7个同身份请求均429；另一个maintainer的llm因生成容量429，而reader本地抽取200。最终实际selector调用1次，任务槽归0。是有限并发功能实验，不是压测、性能或防攻击成功率。
- 真正的ASGI协程取消配合AnyIO `abandon_on_cancel=True`工作线程，HTTP已经结束时仍保留全局及生成槽；worker退出才释放。还验证先取消后worker启动禁止执行、重复close不重复减计数、worker异常/正文413/校验422不会泄漏名额。
- 32并发争抢频率额度5，恰好5个获准/27个429；受控单调时钟验证60秒窗口边界与Retry-After取整。拒绝请求不创建任意IP计数项，维护状态限定于已配置身份。
- 真实Uvicorn回环HTTP继续验证原导入/问答/trace/删除/拒答均200、ETag条件 `[428,200,412,412]`，新增认证/角色状态 `[401,403,200,403]`。使用运行时随机凭据，输出不含令牌。
- 旧条件写实验、离线20问评测和原167项回归继续通过；没有改BGE适配/阈值，本轮未重新测真实BGE，不把历史模型验证写成新测量。真实LLM未联调，不调用未授权付费服务。

当前结果只证明单进程合同。没有文档ACL/租户隔离、在线撤销、分布式限流、持久额度、费用预算、硬任务截止或生产身份审计。旧匿名接口风险由旧代码分析得出，未伪造旧版利用结果。

[0.4首发CI](https://github.com/carb6661/compliance-rag-assistant/actions/runs/40521763134)对应代码提交 `7d98ca95248c41561d11904f2aa3e133f82981ab`，Windows/Linux × Python3.11/3.12/3.13六组全部成功，逐job日志各为227项通过、pip check无冲突，并执行离线20问、真实回环HTTP、条件维护及权限/额度实验。CI不下载BGE权重或调用真实生成服务。

发布前对58个已跟踪/新公开候选文件逐文件运行Local Secret Scanner，**5处规则匹配**，人工核查分别是access.py运行时随机令牌赋值、测试辅助文件的明确合成常量、拒绝URL凭据测试中的合成字符串构造，以及两个客户端从环境读取令牌的赋值；没有真实凭据字面量。保留匹配事实，不修改变量名躲避规则，也不把它写成0匹配。Git范围不含本地令牌、access.json、SQLite、模型或虚拟环境；扫描与人工核查不能证明绝对无秘密。Workflow Trust Auditor对更新后的CI为0条静态子集发现，非完整安全审计。

## 0.3：来源条件维护与升级验证（2026-10-25）

Windows/Python3.12.8实际 **167项测试通过**（0.2原131项回归按新写合同迁移，新增36项）；pip check无冲突。

- `python -X utf8 -m compliance_rag.conditional_demo`与[检入证据](../examples/evaluation/conditional-writes.json)逐项一致：缺条件428、重复create412、A更新200/B旧提交412、两类ABA412，8对象/连接只有1提交/7冲突，revision增长1。
- 测试实际启动4个独立CLI子进程，使用同一个旧标签写同一SQLite文件：退出码0/3/3/3（顺序不定），只有一次修改，不只是Python进程内互斥锁实验。
- 真实Uvicorn回环HTTP：新条件状态 `[428,200,412,412]`；来源读取核验181天和新ETag；原导入/问答/trace/删除/拒答五项仍均HTTP200。
- 独立schema1夹具包括真实解析的12个合成块。升级前后逐行比较chunks无变化，正文和revision保留；迁移中注入故障后generation列/设置一起回滚，8次并发初始化取得同一库身份。没有迁移/清理工作区的真实私有库。
- 原文哈希相同的内容ABA、删除/重建ABA、配置单独变更、跨来源标签误用、无条件写、歧义/弱/列表/重复HTTP头、预检查后向量计算期间的竞争提交、无关来源更新不改变当前来源表示均有回归。
- 真实BGE semantic_smoke在禁止socket/DNS下再次运行：512维与超512 token拒绝继续成立；原20问三模式结果不变（16题Hit@3全部命中，拒答仍3/4）。本轮没有真实LLM凭据，未尝试付费外部调用，也不把契约Mock计为生成模型验证。
- 公开范围Secret Scanner（排除本地venv/权重/output）0条规则匹配，仍需人工核对提交列表，不把规则0匹配写成绝对安全。

[0.3首发CI](https://github.com/carb6661/compliance-rag-assistant/actions/runs/40202875801)对应代码提交`b0a5784924426940fa28326cb1bf6529d59e943b`，Windows/Linux × Python3.11/3.12/3.13六组全部成功，每组实际167项通过、pip check无冲突，均运行离线评测、真实HTTP与条件写演示。CI不下载真实BGE权重或调用真实LLM；真实BGE单独在本机重跑。

按Git拟发布的52个受跟踪文件逐文件扫描为0条规则匹配；`.models`、venv、output未被跟踪。Workflow Trust Auditor对自身CI为0条静态子集匹配，这些都不等于安全证明。0.2旧版最后写者风险基于原代码分析，不宣称做过旧版HTTP利用或生产负载对照。

## 0.2：持久知识库、真实向量与引用问答（2026-10-23）

Windows / Python3.12.8。基础依赖和可选语义依赖分别执行pip check，均无冲突。基础pytest **131项通过**，包含原59项解析回归和新增72项持久化/检索/生成契约/输入/引用/故障测试，没有把Mock当真实LLM。

已执行：

```bash
python -X utf8 -m pytest -q
python -X utf8 -m compliance_rag.live_smoke
python -X utf8 -m compliance_rag.rag_cli evaluate
python -X utf8 -m compliance_rag.semantic_smoke --model-path "<prepared-model-dir>"
```

- 真实Uvicorn回环HTTP：导入/问答/trace/删除/再问答五次均HTTP200；6块导入后返回v2第三级“180天”，删除后业务status=refused/reason=no_evidence。业务拒答不是HTTP故障。
- 真实BGE-small-zh本地ONNX：512维；在禁止socket连接/DNS条件下加载并执行20问，超512 token输入拒绝，未执行生成模型调用。
- 索引模型身份：`BAAI/bge-small-zh-v1.5:fastembed-0.9.0:847676ef008f88641a491b50b92b086472e25adcc7b047a7e5a62fbfcc06c173`。摘要绑定模型/分词器实际文件，不是真实性签名。
- 公开模型固定HF提交46fbe35fd4374a00fee7de77dfddaeb6dd6a2c59；权重未提交GitHub，源码/环境无真实LLM密钥。
- 事务替换/级联删除/回滚、8个相同并发导入仅1次新增修订、模型生成期间删除后的knowledge_changed、trace保留上限、假引用/重复quote/超大响应/超时/401/429/重定向等覆盖见tests/test_rag.py。

### 实际开发集结果

数据为两份原创虚构手册、12块、20问（16个可回答/4个不可回答）。每组问题显式带版本/级别；部分带类别，所以它是较容易的开发验证，不是独立泛化评估。

| 检索模式 | Hit@3 | MRR@3 | 不可回答拒答率 | 越范围hit |
| --- | --- | --- | --- | --- |
| BM25 | 16/16 | 0.96875 | 3/4 | 0 |
| Dense（真实BGE） | 16/16 | 1.0 | 3/4 | 0 |
| Hybrid（RRF） | 16/16 | 0.96875 | 3/4 | 0 |

未加范围过滤的同一BM25基线在16题top3里产生38个越版本/级别hit；过滤后为0。过高0.72阈值曾让Dense仅1/16；开发阈值0.50后16/16。语义分数没有变，只改变门槛；这就是阈值修正，不是模型训练提升。代价是Dense不可回答拒答从4/4降到3/4，不是无代价提升；必须用独立数据重新校准。

[修正前完整记录](../examples/evaluation/semantic-before.json) · [修正后完整记录](../examples/evaluation/semantic-after.json)。每个返回quote都用原文字符切片重验；无引用的拒答项不计作“模型引用正确”。P95为单机暖模型20次查询的一次nearest-rank观察（包含检索/抽取/trace，不含初始化或外部LLM），不是压测/SLA，不作为简历性能承诺。

失败明确保留：`related-unsupported`询问资料没有的“进入记录加密算法”，三模式均可返回相关记录摘录，而不能回答算法。这说明引用精确不是语义蕴含证明。Hybrid没有胜过Dense，也未证明优于BM25，不宣传虚构提升。

### 尚未验证

没有真实生成服务配置/密钥，**未做真实LLM端到端、模型事实质量、费用或服务商兼容性认证**。只有MockTransport契约测试，不把它算模型实测。真实语义可选依赖只在Windows/Python3.12.8运行；常规CI不下载权重。

[0.2首发CI](https://github.com/carb6661/compliance-rag-assistant/actions/runs/39980575362)对应提交`757c806a9af023704c14604d5e2135c57697e9b7`：Windows/Linux × Python3.11/3.12/3.13六组均成功，包含基础131项、离线20问评测与真实本地HTTP。CI不下载可选模型，也不调用真实生成服务；真实BGE是上文单独执行的Windows本地验证，不把两种范围混为一谈。

### 公开内容检查

按拟发布源码/文档范围运行现有Local Secret Scanner，明确排除 `.venv-semantic`、`.models`、`output` 等不发布目录，结果0条规则匹配；人工复核Git拟提交列表没有密钥、私有绝对路径、SQLite或模型权重。全工作区扫描若纳入第三方虚拟环境会产生大量示例/运行变量匹配，不能据此把它们算作本项目公开文件发现。0匹配也不等于绝对无秘密证明。

Workflow Trust Auditor对自身CI为0条静态子集匹配；显式contents:read、直接action SHA固定、禁持久checkout凭据，不代表传递依赖或远程源码已审计。

## 0.1 第一阶段历史验证记录

日期：2026-10-14。环境：Windows，Python 3.12.8，依赖版本见 requirements.lock。

## 已执行

- pytest：59 项通过，覆盖层级作用域、编号/别名、Setext、伪标题、原子块、原文切片、行号、摘要、稳定ID、配置校验、CLI门禁、输出保护和API。
- pip check：未发现依赖冲突。
- 合成标准：1个文件，6个Document，0错误、0警告，前言有排除诊断。
- 元数据过滤：第三级 + 安全物理环境，返回1个块，来源行44—46。
- 结构修复对照：缺安全类样本有1个错误；修复后0错误、2个块，两个级别分别定位。
- 实际Uvicorn回环HTTP：GET /health=200；有效样例POST=200/6个块；不完整样例POST=422/零导出。
- 本地HTTP客户端显式 trust_env=False，避免环境代理将回环请求转发；示例客户端已采用同样设置。
- 发布目录敏感信息规则扫描无匹配；不将规则扫描解释为绝对无泄漏。
- 公开内容只含原创合成样本和标准识别配置，不包含真实标准全文或客户资料。

## 证据与边界

证据为 tests/test_ingestion.py、examples/expected/documents.jsonl、examples/invalid/ 与 examples/repaired/。
跨平台结果以 [GitHub Actions](https://github.com/carb6661/compliance-rag-assistant/actions/workflows/tests.yml) 的实际运行记录为准。

未使用真实受限标准全文验证全部格式，未进行生产压测、真实测评或合规判定，未实现嵌入模型/向量库/语义问答。当前只是结构化入库阶段，不将路线规划当作已实现功能。
