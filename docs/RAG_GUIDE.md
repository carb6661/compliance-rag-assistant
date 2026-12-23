# 实际使用：持久知识库与可核验问答（0.14）

查询者可把问答或字段引用交给 `POST /v1/evidence`，核对当前授权版本的原文、行号及有限上下文。引用定位和错误处理见[接口手册](EVIDENCE_REPLAY.md)，`python -X utf8 -m compliance_rag.evidence_demo`可在临时库重放。当前schema为6。

新增[一致快照、私有校验与保守恢复手册](RECOVERY.md)。`python -X utf8 -m compliance_rag.recovery_demo`仅在临时合成库验证恢复后的旧权限及草稿边界，实际CLI使用新目录，不覆盖旧库。恢复后来源读ACL/字段标记需重新审阅，外部策略与模型身份需人工核对；勿直接启动bundle或staging库。本轮schema5、既有问答合同保持，无真实资料迁移或LLM效果声明。

0.10可在字段items中显式选择`comparison: fixed-duration`，按固定单位和精确有理数比较，不改原文/值/卡片；默认literal、数据库schema5及原客户端响应保持。[完整语法与拒答边界](DURATION_COMPARISON.md)，`python -X utf8 -m compliance_rag.durations_demo`运行新合成对照。该模式不解释日历/上下限条件，不能代替人工语义核验；原自由问答质量缺口不变。

0.9新增[显式字段证据模式](STRUCTURED_FACTS.md)：`/v1/facts/source`、`/v1/facts/review`仅维护者，`/v1/facts/answer`可由获来源授权的查询者调用；任何必需字段缺失或字面冲突均整组拒答。标记集合用独立If-Match、同事务审计，正文/配置换版清除。schema5只新增空表，不自动标记旧资料，先停旧写者并备份。`python -X utf8 -m compliance_rag.facts_demo`可独立复现；它不接LLM、不处理自然语言映射，不改变旧18题质量门禁失败。

0.8新增[同事务维护记录与分页导出](MAINTENANCE_AUDIT.md)，首次打开旧库迁移到schema4，不改原来源/ACL ETag、revision或向量；先停全部旧写者并私有备份，旧历史不回填。`python -X utf8 -m compliance_rag.audit_demo`无需凭据即可验证临时合成实验；真实本机API的维护者可用`python -X utf8 -m compliance_rag.audit_export --out output/private-audit-new.json`导出固定快照，客户端令牌仍从环境加载。10,000事件上限后实际维护HTTP503/CLI退出5，读/导出可继续；没有自动清理，不要直接删除日志绕过上限。以下0.5—0.7的权限/生成/评测合同继续保留。

0.2补齐业务闭环，0.3加入来源条件维护，0.4加入令牌角色/单进程额度，0.5加入持久来源读ACL及更新重审。先按[令牌启动](ACCESS_CONTROL.md)配置HTTP，再按[来源权限与schema3升级](SOURCE_AUTHORIZATION.md)审阅授权；写入继续使用[条件合同](CONDITIONAL_WRITES.md)。未配置API503锁定、缺认证401、角色不足403；查询者没有来源授权时返回no_evidence。仍不声称自动完成等保测评。

0.6不改数据库，标准外部生成默认经固定子进程，加入[生成阶段墙钟预算与回收](GENERATION_WORKERS.md)。不是全请求硬时限；真实服务未配置时，可用不连接外部模型的generation_demo验证本地协议/超时/恢复。

0.7新增[事实覆盖/拒答评测工具](QUALITY_EVALUATION.md)，不改线上策略或schema。`python -X utf8 -m compliance_rag.quality_eval run --gate`在18题新合成回归集实际退出3：完整事实引用10/10，但无答案只拒2/8。可用`--responses output/new-responses.json`保留本地观测，再用score重放或compare逐题比较；输出文件不可覆盖。Tests通过表示可复现，不表示这个质量门禁已通过。

## 1. 无密钥即可验证业务闭环

先按 README 安装 `requirements.lock`，在仓库根目录运行：

```bash
python -X utf8 -m compliance_rag.rag_cli ingest examples/knowledge/v1.md --source-name knowledge/v1.md --config examples/knowledge/config-v1.json --create-only
python -X utf8 -m compliance_rag.rag_cli ingest examples/knowledge/v2.md --source-name knowledge/v2.md --config examples/knowledge/config-v2.json --create-only
python -X utf8 -m compliance_rag.rag_cli inventory
python -X utf8 -m compliance_rag.rag_cli ask "进入记录保留多久？" --standard-code TRAINING-POLICY --edition v2 --level 第三级 --security-class 安全物理环境
```

默认数据库 `output/knowledge.sqlite3`，重启后仍可查询。两份原创虚构手册共12块；v2第三级摘录含“180天”，v2第二级含“60天”，v1第三级含“90天”。这些数字故意不同，用来验证版本与级别隔离，**不是任何真实标准的要求**。

删除同一个来源后，它的块与向量同事务级联删除：

```bash
python -X utf8 -m compliance_rag.rag_cli source knowledge/v2.md
# 审阅当前来源后，将返回的标签替换下面的占位；不要照抄尖括号
python -X utf8 -m compliance_rag.rag_cli remove knowledge/v2.md --if-match "REPLACE_WITH_REVIEWED_ETAG"
```

再次查询v2应无证据；不会回退到v1回答。持有当前If-Match且内容/配置未变时返回unchanged、不增长修订号且保留ACL；create-only重复创建即412。实际修改正文/配置会清空普通读者授权并返回reader_grants_cleared，须人工审阅后重新授权。陈旧条件在事务内拒绝；解析/向量/事务失败保留旧来源和ACL。没有审批工作流或自动合并；条件写不等于用户权限控制。CLI是可信本地路径，不执行HTTP读ACL。

## 2. API 业务演示

```powershell
python -m compliance_rag.access output/access
$env:RAG_ACCESS_JSON = Get-Content -Raw -Encoding utf8 output/access/access.json
$env:RAG_DB_PATH = 'output/demo-v04.sqlite3'
python -m uvicorn compliance_rag.api:app --host 127.0.0.1 --port 8000 --workers 1 --no-access-log
```

output/access必须是全新私有目录；已有令牌应直接加载，勿重复初始化或泄露。另开终端加载维护令牌再运行演示：

```powershell
$env:RAG_API_TOKEN = (Get-Content -Raw -Encoding utf8 output/access/maintainer.token).Trim()
python -X utf8 examples/rag_api_client.py
```

样本已有则停止，不为重复演示删除或覆盖旧数据。Swagger页关闭，维护者可带认证读取/openapi.json。所有业务请求均须Authorization头；下面表格描述的JSON/条件头须在通过身份和角色校验后使用。

这个全流程客户端使用maintainer，所以可查全库。若用reader/analyst查询，先按[来源权限指南](SOURCE_AUTHORIZATION.md)运行manage_source_access.py读取ACL、审阅正文并携带access ETag设置读者；未授权不会因scope匹配而得到证据。不要用维护者权限展示普通用户隔离。

| 方法/路由 | 输入/用途 | 重要边界 |
| --- | --- | --- |
| POST /v1/parse | 保留原始结构解析接口 | 只有严格成功才能作为完整入库候选 |
| POST /v1/library/ingest | text/source_name/config + 条件头 | 新建If-None-Match:*，修改If-Match；事务内比较后才提交 |
| POST /v1/library/source | source_name | 私有规范化原文与source_etag；不存在404，不作任意文件读取 |
| GET /v1/library | 来源、版本、级别/类别清单、修订号 | 共享私有本地知识库，仅maintainer可读全量索引 |
| POST /v1/library/remove | source_name + If-Match | 只删除仍未变化的来源；旧标签412，缺条件428 |
| POST /v1/library/access | source_name | maintainer读取读者/来源状态及独立access_etag |
| POST /v1/library/access/update | source_name/readers + access If-Match | maintainer完整替换读者，限定已配置的查询身份；正文更新后重审 |
| POST /v1/search | question/scope/retrieval/top_k | scope+服务端身份ACL先过滤；快照变化409且无证据 |
| POST /v1/ask | search字段及 generation | extractive或llm；拒答也返回明确业务状态 |
| GET /v1/traces/{trace_id} | 本次trace标识 | 仅maintainer；不保存问题、正文、prompt或密钥 |

请求例子：

```json
{
  "question": "进入记录保留多久？",
  "scope": {
    "standard_code": "TRAINING-POLICY",
    "edition": "v2",
    "security_level": "第三级",
    "security_class": "安全物理环境"
  },
  "retrieval": "bm25",
  "top_k": 3,
  "generation": "extractive"
}
```

`status=evidence`是资料摘录，不是合规判定。`status=refused`检查reason：no_evidence、model_not_configured、model_abstained、invalid_model_citation、invalid_model_selection、knowledge_changed或静态upstream错误。业务拒答HTTP200；结构/索引问题422、存储503、字节/帧预算413；来源条件缺失428、陈旧412、歧义400；认证/角色/额度还可返回401/403/429。不要只判断HTTP成功，写请求不自动重试覆盖。

## 3. 真实本地中文语义检索

BM25是默认可复现基线，不将它或哈希投影冒充语义嵌入。可选真实 BGE-small-zh ONNX（512维）：

```bash
python -m pip install -r requirements-semantic.lock
python -X utf8 -m compliance_rag.rag_cli prepare-model
```

下载公开权重需要网络；代码固定 `Qdrant/bge-small-zh-v1.5` 的提交 `46fbe35fd4374a00fee7de77dfddaeb6dd6a2c59`，不会自动使用滚动latest。命令返回本机模型目录；以下将其记为 `<model-dir>`，请替换为真实目录，不照抄尖括号。

```bash
python -X utf8 -m compliance_rag.rag_cli evaluate --model-path "<model-dir>" --out output/my-semantic-report.json
python -X utf8 -m compliance_rag.semantic_smoke --model-path "<model-dir>"
```

第二条命令禁止 socket连接/DNS，同时加载模型、运行真实向量和20问评测、检查超512 token拒绝，确保没有在推理过程中上传文档。模型初始化及下载不计入评测P95。可选依赖目前只在Windows/Python3.12.8完成真实运行；常规六矩阵CI不下载这些权重，不声称每个平台都验证过ONNX。

要让API使用真实模型，在**启动服务前**设置 `RAG_EMBEDDING_MODEL_PATH=<model-dir>` 和新的 `RAG_DB_PATH=output/semantic.sqlite3`，重新导入；客户端再运行：

```bash
python -X utf8 examples/rag_api_client.py --retrieval hybrid
```

离线BM25数据库和向量数据库不要混用。数据库绑定模型名称、FastEmbed版本、模型/分词器文件组合摘要和维度；更换模型必须使用新的库并显式重建。文件摘要绑定实际字节，不证明下载来源绝对可信。

本版本对过滤后的最多2000块做精确余弦扫描，不是ANN/HNSW或外部向量数据库。RRF(k=60)融合BM25/向量前50候选；同分用块ID稳定排序，不另冒充cross-encoder。中文采用字符及二字组加英文词的简单分词；不是完整中文分词器。BM25统计也只在过滤后语料计算，防止先混排再过滤导致的候选缺失。

语义阈值0.50是本套开发样本下的启发式，不是答案置信度，也没有独立验证集。`evaluate --dense-min-cosine 0.72` 可重放过高阈值导致的召回下降。不能把这次调参当作普遍最优或上线阈值。

## 4. 接入 OpenAI 兼容生成服务

只在服务端配置。模型选摘会将**问题和最多6000字符的检索原文**发送到配置服务；上传真实资料前须确认许可、服务商数据政策和脱敏规则。

PowerShell 7 示例（密钥仅在本机遮罩输入；不要回传聊天、不要粘入脚本）：

```powershell
$env:RAG_ENABLE_EXTERNAL = '1'
$env:RAG_LLM_BASE_URL = 'https://你的已授权服务域名/v1'
$env:RAG_LLM_MODEL = '服务商实际提供的模型名称'
$env:RAG_LLM_API_KEY = Read-Host '仅在本机输入 API Key' -MaskInput
$env:RAG_LLM_DEADLINE_SECONDS = '45'
$env:RAG_LLM_WORKERS = '1'
$env:RAG_ACCESS_JSON = Get-Content -Raw -Encoding utf8 output/access/access.json
python -m uvicorn compliance_rag.api:app --host 127.0.0.1 --port 8000 --workers 1 --no-access-log
```

已按第2节初始化访问策略并在另一个终端加载维护令牌后：`python -X utf8 examples/rag_api_client.py --llm`，如服务已启用语义库可再加 `--retrieval hybrid`。一般仅查询的客户端使用analyst令牌才能调用llm；reader请求llm会403。`.env` 被Git忽略但**不自动加载**，操作系统环境变量必须在启动进程前生效。若用旧版PowerShell，使用系统环境变量管理器或你的密钥管理工具，不要明文提交。

客户端不能提交base_url、api_key、model、数据库路径、预算或进程命令，多余字段422。外部地址必须HTTPS，HTTP仅回环；禁重定向/环境代理，连接5秒/读取30秒，只尝试一次，响应64KiB。0.6另由父进程监督外部选摘默认45秒的墙钟预算，超时终止自有子进程并确认回收；回收不确定则保留隔离容量。预算仅覆盖选摘阶段，OS创建/清理可能超出；无全请求SLA、费用预算或远端任务取消保证，详见worker指南。

适配 `POST <base_url>/chat/completions`、messages、`response_format={"type":"json_object"}` 与 choices[0].message.content。第三方兼容性并不由OpenAI文档保证；不支持此子集的服务会失败关闭，不静默删掉保护参数重试。本次未配置真实生成服务凭据，**真实LLM端到端、服务商模型质量/费用尚未验证**；已验证的是真实向量模型、真实本地HTTP和适配层确定性故障契约。

## 5. 为什么不直接展示模型的自由回答

模型只返回 `abstain` 与 `[{citation_id, quote}]`。服务端严格拒绝多余字段、伪造ID、非连续原文引句、重复摘录、部分截断响应或工具调用，再由程序生成带引用的答复。这牺牲自由改写，换取每句话可核对；适合先找依据，再由人审核的合规资料场景。

返回的quote有规范化原文字符区间和行号、块ID、版本/级别/安全类和源摘要。区间规则沿用第一阶段：规范化Unicode字符[start,end)，行号1-based。同一quote多次出现时定位首个精确匹配。

**精确引用不是语义蕴含证明。** 相关但缺少加密算法的案例仍会返回相关原文；抽取模式不理解所问事实是否缺失。模型可能选择无关但真实的摘录，恶意原文指令也可能被原样引用。它们不会被执行，但仍需要人工核对；不能据此宣称消除了幻觉或注入。

## 6. 持久化、更新和追踪边界

- 文本、块与向量在SQLite同事务替换；foreign_keys开启，来源删除级联清理。每次真正修改递增全局revision。
- 查询在同一读事务取revision和候选；模型结束后再比对当前revision，变化即拒答且移除旧引用。**最后复核到发送之间仍有窗口**，不承诺线性化撤销或跨实例分布式快照。
- 原始文本和检索结果存本地，未加密；文件目录/备份权限须由运行者保障。
- trace只保存ID、revision、状态/原因、检索/生成模式、候选/引用数量及耗时，保留最近1000条；追踪不是不可篡改审计。
- 每库最多32来源、2000块、8MiB提交文本；输入1MiB、HTTP2MiB/4096帧、问题500字符、top_k≤5、上下文总6000字符。字符限制不等于token预算；BGE另按真实分词器512 token检查，超限拒绝而不静默截断。
- API已有静态角色、来源读ACL、单进程额度与外部选摘子进程预算；没有租户/段落权限或真实IdP，管理员可看全库。版本过滤**不是授权**。仍需全请求资源隔离/持久任务恢复/操作审计；仅单worker回环，可信CLI/Python路径不走HTTP权限和额度。标准CLI生成工厂同样使用新worker，自定义注入生成器需自行保证预算。

## 参考与许可

[官方OpenAI Chat Completions协议](https://developers.openai.com/api/reference/resources/chat/subresources/completions/methods/create)及[结构化输出说明](https://developers.openai.com/api/docs/guides/structured-outputs?api-mode=chat)用于核对请求格式；JSON模式不等于业务schema正确，必须二次验证。

[FastEmbed官方模型清单](https://qdrant.tech/documentation/embeddings/fastembed/)用于核对中文模型/维度；代码和开发评测不代表模型权重归本项目所有。下载者仍需核对模型自身许可和适用性。
