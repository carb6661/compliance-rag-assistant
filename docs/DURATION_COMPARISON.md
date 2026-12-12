# 0.10：显式固定时长比较，保留原始证据

## 背景与范围

两份已授权资料分别写“72小时”和“3天”，0.9的字面冲突检查会拒答；“90分钟”与“1.5小时”也一样。直接把所有数字抽出来比较又会丢失单位、否定和“至少”等条件，浮点转换还可能改变精确值。这是材料核验中的真实数据合同问题，不需要添加一个新仓库或调用付费模型。

0.10在原显式字段端点增加**每字段自选比较策略**。默认仍为literal；调用者明确选择fixed-duration时，才把完整标记值按小型固定时长语法转换成精确有理数秒，用来比较数量是否相同。原文、值、卡片、ETag、审核状态和审计都不改写。没有更改自由问答、检索阈值、标记流程或资料可信度。

这是数量换算，不证明两条要求、资产或适用条件等价，也不提供自然语言理解。旧18题自由问答仍仅拒2/8，不能把不同输入模式的成功写成其准确率提升。

## API合同

继续使用`POST /v1/facts/answer`、既有角色/来源ACL、scope、最多5个唯一字段及no-store：

```json
{
  "scope": {"standard_code":"TRAINING-ORBIT","edition":"draft-v1","security_level":"第三级","security_class":"安全运维管理"},
  "items": [
    {"subject":"replay-check","property":"wait-window","comparison":"fixed-duration"},
    {"subject":"log-sampling","property":"observation","comparison":"fixed-duration"}
  ]
}
```

同一请求可混用literal与fixed-duration；同一subject/property不能重复请求两种策略。未知、布尔或数字策略422，响应不回显被拒输入。不传comparison或显式literal，仍按完整字面字符串比较，答案维持0.9的四个字段subject/property/value/citations，无新增规范量字段。可信Python SDK原先传Slot实例也继续可用。

fixed-duration成功时，原answer的value和每项citation.value仍是来源中的连续原文。额外返回：

```json
{
  "comparison":"fixed-duration",
  "normalized_value": {
    "schema":"fixed-duration-v1",
    "unit":"second",
    "numerator":"259200",
    "denominator":"1"
  }
}
```

分子、分母是十进制**字符串**，避免JavaScript等客户端把大整数当IEEE-754数字截断；分母始终正且分数约分。值是从原文派生的计算结果，不能拿259200秒替换原quote，不能把计算结果当新标准条文。

## 固定语法与精度

接受一个完整的、非负ASCII十进制数，整数部分1..9位、小数部分可选1..6位，紧接一个单位：

| 单位 | fixed-duration-v1中的秒数 |
| --- | --- |
| 秒 | 1 |
| 分钟 | 60 |
| 小时 | 3600 |
| 天 | 86400 |
| 周 | 604800 |

0、前导零和最多6位小数可以精确表示；没有正负号、空白、指数、分数表达式、千位分隔、Unicode数字折叠或从句子中提取数字。`0.1秒`严格等于1/10秒，`0.100001秒`与它不同。解析总长及数字位数有界，先验证语法，再用整数和标准库Fraction构造有理数，不经过float、近似阈值或limit_denominator。

**天仅指24小时的固定经过时间，周仅指7个固定天**。不计算日期、时区/DST、工作日、月、年或假期；不能据此决定真实制度的“天”应如何解释。调用者不确定资料语义时应保留literal或人工核验，不能悄悄选择新策略以让冲突消失。

`至少3天`、`3天以内`、`1月`、`1工作日`、`P3D`、`3 天`、`1e3秒`等标记值都不比较，整组返回`fact_value_not_comparable`及空answers；不会挑出3或默认一个月30天。可比较但数量不同仍为fact_conflict，未有标记仍为fact_not_available，发布前变更仍为knowledge_changed。任一字段失败都清空整组，不能泄漏已算好的半份值。

## 权限与语义信任边界

来源ACL在SQL读取集合前执行，所以未授权的1月不会影响合法72小时；获得该来源权限后，该不可比较值就使整组拒答。所有授权候选先比较，再限制每字段最多5引用，不能让第6来源的4天或“至少3天”被输出上限隐藏。计算后仍走原修订/权限复核。

**重要限制：解析的是操作者选出的value区间，而非完整quote的语义。** 如果引用为“等待窗口为至少3天”，操作者却只把“3天”标作值，程序会正常换算3天，并保留含“至少”的引用；它无法补回被标记过程遗漏的条件。专项回归保留该accepted例，明确它不是条件/蕴含证明。不能用本功能宣称识别所有否定、上下限或指令注入。

操作者标签/来源真实性、资产同一性、条件语义仍须独立人工审核。显式策略不会授予读ACL、认证自然人或把合成标记变成权威知识；新端点不执行文本或出站请求，不调用LLM/embedding，不读取评测gold。

## 复现、集成与兼容

从仓库checkout根目录、原基础依赖环境运行：

```bash
python -X utf8 -m compliance_rag.durations_demo
python -X utf8 -m compliance_rag.live_smoke
python -X utf8 -m pytest tests/test_durations.py -q
```

[新轨道合成规程](../examples/facts/duration-policy.md)与演示标记计划均AI辅助原创，非真实标准/客户资料/独立人工标注。[固定ASGI+SQLite报告](../examples/evaluation/fixed-duration.json)展示：同范围72小时/3天默认冲突，显式策略得到259200秒；90分钟/1.5小时得到5400秒；引用仍含两种原文表达。隐藏日历单位不影响已授权来源，授权后整组拒答，不发布部分值。演示只验证声明的程序合同，不是语义准确率。

live_smoke另启真实Uvicorn回环HTTP，实际请求fixed-duration把已有合成180天换为15552000秒，保持原180天引用、角色、来源授权、换版清卡和维护事件链。真实BGE只做原能力回归，真实LLM未调用，协议/本地替身不算真实生成联调。

应用版本0.10.0，数据库仍schema5、parser0.1.0，无迁移、重写旧卡或新增依赖；原schema升级/备份规则不变。重启服务启用新请求字段，旧0.9服务会拒绝该额外字段，旧客户端不传字段保持原行为。本轮没有打开用户私有库，仅在临时合成库验证。

主要残留风险是错误标记、误选策略、不同资产/条件被人工映射到同键，以及量纲比较被误当法规解释。后续需字段词典与条件治理、获许可资料独立人工审核和单独验证的自然语言映射；归档、IdP和全请求资源边界等计划也未因本功能完成。底层精确数值参考[Python Fraction官方文档](https://docs.python.org/3.11/library/fractions.html)，单位表及拒答语义是本项目自定义合同。
