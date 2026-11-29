# 课程作业接口

适用于 `mooc1.chaoxing.com` 的普通课程作业。客户端可以通过 HTTPS 读取作答表单并使用该表单的原生提交接口。提交普通填空题已做线上验证。简答等题型只支持表单识别出的纯文本答题框，附件、特殊题型和验证码使用原网页。

## 定位和核对

1. 在已登录的学习通课程中打开「作业」，比对班级、标题、未交状态和截止时间。选择一道作业后，使用浏览器实际打开的 `https://mooc1.chaoxing.com/mooc-ans/mooc2/work/dowork?...` 链接。作答链接和表单参数来自当前账号和当前页面。
2. 用 `inspect` 读取标题、作业 ID、截止时间、题号、题干、媒体引用和填空数量。音频、图片或公式题以原页面显示或播放的内容为准。
3. 按作业 ID 和题号整理 JSON。填空值是按原顺序排列的字符串数组，包括只有一个空的题。简单文本题用单个字符串。按题目要求检查格式与内容。
4. 用 `prepare` 检查目标作业、全部题号、空数和已有草稿。`inspect` 和 `prepare` 只读。确认用户授权提交的是这份作业后，执行一次 `submit`。

```json
{
  "work_id": "123",
  "answers": {
    "456": ["first blank", "second blank"],
    "457": "A short written answer."
  }
}
```

已有不同草稿时，先确认需要覆盖哪些内容。明确要求替换当前作业草稿时才使用 `--replace-draft`。题型缺少可映射的答题字段时，打开网页处理该作业。

## 登录与执行

脚本使用当前账号在 `mooc1.chaoxing.com` 的登录态。使用已有安全登录会话设置进程环境变量 `CX_HOMEWORK_COOKIE`，也兼容同源的 `CX_COOKIE`。不要把 Cookie 或请求标头贴到聊天、写入技能、写入日志或传给其他域名。

```text
python scripts/homework.py inspect --url <当前作答链接>
python scripts/homework.py prepare --url <当前作答链接> --answers <答案.json>
python scripts/homework.py submit  --url <当前作答链接> --answers <答案.json>
```

Windows 上可以在 Edge 的开发者工具「网络」中刷新当前作答页，复制该 `dowork` 文档请求的请求标头，留在本机剪贴板。使用 PowerShell 助手，它会从标头确定目标作业，只在子进程的环境里使用 Cookie，调用结束后恢复原进程环境。登录状态已过期时，重新在浏览器登录并复制当前会话的标头。

```powershell
& .\scripts\homework-from-clipboard.ps1 inspect
& .\scripts\homework-from-clipboard.ps1 prepare -Answers .\answers.json
& .\scripts\homework-from-clipboard.ps1 submit  -Answers .\answers.json
```

## 提交结果

- `confirmed` 表示平台接受提交，并已从回执读到 `submitted_at`。若发布分数，返回 `score`，否则可能显示等待教师批阅。
- `accepted` 表示平台接受了请求，但还没读到正式回执。打开课程作业列表核对该作业状态。请求超时、接口响应不明确或发生跳转时，同样先查状态，避免重复提交。
- 平台返回登录异常、验证码或提交次数限制时，回到学习通按正常流程处理。

脚本从实际作答页面读取 `#submitForm`，核对课程、班级和作业 ID。正式提交前按网页版流程调用 `/mooc-ans/work/validate`。校验通过后使用页面给出的 `/mooc-ans/work/addStudentWorkNewWeb` 表单地址及签名参数，再读 `/mooc-ans/mooc2/work/prompt` 回执。请求限制在 HTTPS 的 `mooc1.chaoxing.com`，且不自动跟随重定向或重试 POST。
