# Codex Skills

## 学习通课程作业与每日一题

[`chaoxing-daily-question`](chaoxing-daily-question/SKILL.md) 用于处理超星学习通的普通课程作业和班级「每日一题」。

| 场景 | 功能 |
| --- | --- |
| 课程作业 | 核对作业标题、未交状态和截止时间，读取题面并按题号整理答案。 |
| 接口提交 | 在用户授权后，检查题号、填空数量和已有草稿，调用学习通的课程作业接口提交，并读取提交时间及平台公布的分数或批阅状态。 |
| 每日一题 | 查找班级小组和话题，检查自己的回复记录，解答题目，并按用户要求补发手写答案图。 |

普通填空题已在线验证接口提交，纯文本简答题通过了本地测试。附件作业、特殊题型和人工验证使用学习通网页。接口调用使用当前账号的登录会话。

[课程作业接口用法](chaoxing-daily-question/references/homework-api.md) · [小组话题接口参考](chaoxing-daily-question/references/api.md)
