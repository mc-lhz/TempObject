# dxznjy-mock — dxznjy 管理后台本地 mock 走查

仿照 XMYZStudentVue 的本地走查方案，为 `https://manage.dxznjy.com/`（Vue-element-admin 架构）提供无后端 mock 注入，用于本地页面走查与截图验证。所有数据均为本地伪造（fake JWT / fake 账号），不包含任何真实凭证。

## 文件

- `__dev-auth.js` — mock 注入脚本：fake JWT（cookie `Admin-Token`）、roleTag/sysUserInfo 写入、`/znyy/` 接口 mock（登录信息/角色标签/余额/菜单树/公告/渠道列表等）、asyncRouterMap 幂等补齐
- `walkthrough.py` — 单页（我的桌面）走查运行器
- `pages_walkthrough.py` — 多页面 hash 直达走查运行器（6 个路由逐页截图）
- `walkthrough.png` / `pages/*.png` — 走查截图

## 用法

```bash
python3 pages_walkthrough.py
```

需本地安装 Playwright（chromium）。运行器在页面加载前通过 `add_init_script` 注入 `__dev-auth.js`，并用 `add_cookies` 预置 token，`route.fulfill` 拦截 `/znyy/` 接口返回 mock 数据。
