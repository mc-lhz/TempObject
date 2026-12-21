import json, importlib.util, datetime, sys

spec = importlib.util.spec_from_file_location('rm', 'repo_monitor.py')
rm = importlib.util.module_from_spec(spec); spec.loader.exec_module(rm)

snap = json.load(open('snapshot.json', encoding='utf-8'))['repos']
ungh = {r['name']: r for r in json.load(open('/tmp/ungh.json', encoding='utf-8'))['repos']}

merged = []
for k, v in snap.items():
    r = dict(v)
    if r['platform'] == 'github':
        u = ungh.get(r['full_name'].split('/')[1])
        if u:
            r['stars'] = u['stars']; r['forks'] = u['forks']
            r['created_at'] = u['createdAt']
            r['pushed_at'] = u['pushedAt'] or r['pushed_at']
    merged.append(r)

# 12-07 已校正的语言分布 + 本周 5 个新仓（网页档均未检测到语言 → 其他）
LANG = {"其他": 25, "Python": 19, "JavaScript": 11, "HTML": 3, "TypeScript": 2,
        "Vue": 1, "Jupyter Notebook": 1, "C": 1, "Java": 1}

plt = rm._setup_plot_font()
C = ["#2F80ED", "#27AE60", "#F2994A", "#EB5757", "#56CCF2",
     "#9B51E0", "#6FCF97", "#F2C94C", "#828282"]
fig, axes = plt.subplots(2, 2, figsize=(12.8, 7.2), dpi=150, constrained_layout=True)

# A 语言分布（聚合，标注推定）
ax = axes[0][0]
items = sorted(LANG.items(), key=lambda x: -x[1])
lv = [v for _, v in items]; ln = [k for k, _ in items]
ly = list(range(len(items)))[::-1]
ax.barh(ly, lv, color=C[:len(items)])
ax.set_yticks(ly); ax.set_yticklabels(ln, fontsize=10)
ax.set_xlabel("仓库数", fontsize=9)
for yy, vv in zip(ly, lv):
    ax.text(vv + max(lv) * 0.02, yy, str(vv), va="center", fontsize=10)
ax.set_xlim(0, max(lv) * 1.18)
ax.set_title("语言分布（按仓库数）", fontsize=12, fontweight="bold")
ax.text(0.98, 0.02, "※ 本轮网页档未取到 language，按 12-07 校正分布 + 5 个新仓推定",
        ha="right", va="bottom", fontsize=7, color="#6b7280", transform=ax.transAxes)

# B 近 14 天活跃
ax = axes[0][1]
now = datetime.datetime.now(datetime.timezone.utc)
act = []
for r in merged:
    pa = r.get('pushed_at')
    if not pa: continue
    try:
        dt = datetime.datetime.fromisoformat(pa.replace('Z', '+00:00'))
    except ValueError:
        continue
    days = (now - dt).total_seconds() / 86400
    if 0 <= days <= 14:
        act.append((r['full_name'], days))
act.sort(key=lambda x: x[1])
names = [rm.fmt_short(n, 18) for n, _ in act[:8]][::-1]
vals = [round(d, 2) for _, d in act[:8]][::-1]
y = list(range(len(names)))
ax.barh(y, vals, color="#2F80ED")
ax.set_yticks(y); ax.set_yticklabels(names, fontsize=9)
ax.set_xlabel("距今天数（0=最近推送）", fontsize=9)
ax.set_title("近 14 天活跃仓库 Top", fontsize=12, fontweight="bold")

# C Star Top
ax = axes[1][0]
star = [r for r in sorted(merged, key=lambda r: -(r.get('stars') or 0))[:5] if r.get('stars')]
names = [rm.fmt_short(r['full_name'], 20) for r in star][::-1]
vals = [r.get('stars') or 0 for r in star][::-1]
y = list(range(len(names)))
ax.barh(y, vals, color="#27AE60")
ax.set_yticks(y); ax.set_yticklabels(names, fontsize=9)
ax.set_xlabel("Star 数", fontsize=9)
ax.set_title("Star Top（两平台合并）", fontsize=12, fontweight="bold")

# D 概览
ax = axes[1][1]; ax.axis('off')
g = sum(1 for r in merged if r.get('platform') == 'github'); gi = len(merged) - g
txt = ("总仓库：%d 个\n· GitHub（mc-lhz）：%d\n· Gitee（mc_lhz）：%d\n"
       "总Star：%d  总Fork：%d\n本次变化：8 项（审校后 5 新增 + 3 推送）\n"
       "本周提交：24 次（GitHub 23 / Gitee 1）\n主要语言：其他、Python、JavaScript"
       % (len(merged), g, gi,
          sum(r.get('stars') or 0 for r in merged),
          sum(r.get('forks') or 0 for r in merged)))
ax.text(0.06, 0.95, txt, va='top', ha='left', fontsize=13, linespacing=1.8)
ax.set_title("概览", fontsize=12, fontweight='bold')

fig.suptitle("mc-lhz（GitHub）× mc_lhz（Gitee）· 仓库贡献概览 · 2026-12-14", fontsize=15, fontweight="bold")
fig.savefig('chart_overview_20261214.png', format='png'); plt.close(fig)
print('overview ok')

NEW = [
    dict(full_name='github/mc-lhz/StudentMain', platform='github', _change_type='新增仓库 · 16 次提交 +3,547/−80',
         _commit='25e27f9 Phase4：反编译定位 0xC0000005 空指针',
         _diff=None, _detail='目标 StudentMain.exe v2.7.0.13488（e-Learning Class V6.0）；四阶段：控制面/媒体面原型 → 注册表重定向 → 协议对齐 → 原版登录框'),
    dict(full_name='github/mc-lhz/LanClt', platform='github', _change_type='新增仓库 · 37 文件 +2,596/−0',
         _commit='2e77e56 LanStar Passive Module v7.0.0.1 复原',
         _diff=None, _detail='13 个依赖 DLL 重写为可用实现；破 0xC000007B / 0xC0000139 / RegOpen failed 三关；原版面板可弹出'),
    dict(full_name='github/mc-lhz/WpsHelper', platform='github', _change_type='新增仓库 · 31 文件 +4,925/−0',
         _commit='651b8d4 仅源码与文档（不含二进制）',
         _diff=None, _detail='HiteWPSHelper V8.3.3 静态分析 → HiteWhiteBoard.exe 独立白板（.NET 4.0/x86，6 模块）'),
    dict(full_name='github/mc-lhz/XMYZStudentVue', platform='github', _change_type='推送更新 · 2 次提交 +638/−621',
         _commit='14de7bc docs: 记录 voice 组件族 CSS 丢失与修复验证',
         _diff=None, _detail='补回两个共享作用域 CSS；修 302 处被 beautify 吞掉的 at-rule 左括号；产物 CSS 1,166,846 字节，CSSOM 6,617 条'),
    dict(full_name='github/mc-lhz/XMYZStudent', platform='github', _change_type='推送更新 · gh-pages · 72 文件 +528/−528',
         _commit='cd0a20f 补 528 处 at-rule 缺 { 声明',
         _diff=None, _detail='全站 76 个 CSS 的 PostCSS 解析错误 3 → 0，与 XMYZStudentVue 的修复同一标准'),
    dict(full_name='gitee/mc_lhz/TempFileTransfer', platform='gitee', _change_type='推送更新 · 1 文件 +3,721',
         _commit='e78f856 提交说明仅「3」',
         _diff=None, _detail='chroma-studio.html：3,722 行单文件黑白照片上色，7 步流水线，可纯本地启发式运行'),
    dict(full_name='github/mc-lhz/XMYZ', platform='github', _change_type='新增仓库 · 2 次提交 · 36 文件 +667/−136',
         _commit='3075c07 2026.12.9社团课成果',
         _diff=None, _detail='Minecraft Java 版世界存档：level.dat / region / playerdata / advancements'),
    dict(full_name='github/mc-lhz/LocalExam', platform='github', _change_type='新增仓库 · 空仓 0 提交',
         _commit='',
         _diff=None, _detail='12-12 创建，默认分支 main，无 README 与描述，用途未知（不作推测）'),
]
rm.make_repo_card(NEW, 'chart_repo_20261214.png')
print('card ok')
