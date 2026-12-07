# Codex Skills

## 学习通课程作业与每日一题

[`chaoxing-daily-question`](chaoxing-daily-question/SKILL.md) 用于处理超星学习通的普通课程作业和班级「每日一题」。

| 场景 | 功能 |
| --- | --- |
| 课程作业 | 从分享题面读取题目和公式，在学习通核对标题、题数、未交状态和截止时间，按题号整理答案。 |
| 手写作业 | 在指定纸面排版答案，检查公式字形和裁切，按题上传图片并确认加载。提交后核对学习通回执。 |
| 接口提交 | 在用户授权后，检查题号、填空数量和已有草稿，调用学习通的课程作业接口提交，并读取提交时间及平台公布的分数或批阅状态。 |
| 每日一题 | 查找班级小组和话题，检查自己的回复记录，解答题目，并按用户要求补发手写答案图。 |

已在线验证普通填空题的接口提交，以及数学手写作业的逐题图片上传与网页提交。纯文本简答题的接口提交通过了本地测试。附件作业、特殊题型和人工验证使用学习通网页。

[作业网页流程](chaoxing-daily-question/references/homework-browser.md) · [课程作业接口用法](chaoxing-daily-question/references/homework-api.md) · [小组话题接口参考](chaoxing-daily-question/references/api.md)
