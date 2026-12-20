# 私有资料库备份与失败关闭恢复（0.11）

0.12起当前库为schema6，备份、校验和保守恢复仍支持schema5与6。恢复文件保留备份数据库的schema，应用按[条件证据升级](FACT_CONTEXT.md#升级与局限)处理旧版。两种恢复均清空旧审批，不跟着恢复条件标记。

## 背景与业务目标

合规资料库不仅包含原文和向量，还保存读者授权、字段标记、条件维护标签与历史事件。只复制一个运行中的SQLite主文件，可能漏掉WAL中的提交；把旧备份原样上线，又可能复活后来撤销的读ACL、过期标记与旧维护草稿。可查到答案不等于恢复了安全状态。

本轮提供本地管理员CLI，支持一致快照备份、校验和恢复到全新私有目录。恢复保留资料/块/向量及已提交维护历史，**切换新的库instance、清空全部来源读ACL/字段集合/query trace、增加一条恢复事件**。必须重新审阅来源和标记，再开放普通读者。没有新增HTTP恢复接口、模型调用、第三方库或schema迁移，原库保持schema5。

## 资产、信任边界与风险

| 边界/资产 | 处理 | 仍需人工负责 |
| --- | --- | --- |
| 运行中的SQLite→私有快照 | SQLite backup API；只读事务固定已提交快照，包含WAL、不含未提交写入 | 存储介质健康、备份周期与异地副本；本轮不承诺RPO/RTO |
| 备份文件→候选库 | 固定文件名、字节/摘要/结构/外键/历史边界核验；复制后再次校验 | bundle及父目录须可信；摘要不是签名，不导入陌生SQLite |
| 旧权限/草稿→恢复服务 | 新instance使来源/ACL/字段ETag及旧审计游标失效；读ACL/标记清空 | 旧服务隔离、外部身份策略复核；API令牌不在此工具的撤销范围 |
| 候选库→可启动库 | activation同事务写状态与恢复事件；最后才发布`knowledge.sqlite3` | 手工检查回执，停止旧进程并切换服务路径，无自动选主/双活隔离 |
| 私有备份→GitHub | 只公开原创合成汇总，忽略output/private-backups/private-recovery | 真正文档、向量、授权摘要及历史仍敏感；没有加密/脱敏/自动ACL配置 |

该命令是可信本地管理员操作。维护者与Python SDK本来就能读取全库；清空来源读ACL不会限制maintainer或可信本地绕过。备份不包含独立的`access.json`、令牌文件、LLM环境变量或模型权重；**数据库内的读者凭据摘要和操作者ID仍会被完整备份**，不可将bundle当公开样本。Unix新目录请求0700；Windows依赖父目录实际ACL，工具不宣称已设置Windows私有权限。

## 代码与流程

```mermaid
flowchart LR
  A[只读原库固定事务] --> B[SQLite backup API]
  B --> C[独立快照与manifest]
  C --> D[摘要/结构/历史校验]
  D --> E[新目录staging库]
  E --> F[复制后再次校验]
  F --> G[同事务切换instance/清ACL与标记/恢复事件]
  G --> H[写私有恢复回执]
  H --> I[最后发布knowledge.sqlite3]
  I --> J[人工隔离旧服务/复核配置/逐来源重审]
```

核心实现：[recovery.py](../compliance_rag/recovery.py)；业务复现：[recovery_demo.py](../compliance_rag/recovery_demo.py)；故障/并发测试：[test_recovery.py](../tests/test_recovery.py)。模块只用标准库及已有Pydantic，不调用会建表/迁移的KnowledgeStore来备份或校验。

`backup`通过`mode=ro`打开现有库，BEGIN并读取schema固定快照，分批复制128页。页数预算乘实际SQLite page_size，默认最多256MiB；复制进度检查30秒预算，忙等待50ms。**这是复制阶段检查点预算，不是整个命令/OS磁盘调用的硬截止**；完整性扫描、校验和写回执没有硬时间上限，回滚日志模式的固定读事务也可能延迟写者提交。大库或高写入负载应选择维护窗口。

bundle必须恰有`knowledge.sqlite3`和`manifest.json`两个普通文件，不接受sidecar、额外文件、最终路径symlink或从manifest指定路径。manifest最多16KiB，严格字段/类型/重复键检查；包含应用版本、UTC时间、数据库字节与SHA-256、schema/instance/revision/embedding身份、各表计数及审计起点/上界。它不包含源路径、正文或令牌，仍须私有保管。

校验检查数据库`integrity_check`/`foreign_key_check`、受支持的schema5或6、必需列/表、无额外表/trigger/view、资源计数和`audit_start_revision+1..revision`的完整提交事件序列，再比对manifest。只支持本应用生成且受信的bundle；并非恶意SQLite解析沙箱、来源真实性认证或每个卡片/向量的语义审核。完整修改数据库并同步修改manifest的管理员不在摘要的防护范围内。

## 可复现使用

按[README安装](../README.md)基础依赖，在项目根目录执行。以下路径全部为示例；`--db`必须替换成自己的现有schema5或6库。先为父目录配置私有权限，创建父目录；`--out`的最后一级必须不存在，已有空目录也拒绝。

```bash
python -c "from pathlib import Path; Path('output').mkdir(exist_ok=True)"
python -X utf8 -m compliance_rag.recovery backup --db output/knowledge.sqlite3 --out output/backup-new
python -X utf8 -m compliance_rag.recovery verify --bundle output/backup-new
python -X utf8 -m compliance_rag.recovery restore --bundle output/backup-new --out output/recovered-new
```

CLI成功退出0，只打印状态、revision和计数；文件/数据库/校验/审计错误退出2，不回显路径、SQL、正文或底层异常。真实源文件不存在时不会创建空源库。输出不覆盖，4个并发恢复竞争同一个目录只有1个创建者成功。失败留下私有候选供排查，**不会自动递归删除或复用该目录**，也不修改原库/原bundle。

成功恢复目录有：

```text
recovered-new/
├── knowledge.sqlite3    # 已换instance且清空旧授权/标记的候选库
└── recovery.json        # 恢复时的摘要、旧备份关联及清除计数；不是持续监控或签名
```

恢复事务仅在新`staging.sqlite3`内执行：新instance，revision=备份revision+1，清全部`source_grants`/`source_fact_sets`/`traces`，追加local actor的`store_recovered`事件。事件关联原备份摘要及前后instance/revision/计数，不含正文或读者凭据摘要。原审计不被删除/补造，原文、块ID、vector BLOB、embedding身份保留。旧字段标记不被偷偷改写为“新审批”，需重新标注。

**10,000事件上限仍执行**。满额bundle可以备份/校验，但恢复新增事件会失败并一起回滚，不能用该命令绕过保留策略或清审计。正式归档仍是未完成事项；应在未满额时规划恢复演练与保留方案。不能手改schema或删除事件来伪装成功。

## 手工切换与恢复演练清单

1. 在隔离目录校验bundle。核对来源授权/许可与备份日期；仅有一份旧备份不能保证包含最新撤权或新资料。
2. 停止并隔离全部旧API、CLI、脚本写者，阻止它们再次被调度；若源机器仍在，确认没有同时对外服务。工具**不能证明隔离成功**。备份可在线做，恢复切换必须由管理员协调。
3. 在全新目录恢复，确认命令退出0、`recovery.json`和canonical库同时存在。不要将备份库或`staging.sqlite3`直接作为服务库。缺回执/缺canonical库都不能作为成功切换。
4. 复核外部私有访问策略和所有maintainer凭据；必要时轮换，因为本命令不恢复或撤销外部身份配置。真实模型库需继续使用**相同embedding身份/权重**，否则正常运行会拒绝索引身份不匹配；不下载/更换模型来蒙混打开。
5. 将服务端`RAG_DB_PATH`指向新`knowledge.sqlite3`，按[角色启动](ACCESS_CONTROL.md)与[来源授权](SOURCE_AUTHORIZATION.md)配置单worker回环服务，检查liveness及维护清单。不要自动把旧access.json授权集合灌回数据库。
6. 普通reader首先应检索无证据/字段不可用。维护者核对当前资料，再用**新**access ETag逐来源重授读者；字段回答还需用**新**集合ETag重新审阅卡片，单独重授ACL不能恢复旧卡片。复核撤权清单、scope、出处区间与失败请求。
7. 记录恢复后的新instance和证据，安排新备份。旧审计游标409、旧来源/ACL/字段ETag412是预期行为；要求客户端重新读取和人工审阅，不自动获取新标签强行重试。

回执的`database_sha256_at_recovery`只绑定发布当时的库。服务正常查询trace/维护后文件会改变，不能继续拿它和活库字节比较来判断篡改。若进程在最终发布之后、报告成功之前异常，应隔离并检查回执/候选，不能凭退出失败断言“什么都没提交”。没有跨机器事务、目录fsync/掉电保证、加密、自动恢复演练调度或备份轮换。

## 实验、问题与取舍

```bash
python -X utf8 -m compliance_rag.recovery_demo
python -X utf8 -m pytest tests/test_recovery.py -q
```

[固定报告](../examples/evaluation/private-recovery.json)使用原有AI辅助原创灯塔材料和显式合成标记计划，不是新等保标准、独立人工标注或真实LLM：备份revision3后，原库撤权进入revision4；恢复库也进入revision4但instance不同。旧读ACL和字段集合各清1组，三个旧ETag分别412、旧审计游标409；重授ACL仍无字段值，再显式审阅后才返回21天。六条历史包含恢复与两次新审核，bundle保持不变。API使用实际ASGI请求，数据库是真SQLite；它不是新的真实HTTP或LLM联调结果。

测试另验证真实WAL未checkpoint的提交进入快照、复制期间后续写排除、未提交写排除、原状态/向量字节保留、损坏/摘要重算后外键/历史缺口拒绝、同事务审计前后故障回滚、满额阻断、磁盘回执失败不发布、复制后换字节拒绝、目录竞争及真实CLI子进程。可选[semantic_smoke](../compliance_rag/semantic_smoke.py)还使用已准备的真实本地BGE：恢复前后三种检索在重新授权后hit/score一致，授权前均不可见；基础CI不下载模型。

本轮解决资料恢复时的权限/草稿复活问题，不能解决来源真伪、字段标签/条件是否正确、自由问答18题中6个不充分返回或真实LLM效果。备份丢失后的资料差异需要人工比较，清空授权/标记带来可用性成本，这是保守恢复的明确取舍。后续优先独立授权资料审核与条件治理、正式审计保留/异地加密备份和真实IdP。

技术依据：[Python sqlite3 backup](https://docs.python.org/3.11/library/sqlite3.html#sqlite3.Connection.backup)、[SQLite Backup API](https://sqlite.org/backup.html)。本实现额外固定读事务/检查数据合同；官方备份功能本身不提供本项目的授权重审、身份切换或密钥管理。
