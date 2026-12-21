# 双人校对评测标注

## 为什么要先校对

评测器可以验证引文和范围，却仍依赖人工指定哪些事实足以回答问题。潮池合成草稿把“交接记录保留45天”用作归档目录的答案。引用确实存在且同属运维范围，但归档目录条款写的是90天。两份模拟审阅都选中90天，比较器识别出草稿不一致。若直接用草稿评分，引用正确条款的目标反而可能失分。

0.13将校对流程接入现有评测套件。在建模或调参前，组织者可以对同一份问题和资料收集两份单独标注，然后逐题处理遗漏、待核实、两人分歧和草稿错误。

```mermaid
flowchart LR
    D[评测草稿和授权来源] --> P[问题与来源清单]
    P --> L[审阅人甲]
    P --> R[审阅人乙]
    L --> C[校验原文与逐题比较]
    R --> C
    D --> C
    C --> A[分歧报告与人工裁决]
    A --> E[修订后的评测套件]
```

## 在本机复现

从仓库根目录安装[基础依赖](../README.md)，指定新的输出路径。

```bash
python -X utf8 -m compliance_rag.quality_review prepare --suite examples/review/draft-suite.json --out output/review-packet-new.json
python -X utf8 -m compliance_rag.quality_review compare --suite examples/review/draft-suite.json --left examples/review/left-synthetic.json --right examples/review/right-synthetic.json --out output/review-report-new.json --gate
python -X utf8 -m pytest tests/test_quality_review.py -q
```

公开示例使用[原创潮池手册](../examples/review/tidepool-policy.md)、[草稿](../examples/review/draft-suite.json)及[左](../examples/review/left-synthetic.json)、[右](../examples/review/right-synthetic.json)两份AI辅助模拟标注。所有记录标为 `synthetic-exercise`。第二条命令实际输出[五题报告](../examples/evaluation/quote-review.json)并退出3，其中通过1题，待复核、答拒分歧、证据分歧、草稿分歧各1题。去掉 `--gate` 时，成功写报告退出0。输入不合法或路径冲突退出2。已有输出保持原样，文件以独占方式发布。

## 给自己的资料做校对

1. 准备现有 `quote-eval-v1` 草稿及同目录来源。需要处理获许可的私有资料时，将 `authorship` 设为 `operator-supplied-authorized-draft`，只在本地授权范围内保管。文件清单绑定规范化原文哈希和完整范围。
2. 执行 `prepare`，向两位获准接触资料的审阅者分别提供问题包和对应资料，请他们各自填写。问题包包含问题文本、范围、来源清单、原文哈希和 `packet_sha256`。草稿标签、理由、事实锚点和被测输出留在组织者一侧。问题包本身也可能包含私密信息，按资料分级保管。
3. 按两个[提交样例之一](../examples/review/left-synthetic.json)填写 `quote-review-v1`。使用不同的非个人标识，填入同一包摘要和匹配的 `origin`。真实审阅者使用自报的 `declared-human`。每题恰好出现一次，给出 `expect` 和非空理由。有答案的题提交一组或多组必需事实，每组可以列出多个候选原文锚点。拒答或待定题用 `refuse` 或 `unsure`，两者的事实列表均为空。
4. 组织者本地运行 `compare`。处理分歧后另存草稿和报告，保持原始记录可追溯。问题、来源内容、范围、顺序或来源类型变化会生成不同问题包摘要。草稿标签本身发生变化时，原审阅仍可参与对比，但比较器会重新核对新草稿并记录其新指纹。评测套件指纹改变后，对新套件重新采集模型观测，再用评测器评分。

| 报告判定 | 条件 |
| --- | --- |
| `accepted` | 两份意见的答拒判断和事实组精确一致，且与草稿一致 |
| `needs_review` | 至少有一份判断为待定 |
| `answerability_disagreement` | 两份意见分别选择回答和拒绝 |
| `anchor_disagreement` | 答拒一致，必要事实组或组内原文锚点不同 |
| `draft_mismatch` | 两份意见一致，但答拒或事实组与草稿不同 |

比较先验证两份提交覆盖全部题目、包摘要正确、审阅标识不同、标注来源声明一致。每个锚点必须是当前来源内唯一且处于问题范围的逐字片段，重叠的重复匹配同样拒绝。比较忽略理由措辞、事实ID和事实组内顺序，保留必要事实的分组。例如“证据A或B可证明同一事实”和“必须分别证明A及B”会被判为分歧。校对门禁要求所有题目为 `accepted`，报告保留全部题目及摘要供人工处理。

## 资产、权限与局限

| 资产与边界 | 处理方式 |
| --- | --- |
| 草稿与被评估目标 | 问题包只含问题和来源清单。评测器仍只把当前问题和范围交给被测目标。组织者负责安排独立审阅 |
| 原文、标注与报告 | 输入有大小限制及摘要绑定。报告仅含匿名题号、静态判定、来源类型、计数和摘要。组织者使用不含个人信息的题号 |
| 获许可的私有草稿 | 评测器使用本地抽取。尝试指定LLM时在读取兼容服务配置之前退出。已有本地BGE可辅助检索，权重由操作者准备 |
| 人员与真实性 | 标识和来源类型均自报，摘要用于匹配输入版本。独立性、身份、权限和来源许可由组织者确认 |

整个流程检验标注的一致性和证据位置。审阅者可能达成同样的错误意见，等价改写也可能因原文选取不同而触发复核。公开报告来自AI辅助原创合成演练，实际人工标注质量与真实生成服务效果需要另外验证。 [评测器](QUALITY_EVALUATION.md) · [项目复盘](PROJECT_STORY.md)
