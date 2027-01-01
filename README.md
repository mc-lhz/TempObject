# XMYZStudentVue 本地 Mock 走查

> 目标站点：https://xmyz.xmedu.cn/m.html
> 参考实现：https://mc-lhz.github.io/XMYZStudentVue/
> 业务源码零改动，通过外部注入实现离线本地走查与功能探测。

## 入口

- `m.html`：默认入口（教师角色）
- `m-teacher.html`：教师角色锁定
- `m-parent.html`：家长角色锁定
- 角色切换：`?role=teacher|parent|student`、`localStorage.__xmyzDevRole` 或 `window.__devMock.setRole()`

## 本地运行

```bash
python3.11 -m http.server 8099
# 打开 http://localhost:8099/m.html
```

## 文件

- `__dev-auth.js`：XHR/fetch 拦截、角色态、完整功能菜单树与消息数据 mock
- `static/`：站点静态镜像与异步 chunk
- `m.html.bak`：目标站原件备份
- `screenshot-*.png`：学生、教师、家长首页与功能菜单走查截图
