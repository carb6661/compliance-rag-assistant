# 0.9：把“相关原文”与“所需字段有依据”分开

0.12增加[显式条件键及条件原文证据](FACT_CONTEXT.md)，保留旧字段和接口。下文描述0.9原始合同；带条件卡片额外受0.12的选择和拒答规则约束。当前库版本为schema6。

0.10沿用本页来源/标记/权限合同，并增加[每字段显式固定时长比较](DURATION_COMPARISON.md)。默认literal不变；后文“72小时与3天视为不同”的描述针对literal。新策略只换算有界固定量，不验证上下限/日历/字段语义，不改卡片或schema5。

## 背景与产品合同

旧自由问答即使返回真实原文，也可能没有问题要求的算法、期限或其他必要事实。0.7已揭示该缺口。没有真实生成/独立语义审核服务时，不能用几条关键词拒答规则或把题库gold接入线上来声称解决幻觉。

0.9为已有合规资料RAG增加**显式字段证据模式**：操作者把来源中的值区间标为`subject/property`；业务调用者提交明确需要的字段集合。所有字段均有当前可读证据且没有字面冲突才返回supported，否则整组拒答，不发布已有的一半值。它适合测评材料整理、核验清单和机器可读证据导出前的字段确认。

这是原仓库中的新业务模式，**不是自然语言理解的升级**。`/v1/ask`仍走原流程，原18题仍只拒2/8，质量门禁仍失败。新端点不读取旧18题标签、不调用模型、不自动把自然语言问题映射为字段，也不出具测评通过结论。

`supported`只表示当前授权来源中存在操作者标记的精确值与引用。操作者可能标错资产/属性，或把否定句中的片段当作肯定值；程序不会证明语义蕴含、法规正确或实施现状，不能把这类supported当作独立事实审核。标记者是服务端配置身份，不等于经过独立人工复核。

## 设计与核心数据

```mermaid
flowchart LR
    S[规范化来源与标题块] --> M[维护者选证据/值区间并标字段]
    M --> C[独立fact-set ETag条件更新]
    C --> T[标记集合/revision/审计同事务]
    Q[业务scope与所需字段] --> A[来源ACL先过滤]
    T --> A
    A --> F[范围/全字段覆盖/字面冲突检查]
    F --> P[发布前权限/修订复核]
    P --> R[全部值及引用 或 空answers拒答]
```

字段键为开放的ASCII业务ID，非内置关键词枚举，例如`restore-drill/interval`、`drill-record/retention`。维护者可为其他业务定义键，不需改代码；程序不以“加密算法”等题目词决定拒答。字段含义和命名约定需要项目内人工治理。

每张标记输入：

| 字段 | 约束/含义 |
| --- | --- |
| subject / property | 各1..64字符，首字母小写，后续小写字母/数字/短横线 |
| chunk_id | 当前来源中的真实块ID，不能借用其他来源 |
| start_char / end_char | 证据引用的Unicode字符半开区间，4..2000字符，必须在该块内 |
| value_start_char / value_end_char | 证据内的值区间，1..256字符；不能只空白/首尾空白 |

输入不允许自带quote、value、scope、reviewer或provider。服务端从当前规范化原文截取quote/value，标准编号/版本/级别/安全类从块元数据派生，生成行号、来源摘要、source ETag和card ID。输入区间是Python Unicode字符偏移，**不是UTF-8字节偏移**；先按现有解析合同处理BOM/CRLF。

单来源最多20张标记，资料库仍最多32来源；每次答案请求最多5个唯一字段，每字段最多输出5个引用。授权来源的全部标记先参与冲突判断，再限制输出引用数量，不靠top_k隐藏矛盾。

## 标记维护与来源生命周期

`source_fact_sets`是schema5新增表，来源删除级联。完整替换一份来源的标记集合，用独立fact-set ETag进行CAS；它绑定source ETag、集合generation、当前卡片和操作者状态。两个维护者拿同一旧标签只允许一个真实提交；空→有→空也不能复用初始标签。

实际标记变化增加全局revision，写`source_facts_replaced`维护事件；无变化返回unchanged，不刷新标记人或虚构历史事件。source ETag及来源ACL ETag不因标记变更而改变。写标记不授予来源读权限；原来源ACL、凭据轮换和默认拒绝继续适用。

正文/解析配置实际替换会连同旧标记全部清除，返回`facts_cleared`，并保留原读者重审机制；no-op保留。删除后重建同名同文也不继承标记，旧fact-set ETag412。清除标记后的新来源不能靠旧范围坐标继续输出值。

集合、revision及事件同事务；事件故障或10,000条审计上限导致整组回滚。事件只记录标记数量/generation/集合摘要，不复制quote/value；审计仍不是WORM或失败尝试日志。

## 路由与权限

| 路由 | 权限 | 合同 |
| --- | --- | --- |
| POST /v1/facts/source | maintainer | 输入source_name；读标记集合及fact_set_etag，源不存在404 |
| POST /v1/facts/review | maintainer | source_name+完整cards；必须If-Match事实集合标签；缺失428，过期/错来源/旧source标签412，schema错误422 |
| POST /v1/facts/answer | reader/analyst/maintainer | 必填scope及items；普通查询者仅受来源ACL授权的标记参与判断 |

所有路由继续使用既有正文前认证、角色/频率/并发额度和no-store。标记上下文中的actor仅维护者可读；普通查询结果不返回操作者ID、读者清单、凭据摘要或未授权来源信息。可信本机Python函数默认identity=None，与原库CLI一样不执行HTTP身份控制。

机器可读请求示例（字段来自本项目新合成灯塔规程）：

```json
{
  "scope": {"standard_code":"TRAINING-LIGHTHOUSE", "edition":"draft-v1", "security_level":"第三级", "security_class":"安全运维管理"},
  "items": [{"subject":"restore-drill", "property":"interval"}, {"subject":"drill-record", "property":"retention"}]
}
```

合法标记并授予来源权限后返回21天、150天及精确引用。增加一个没有标记的字段，整组answers为空，不返回21天这一半。不同授权来源给同字段不同字面值时返回fact_conflict；未授权来源不能影响这个判断。`72小时`与`3天`也视为不同值，暂不做单位等价推理。

| reason | 含义 |
| --- | --- |
| reviewed_fact_evidence | 所有显式字段有一致的操作者标记证据，status=supported |
| fact_not_available | 有字段无适用标记，或范围不存在/来源未授权；不区分这些情况暴露库内容 |
| fact_conflict | 当前可读范围内同字段有不同字面值，整组不返回值 |
| knowledge_changed | 计算后发布前修订/权限变化，清空全部答案 |

仍有最终检查到网络发送之间的窗口，已发出的字节不能撤回。没有让未经授权的标记先参与统计/冲突判断，再删掉输出；过滤在SQL读取集合前执行。

## 安装、操作和复现

基础依赖、MIT、.gitignore沿用原项目，无新增服务或模型依赖。仓库根目录运行：

```bash
python -X utf8 -m compliance_rag.facts_demo
python -X utf8 -m compliance_rag.live_smoke
python -X utf8 -m pytest tests/test_facts.py -q
```

`facts_demo`使用新写的[合成灯塔规程](../examples/facts/review-policy.md)及显式演示标记计划，不读取0.7题库。API侧为进程内ASGI、数据库为真实SQLite；[固定报告](../examples/evaluation/structured-facts.json)区分无授权、完整两字段、缺失/部分字段、错版本、可读/不可读矛盾来源、正文替换和旧标签。演示计划由AI辅助生成，不冒充用户亲自审核、独立评测或真实LLM。

live_smoke另起真实Uvicorn回环HTTP：实际标记API→未授权无事实→来源授权后返回180天→内容替换清除1标记→删除后保留5个维护事件。这个180天来自旧原创合成测试手册，不是标准要求，亦不是新模式自由问答准确率。

真实本地操作顺序：按[角色指南](ACCESS_CONTROL.md)启动API；维护者入库已获许可来源，用`/v1/parse`同source_name/config获取真实块ID和区间，再用`/v1/library/source`读取对应规范化文本。人工选择证据和值区间，读`/v1/facts/source`取得标签，携带If-Match提交`/v1/facts/review`完整集合。通过原来源ACL流程授予查询者；然后调用answer端点。不要使用示例资料的固定坐标标记其他文件，也不要在412后自动刷新覆盖。

## 升级、证据与限制

schema1..4首次初始化到5，新增空标记表，不自动标记任何旧来源，不回填审核人。原资料/块/向量/来源与ACL ETag/revision/审计边界保持；先停止全部旧写者并私有备份，在副本验证。本轮只迁移临时独立SQL夹具，未改用户工作区私有库。schema5缺表时初始化失败，不重建空表掩盖丢失。旧缓存写者/数据库管理员仍可绕过应用逻辑。

已验证：独立schema4保留旧行与空审计历史；迁移故障回滚新表/schema及同次旧迁移；集合CAS/ABA、事件失败/满额回滚、跨source块、非法区间/伪造值、来源替换/删除重建、SQL先授权、发布时撤权及整组拒答。已有真实BGE/生成worker/自由问答评测仍回归，但新模式本身不调用嵌入或生成模型。

实际取舍：用显式字段和操作者标记换取可解释的覆盖/冲突语义，牺牲自由表达和自动资料理解。无法自动判断标记是否遗漏、单位是否等价、标签是否准确、来源是否真实、否定/条件句是否支持该值或组织是否实施。后续需要获许可资料与独立人工审阅、字段词典治理、适用条件/单位模型，以及经过独立验证的自然语言到字段映射；不能把本演示的确定性成功写成“消除幻觉”“100%准确”或已通过等保测评。

参考：[OWASP授权原则](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html)、[SQLite事务](https://www.sqlite.org/lang_transaction.html)。具体字段合同/标记信任边界为本项目设计，不由参考资料提供语义正确性保证。
