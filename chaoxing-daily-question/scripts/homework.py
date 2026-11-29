#!/usr/bin/env python3
"""Read and submit standard Chaoxing student homework forms over HTTPS."""

import argparse
from html import escape
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import re
import sys
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qsl, urlencode, urljoin, urlsplit, urlunsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener


ORIGIN = "https://mooc1.chaoxing.com"
WORK_PAGE = "/mooc-ans/mooc2/work/dowork"
VALIDATE = "/mooc-ans/work/validate"
SUBMIT = "/mooc-ans/work/addStudentWorkNewWeb"
RECEIPT = "/mooc-ans/mooc2/work/prompt"
BLANK_TYPES = {"2", "9", "10"}
TEXT_TYPES = {"4", "5", "6", "7", "8", "18"}


class HomeworkError(Exception):
    pass


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def checked_url(url, path):
    parsed = urlsplit(url)
    if (parsed.scheme, parsed.netloc, parsed.path) != ("https", "mooc1.chaoxing.com", path) or parsed.fragment:
        raise HomeworkError("链接必须来自学习通 mooc1.chaoxing.com 的对应课程作业页面。")
    return parsed


class Client:
    def __init__(self, cookie, user_agent, opener=None):
        if not cookie or any(char in cookie for char in "\r\n"):
            raise HomeworkError("请提供当前 mooc1.chaoxing.com 的登录会话。")
        self.headers = {"Cookie": cookie, "User-Agent": user_agent}
        self.opener = opener if opener is not None else build_opener(NoRedirect())

    def read(self, url, path, *, referer=None, fields=None, ajax=False):
        checked_url(url, path)
        headers = dict(self.headers)
        if referer:
            checked_url(referer, WORK_PAGE)
            headers["Referer"] = referer
        if ajax:
            headers.update({"Accept": "application/json", "X-Requested-With": "XMLHttpRequest"})
        data = None
        if fields is not None:
            headers.update({"Origin": ORIGIN, "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8"})
            data = urlencode(fields).encode("ascii")
        try:
            with self.opener.open(Request(url, data=data, headers=headers), timeout=25) as response:
                return response.read().decode("utf-8")
        except HTTPError as exc:
            if 300 <= exc.code < 400:
                raise HomeworkError("作业请求发生跳转，请在学习通核对登录或提交状态。") from None
            raise HomeworkError(f"学习通返回 HTTP {exc.code}。") from None
        except (OSError, URLError, UnicodeError):
            raise HomeworkError("无法读到完整的学习通响应。") from None

    def json(self, *args, **kwargs):
        try:
            value = json.loads(self.read(*args, ajax=True, **kwargs))
        except json.JSONDecodeError:
            raise HomeworkError("接口返回了非 JSON 内容，请在学习通核对状态。") from None
        if not isinstance(value, dict):
            raise HomeworkError("学习通接口响应格式有变。")
        return value


class HomeworkPage(HTMLParser):
    def __init__(self, source):
        super().__init__(convert_charrefs=True)
        self.body = []
        self.fields = {}
        self.controls = {}
        self.stems = {}
        self.action = None
        self.method = None
        self.in_form = False
        self.qid = None
        self.capture = None
        self.ignored = set()
        self.title = []
        self.feed(source)
        self.close()

    def field(self, name, value):
        if name in self.fields:
            raise HomeworkError("作业表单含重复字段，请在网页上处理这份作业。")
        self.fields[name] = value

    def handle_starttag(self, tag, pairs):
        attrs = dict(pairs)
        if tag in {"script", "style", "noscript"}:
            self.ignored.add(tag)
        if self.ignored:
            return
        if tag == "form" and attrs.get("id") == "submitForm":
            self.action = attrs.get("action")
            self.method = attrs.get("method", "get").lower()
            self.in_form = True
        if tag == "input":
            value = attrs.get("value") or ""
            if attrs.get("id") in {"addTimes", "limitWorkSubmitTimes", "enc"}:
                self.controls[attrs["id"]] = value
            if self.in_form and attrs.get("name") and "disabled" not in attrs:
                if attrs.get("type", "text").lower() == "hidden":
                    self.field(attrs["name"], value)
        if tag == "h2" and "mark_title" in (attrs.get("class") or "").split():
            self.capture = (tag, self.title)
        if self.in_form:
            match = re.fullmatch(r"question(\d+)", attrs.get("id") or "")
            if match:
                self.qid = match.group(1)
                self.stems[self.qid] = {"text": [], "media": []}
            if tag == "h3" and self.qid and "mark_name" in (attrs.get("class") or "").split():
                self.capture = (tag, self.stems[self.qid]["text"])
            if self.capture and self.capture[0] == "h3" and tag in {"img", "audio", "video", "source", "iframe"}:
                if attrs.get("src"):
                    self.stems[self.qid]["media"].append({"tag": tag, "src": attrs["src"]})
            if tag == "textarea" and attrs.get("name") and "disabled" not in attrs:
                self.field(attrs["name"], "")
                self.capture = (tag, attrs["name"])

    def handle_startendtag(self, tag, pairs):
        self.handle_starttag(tag, pairs)
        self.handle_endtag(tag)

    def handle_endtag(self, tag):
        self.ignored.discard(tag)
        if self.capture and self.capture[0] == tag:
            self.capture = None
        if tag == "form":
            self.in_form = False
            self.qid = None

    def handle_data(self, data):
        if self.ignored:
            return
        if self.capture:
            tag, target = self.capture
            if tag == "textarea":
                self.fields[target] += data
                return
            target.append(data)
        self.body.append(data)

    def questions(self):
        out = []
        for qid, stem in self.stems.items():
            kind = self.fields.get("answertype" + qid)
            names = []
            if kind in BLANK_TYPES:
                count = self.fields.get("tiankongsize" + qid, "")
                if count.isdecimal() and 0 < int(count) <= 100:
                    names = [f"answerEditor{qid}{i}" for i in range(1, int(count) + 1)]
            elif kind in TEXT_TYPES:
                names = ["answer" + qid]
            if any(name not in self.fields for name in names):
                names = []
            out.append({"id": qid, "type": kind, "fields": names,
                        "text": tidy(stem["text"]), "media": stem["media"]})
        return out


def tidy(parts):
    return " ".join(" ".join(parts).split())


def prepare(page, work_url, answers=None, replace=False):
    work_query = dict(parse_qsl(checked_url(work_url, WORK_PAGE).query))
    if not page.action or page.method != "post" or not page.stems:
        raise HomeworkError("页面没有可作答的作业表单，请核对登录、截止时间和作业状态。")
    action = checked_url(urljoin(work_url, page.action), SUBMIT)
    fields = dict(page.fields)
    for field, parameter in (("courseId", "courseId"), ("classId", "classId"),
                             ("cpi", "cpi"), ("workRelationId", "workId")):
        if not fields.get(field, "").isdecimal() or fields[field] != work_query.get(parameter):
            raise HomeworkError("作业链接与网页中的课程、班级或作业编号不一致。")
    params = dict(parse_qsl(action.query, keep_blank_values=True))
    if (params.get("courseid") != fields["courseId"] or params.get("_classId") != fields["classId"]
            or not params.get("token") or not params.get("totalQuestionNum")):
        raise HomeworkError("作业提交表单缺少当前课程的有效参数。")
    questions = page.questions()
    qids = [question["id"] for question in questions]
    listed = fields.get("answerwqbid", "").strip(",")
    if listed and listed.split(",") != qids:
        raise HomeworkError("页面的题号顺序与表单不一致。")
    due = re.search(r"作答时间\s*[：:]?\s*(\d\d-\d\d\s+\d\d:\d\d)\s*至\s*(\d\d-\d\d\s+\d\d:\d\d)", tidy(page.body))
    plan = {"title": tidy(page.title), "work_id": fields["workRelationId"],
            "deadline": due.group(2) if due else None, "questions": questions}
    if answers is None:
        return plan, None, None
    if answers.get("work_id") != plan["work_id"] or not isinstance(answers.get("answers"), dict):
        raise HomeworkError("答案文件的 work_id 与当前作业不一致，或缺少 answers 对象。")
    by_id = answers["answers"]
    if set(by_id) != set(qids):
        raise HomeworkError("答案文件需要与当前页面的全部题号一一对应。")
    for question in questions:
        qid, names = question["id"], question["fields"]
        if not names:
            raise HomeworkError(f"题目 {qid} 的题型需要在网页上作答。")
        values = by_id[qid] if question["type"] in BLANK_TYPES else [by_id[qid]]
        if not isinstance(values, list) or len(values) != len(names):
            raise HomeworkError(f"题目 {qid} 的空数与答案文件不一致。")
        for name, answer in zip(names, values):
            if not isinstance(answer, str) or not answer.strip():
                raise HomeworkError(f"题目 {qid} 有空白或无效答案。")
            answer = answer.strip()
            existing = HomeworkPage(fields[name])
            previous = tidy(existing.body)
            has_embeds = re.search(r"<(?:img|iframe|audio|video|embed)\b", fields[name], re.I)
            if not replace and (has_embeds or (previous and previous != tidy([answer]))):
                raise HomeworkError(f"题目 {qid} 有不同的已有作答，请先核对草稿。")
            fields[name] = "<p>" + escape(answer, quote=False).replace("\n", "<br/>") + "</p>"
    fields["answerwqbid"] = ",".join(qids) + ","
    version = params.get("version", "0")
    if not version.isdecimal():
        raise HomeworkError("作业表单版本无法识别。")
    params.update(ua="pc", formType="post", saveStatus="1", version=str(int(version) + 1))
    return plan, fields, urlunsplit(action._replace(query=urlencode(params)))


def invoke_submit(client, page, work_url, fields, endpoint):
    try:
        attempts = int(page.controls.get("addTimes") or 0)
        maximum = int(page.controls.get("limitWorkSubmitTimes") or 100)
    except ValueError:
        raise HomeworkError("无法核对平台的作答次数限制。") from None
    if attempts < 0 or maximum < 0 or attempts > maximum:
        raise HomeworkError("平台要求进行作答验证，请在学习通网页处理。")
    ids = {name: fields[name] for name in ("courseId", "classId", "cpi")}
    validation = client.json(ORIGIN + VALIDATE + "?" + urlencode(ids), VALIDATE, referer=work_url)
    if str(validation.get("status")) != "3":
        raise HomeworkError("平台未通过常规作答校验，请在学习通网页核对登录或验证码。")
    try:
        response = client.json(endpoint, SUBMIT, referer=work_url, fields=fields)
    except HomeworkError as exc:
        raise HomeworkError(f"提交结果待核对。{exc} 请查看作业列表后再决定是否重试。") from None
    if response.get("status") not in (True, 1, "1"):
        if response.get("status") in (False, 0, "0"):
            raise HomeworkError("平台没有接受这次提交，请在作业页查看反馈。")
        raise HomeworkError("提交结果待核对，学习通返回了未知状态。请先查看作业列表。")
    ids.update(workId=fields["workRelationId"], answerId=fields.get("workAnswerId", ""),
               enc=page.controls.get("enc", ""))
    result = {"status": "accepted", "work_id": fields["workRelationId"],
              "student_status": response.get("stuStatus")}
    try:
        receipt = HomeworkPage(client.read(ORIGIN + RECEIPT + "?" + urlencode(ids), RECEIPT, referer=work_url))
    except HomeworkError:
        return result
    receipt_text = tidy(receipt.body)
    timestamp = re.search(r"提交时间\s*[:：]\s*(\d{2,4}[-/]\d\d(?:[-/]\d\d)?\s+\d\d:\d\d(?::\d\d)?)", receipt_text)
    if timestamp:
        result.update(status="confirmed", submitted_at=timestamp.group(1))
        score = re.search(r"(?<![\d.])(\d+(?:\.\d+)?)\s*分", receipt_text)
        if score:
            result["score"] = score.group(1)
        elif "等待教师批阅" in receipt_text:
            result["grading"] = "等待教师批阅"
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("inspect", "prepare", "submit"))
    parser.add_argument("--url", default=os.environ.get("CX_HOMEWORK_URL"))
    parser.add_argument("--answers", type=Path)
    parser.add_argument("--replace-draft", action="store_true")
    args = parser.parse_args()
    if not args.url or (args.operation != "inspect" and args.answers is None):
        parser.error("需要课程作答链接。prepare 和 submit 还需要 --answers。")
    try:
        auth = os.environ.get("CX_HOMEWORK_COOKIE") or os.environ.get("CX_COOKIE", "")
        client = Client(auth, os.environ.get("CX_HOMEWORK_USER_AGENT", "Mozilla/5.0"))
        page = HomeworkPage(client.read(args.url, WORK_PAGE))
        answers = None if args.operation == "inspect" else json.loads(args.answers.read_text(encoding="utf-8-sig"))
        if answers is not None and not isinstance(answers, dict):
            raise HomeworkError("答案文件需要一个 JSON 对象。")
        plan, fields, endpoint = prepare(page, args.url, answers, args.replace_draft)
        if args.operation == "submit":
            output = invoke_submit(client, page, args.url, fields, endpoint)
            output["title"] = plan["title"]
        else:
            output = plan
            if answers is not None:
                output["prepared"] = True
        print(json.dumps(output, ensure_ascii=False, indent=2))
        return 3 if output.get("status") == "accepted" else 0
    except (HomeworkError, OSError, ValueError) as exc:
        print(f"学习通作业：{exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
