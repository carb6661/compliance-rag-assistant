# 按当前权限查看引用原文

## 业务场景

核验清单显示“回放记录保留46天”，审阅者需要看它前后的适用条件。此前普通读者只能查看问答或字段返回的片段，完整来源读取由维护者使用。0.14增加按引用查看原文的查询接口，读者可在当前来源授权下核对所选片段、行号和有限上下文。

合成山谷规程在这句话前写“仅针对隔离演练”，后写“日常交接不适用该期限”。演示从字段答案取得引用，再用相同读者访问核验接口并看到这两个限制。相邻安全类的文字留在边界之外。 [合成资料](../examples/facts/evidence-policy.md) · [运行报告](../examples/evaluation/evidence-replay.json)

## 接口及调用

`POST /v1/evidence` 使用现有reader、analyst或maintainer令牌和任务额度。请求正文包含下面的字段。

| 字段 | 含义 |
| --- | --- |
| source_name | 引用中的source，沿用相对来源标签验证 |
| chunk_id | 当前引用的块ID，64位十六进制 |
| source_etag | 引用对应的带双引号强来源标签 |
| source_sha256 | 引用对应的规范化来源摘要 |
| scope | 标准编号、版本、安全级别，安全类可选 |
| start_char / end_char | 规范化原文的Unicode字符半开区间，选中长度4至2000字符 |
| context_chars | 选中区间前后各扩展的字符数，默认150，范围0至500 |

API继续固定监听本机单worker。按[令牌指南](ACCESS_CONTROL.md)配置服务后，业务调用方可从已有问答中构造请求。

```python
# answer是 /v1/ask 的JSON结果，question_scope是该次提问使用的scope。
citation = answer["citations"][0]
payload = {
    "source_name": citation["source"],
    "chunk_id": citation["chunk_id"],
    "source_etag": citation["source_etag"],
    "source_sha256": citation["source_sha256"],
    "scope": question_scope,
    "start_char": citation["start_char"],
    "end_char": citation["end_char"],
    "context_chars": 150,
}
# client沿用已配置本地API和服务端令牌的HTTP客户端。
response = client.post("/v1/evidence", json=payload)
```

字段答案中的 `answers[i].citations[j]` 也含同样的定位字段，使用该字段查询的scope即可。演示里的 `locator` 展示完整转换。坐标以去BOM、统一换行后的字符串为准，中文、emoji及重复句子均按给定位置读取。 [可运行示例](../compliance_rag/evidence_demo.py)

成功返回当前revision、来源摘要和标签、块元数据，以及以下内容。

- `selection` 包含选中原文、绝对字符区间和起止行号。
- `context` 包含有限上下文及其绝对位置。上下文最多3000字符，并截在同一块的起止区间内。
- `selection_in_context` 提供选中部分相对context的字符偏移，供调用方高亮。

调用方将Markdown按纯文本展示，可直接核对原文措辞。引用坐标表达定位信息，查看时仍需当前来源读权。获得授权的调用者也可以指定同块内其他合法区间，接口不会认证这些坐标曾由某次问答生成。

| HTTP结果 | 处理方式 |
| --- | --- |
| 200 | 显示原文、行号及上下文，并标出所选区间 |
| 404 evidence_unavailable | 引用当前不可查看，重新检索或联系维护者核对授权及来源版本 |
| 409 knowledge_or_access_changed | 本次读取得到的快照在发布复核时已变化，重新获取引用 |
| 422 | 修正请求类型、范围及引用字段 |
| 401、403、429或503 | 沿用现有认证、路由权限、额度和服务状态处理 |

不存在、无权、错块、错范围、旧标签、错误来源摘要及越块坐标使用相同404正文。错误响应仅含静态诊断。接口各类响应继续采用no-store。

发布复核使用整个资料库的revision，无关来源的真实变更也可能使当前请求返回409。调用方可重新取得当前引用，由操作者核对后重试。

## 实现与信任边界

```mermaid
flowchart LR
    R[当前令牌与引用定位] --> A[来源授权和资料范围的SQL过滤]
    A --> V[块ID/来源标签/摘要核对]
    V --> S[规范化原文切片与同块上下文]
    S --> P[修订和当前权限复核]
    P --> O[原文与行号 或 静态错误]
```

范围和来源ACL在SQL内筛选，未授权记录不会进入元数据解码和原文切片。来源名称按数据库标签查找，数据从私有SQLite读取。随后用现有source ETag与摘要校验版本，用当前块边界限制字符区间，最后调用已有发布检查。实现复用认证身份、准入额度、来源标签和修订合同。 [代码](../compliance_rag/evidence.py)

引用对应的来源发生真实替换、删除重建或恢复库instance变更时，即使同名同文也需要重新取得标签。真实换版还会按原流程清读者授权，重新授权后旧引用仍不可用。字段标记被撤销时，只要原文和来源读权仍有效，读者仍能查看这段原文。接口核验的是来源片段，字段的当前审批状态应另查相应工作流。

资产包括正文、引用、版本元数据和权限状态。维护者可读全库，普通读者受来源ACL控制，可信Python SDK默认identity=None。最终发布检查与网络发送之间仍存在时间窗口，已经显示的文字需要调用方妥善处理。原文真伪、条件是否充分及问题是否被完整回答由审阅者核对。

## 实际复现

安装基础依赖后，在仓库根目录执行。

```bash
python -X utf8 -m compliance_rag.evidence_demo
python -X utf8 -m compliance_rag.live_smoke
python -X utf8 -m pytest tests/test_evidence.py -q
```

第一个演示使用实际SQLite和FastAPI进程内ASGI，来源及标记计划AI辅助原创。reader读完整来源返回403，核对获准引用返回200并显示限制条件。隐藏来源返回404，换版并重新授权后旧引用仍404，新引用显示47天；随后撤权返回404。第二个命令启动真实Uvicorn回环HTTP，复现问答引用核验及换版后拒绝。

测试还覆盖BOM/CRLF、emoji、同块第二次出现的句子、起止行及高亮偏移、相邻安全类边界、隐藏元数据损坏、凭据轮换、旧引用在恢复后不可用、最终复核撤权，以及查询的只读性质。原文、审批标记和审计记录保持各自职责。 [项目复盘与简历模板](PROJECT_STORY.md) · [验证记录](VALIDATION.md)
