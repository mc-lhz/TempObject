#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""近 7 日 10 个仓库的变更流程图：逐个基于 diff 设计 spec 并渲染 PNG（一次性产物）。"""
import json
import os
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)
import flow_chart as fc

SPECS = [
    {"name": "TempFileTransfer", "title": "自动化记录测试：Gitee 推送触发发布（mc_lhz/TempFileTransfer）",
     "nodes": [
        {"id": "s", "label": "开始：Gitee 推送提交\nTempFileTransfer（a514800 · LHZ）", "shape": "ellipse"},
        {"id": "cron", "label": "每日 04:00 定时任务触发", "shape": "box"},
        {"id": "mon", "label": "监控脚本拉取 GitHub/Gitee 变化", "shape": "box"},
        {"id": "dedupe", "label": "基线对比 + 发布历史去重", "shape": "box"},
        {"id": "br", "label": "有新的未发布变化？", "shape": "diamond"},
        {"id": "no", "label": "否 → 仅汇总不发布", "shape": "note"},
        {"id": "diff", "label": "抓取提交信息 + 代码 diff（3 文件 +8/−1）", "shape": "box"},
        {"id": "ai", "label": "AI 通读 diff → 生成代码变更分析", "shape": "box"},
        {"id": "login", "label": "登录 591iq 发布写实记录", "shape": "box"},
        {"id": "end", "label": "完成：自动化记录测试成功", "shape": "ellipse"}],
     "edges": [("s", "cron", "提交含测试说明"), ("cron", "mon"), ("mon", "dedupe"),
               ("dedupe", "br"), ("br", "no", "否"), ("br", "diff", "是"),
               ("diff", "ai"), ("ai", "login"), ("login", "end")],
     "note": "SpeedUp-反向代理Worker技术报告.md 新增「自动化记录测试（2026-10-04）」章节；另两个 xlsx 为二进制差异。"},

    {"name": "AIAgent", "title": "新增 DeepSeek OpenAI 兼容反向代理与多 AI 后端客户端（mc-lhz/AIAgent）",
     "nodes": [
        {"id": "s", "label": "开始：多 AI 后端架构设计", "shape": "ellipse"},
        {"id": "cli", "label": "新增 CLI 客户端\nClaudeCodeClient / ClawCodeClient（各 +175/+173 行）", "shape": "box"},
        {"id": "ds", "label": "DeepseekChatClient\ndeepseekReverseProxy（+217）", "shape": "box"},
        {"id": "proto", "label": "ChatProtocol：DSML/XML\n工具调用解析（+141/−41）", "shape": "box"},
        {"id": "sse", "label": "OpenAI 兼容层：流式 SSE 输出", "shape": "box"},
        {"id": "main", "label": "main.py 统一入口集成（+142/−47）", "shape": "box"},
        {"id": "t", "label": "测试：testChat / test_threading", "shape": "box"},
        {"id": "end", "label": "完成：10 文件 +1252/−99", "shape": "ellipse"}],
     "edges": [("s", "cli"), ("cli", "proto"), ("ds", "proto"), ("proto", "sse"),
               ("sse", "main"), ("main", "t"), ("t", "end")],
     "note": "feat(2515a11)：OpenAI 兼容反向代理、DSML/XML 工具调用解析、流式 SSE，修复工具调用。"},

    {"name": "WorldExecuteMeDSH", "title": "添加启动脚本与歌词资源（mc-lhz/WorldExecuteMeDSH）",
     "nodes": [
        {"id": "s", "label": "开始：准备渲染资源", "shape": "ellipse"},
        {"id": "lrc", "label": "新增 input/lyrics.lrc 歌词\n（+102 行 world.execute(me) 歌词）", "shape": "box"},
        {"id": "gi", "label": ".gitignore 放开版权受限文件\n（song.mp3 / lyrics.lrc / timeline）", "shape": "box"},
        {"id": "run", "label": "运行启动脚本", "shape": "box"},
        {"id": "tl", "label": "生成 word_timeline 时间轴", "shape": "box"},
        {"id": "film", "label": "渲染 execute(me) 视频（4 文件 +27142/−27140）", "shape": "box"},
        {"id": "end", "label": "完成", "shape": "ellipse"}],
     "edges": [("s", "lrc"), ("s", "gi"), ("lrc", "run"), ("gi", "run"),
               ("run", "tl"), ("tl", "film"), ("film", "end")],
     "note": "提交 99a1cbe：启动脚本 + 歌词资源；体积大因歌词/时间轴文本整体替换。"},

    {"name": "2026_129", "title": "清理误入库锁文件与文档转换（mc_lhz/2026_129）",
     "nodes": [
        {"id": "s", "label": "开始：发现 .~lock.docx 锁文件误入库", "shape": "ellipse"},
        {"id": "gi", "label": ".gitignore 加入 LibreOffice 锁文件规则（+4/−1）", "shape": "box"},
        {"id": "rm", "label": "移除误入库的锁文件", "shape": "box"},
        {"id": "md", "label": "剧本 markdown 更新（交回初稿）", "shape": "box"},
        {"id": "conv", "label": "脚本/md2docx.py 转换 → 文档 docx", "shape": "box"},
        {"id": "end", "label": "完成：5 文件 +1417/−1105", "shape": "ellipse"}],
     "edges": [("s", "gi"), ("gi", "rm"), ("rm", "md"), ("md", "conv"), ("conv", "end")],
     "note": "chore(fa66a98)：移除误入库的 LibreOffice 锁文件并加入忽略规则。"},

    {"name": "mc-lhz.github.io", "title": "博客文章图片更新与 CI 编码修复（mc-lhz/mc-lhz.github.io）",
     "nodes": [
        {"id": "s", "label": "开始：更新 2026-10-02-new.md 文章", "shape": "ellipse"},
        {"id": "img", "label": "替换 QQ 相册图片链接（+1/−1）", "shape": "box"},
        {"id": "ci", "label": "cicd.cmd 增加 chcp 65001\n（中文提交信息 UTF-8 兼容）", "shape": "box"},
        {"id": "git", "label": "git add / commit / push", "shape": "box"},
        {"id": "end", "label": "完成：2 文件 +2/−1", "shape": "ellipse"}],
     "edges": [("s", "img"), ("s", "ci"), ("img", "git"), ("ci", "git"), ("git", "end")],
     "note": "docs(dfa20e5)：修改文章内容，顺带修复 CI 在中文编码下的提交问题。"},

    {"name": "591iqAutomatic", "title": "修复 argparse % 转义与文档体系重构（mc-lhz/591iqAutomatic）",
     "nodes": [
        {"id": "s", "label": "开始：VisionLogin --state 的 help 含 %TEMP%", "shape": "ellipse"},
        {"id": "bug", "label": "argparse 把 % 当格式符 → ValueError", "shape": "diamond"},
        {"id": "fix", "label": "修复：SCRATCH 常量预格式化 + replace（VisionLogin.py +5/−1）", "shape": "box"},
        {"id": "doc", "label": "README/AGENTS/SKILL.md 重构（+89/−67 等）", "shape": "box"},
        {"id": "form", "label": "新增 reference/frontend.md + recordForms.json（22 类记录查表）", "shape": "box"},
        {"id": "test", "label": "回归：TestApiReadOnly 41 项 + TestRecordRead 13 项", "shape": "box"},
        {"id": "end", "label": "完成：7 文件 +3088/−83", "shape": "ellipse"}],
     "edges": [("s", "bug"), ("bug", "fix"), ("fix", "doc"), ("doc", "form"), ("form", "test"), ("test", "end")],
     "note": "fix(27076c3)：% 转义修复 + 表单查表体系（未知槽位查询优先级链重排为 5 级）。"},

    {"name": "aitest-using-xmyzstudent", "title": "任务 2：票据业务本地实现规范（mc_lhz/aitest-using-xmyzstudent）",
     "nodes": [
        {"id": "s", "label": "开始：任务 2 票据业务本地实现", "shape": "ellipse"},
        {"id": "port", "label": "端口规则：用户提供优先，否则随机可用端口", "shape": "box"},
        {"id": "route", "label": "路由规范与源站同构", "shape": "box"},
        {"id": "data", "label": "抓取线上四次历史活动 JSON → tally.json", "shape": "box"},
        {"id": "auth", "label": "初始数据抓取无需认证（401 自行分析）", "shape": "box"},
        {"id": "front", "label": "收尾：前端代码治理", "shape": "box"},
        {"id": "end", "label": "完成：README +142/−4", "shape": "ellipse"}],
     "edges": [("s", "port"), ("port", "route"), ("route", "data"), ("data", "auth"),
               ("auth", "front"), ("front", "end")],
     "note": "add task 2 (eb8643b)：ticket business local implementation spec。"},

    {"name": "xysu2026", "title": "秘书处面试材料准备（mc_lhz/xysu2026）",
     "nodes": [
        {"id": "s", "label": "开始：准备面试材料", "shape": "ellipse"},
        {"id": "ans", "label": "新增「面试 Top5 参考答案」md（+81 行）", "shape": "box"},
        {"id": "mail", "label": "Email.docx（二进制新增）", "shape": "box"},
        {"id": "line", "label": "提炼答题共同主线（5 条）", "shape": "box"},
        {"id": "end", "label": "完成：2 文件 +246/−1", "shape": "ellipse"}],
     "edges": [("s", "ans"), ("s", "mail"), ("ans", "line"), ("line", "end")],
     "note": "update Email (10c50c4)：秘书处面试参考答案与简历邮件附件。"},

    {"name": "RemoteConnecter", "title": "控制键区显示/隐藏与新按键（mc-lhz/RemoteConnecter）",
     "nodes": [
        {"id": "s", "label": "开始：单击状态文字", "shape": "ellipse"},
        {"id": "toggle", "label": "切换 #control-keys 显示/隐藏\n（term.js +14 行）", "shape": "box"},
        {"id": "pref", "label": "localStorage 保存偏好（showControlKeys）", "shape": "box"},
        {"id": "fit", "label": "刷新终端尺寸 fit.fit() + sendResize()", "shape": "box"},
        {"id": "keys", "label": "新增 ESC / Tab / Enter 控制键\n（term.html +19/−12）", "shape": "box"},
        {"id": "css", "label": "term.css：.hidden 规则（+1）", "shape": "box"},
        {"id": "end", "label": "完成：3 文件 +34/−12", "shape": "ellipse"}],
     "edges": [("s", "toggle"), ("toggle", "pref"), ("pref", "fit"), ("keys", "css"),
               ("keys", "toggle"), ("toggle", "end")],
     "note": "chore(cc2e487)：补齐打包脚本删除与 sample 插件蓝图文件；控制键区交互增强。"},

    {"name": "XMYZStudentTally", "title": "本地投票数据同步（mc-lhz/XMYZStudentTally）",
     "nodes": [
        {"id": "s", "label": "开始：同步本地文件夹内容", "shape": "ellipse"},
        {"id": "tally", "label": "tally.json 更新投票数据\n（+237/−7：voteCount/records/nextRecordId）", "shape": "box"},
        {"id": "data", "label": "数据核对：候选票数与记录明细", "shape": "diamond"},
        {"id": "py", "label": "新增 班级座号姓名.py（按姓名+班级映射）", "shape": "box"},
        {"id": "end", "label": "完成：4 文件 +395/−8", "shape": "ellipse"}],
     "edges": [("s", "tally"), ("tally", "data"), ("data", "py"), ("py", "end")],
     "note": "hy3(54956cf)：同步本地 tally.json 修改与班级座号姓名.py。"},
]


def main():
    flows = []
    for i, sp in enumerate(SPECS, 1):
        spec = {"title": sp["title"], "rankdir": "TB",
                "nodes": sp["nodes"],
                "edges": [{"from": a, "to": b, "label": c if len(e) > 2 else ""}
                          for e in sp["edges"] for a, b, c in (e if len(e) > 2 else (e[0], e[1], ""),)],
                "note": sp.get("note", "")}
        spec_path = os.path.join(BASE, "flow_spec_7d_%d.json" % i)
        png = os.path.join(BASE, "flow_7d_%d_%s.png" % (i, sp["name"]))
        with open(spec_path, "w", encoding="utf-8") as f:
            json.dump(spec, f, ensure_ascii=False, indent=1)
        if fc.render(fc.build_dot(spec), png):
            flows.append(png)
            print("OK %02d %s -> %s" % (i, sp["name"], png))
        else:
            print("FAIL %02d %s" % (i, sp["name"]))
    return 0 if len(flows) == len(SPECS) else 1


if __name__ == "__main__":
    sys.exit(main())
