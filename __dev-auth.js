/* eslint-disable */
/**
 * 鼎校教育管理后台(manage.dxznjy.com) 本地走查用的登录态 + 接口 mock 注入脚本。
 * 仿照 mc-lhz/XMYZStudentVue 的 __dev-auth.js —— 不修改线上任何业务源码，纯外部注入。
 *
 * ============ 目标站点关键结论（来自 app.768383e7.js 逆向） ============
 * 1. token 存在 cookie「Admin-Token」（js-cookie），不是 localStorage；
 *    另有 localStorage「Admin-Auth-Session-Version」做跨标签登录态变更检测，
 *    setToken 时会同步刷新该值，故注入时必须两个一起写，否则页面频繁 reload。
 * 2. API 网关 = https://gateway.dxznjy.com；axios 响应包裹：{ code:20000, data, message }，
 *    code 20000 为成功，4401 未登录 / 4403 无权限 / 4433 会话超时。
 * 3. 路由守卫 beforeEach：dispatch("GetUserInfo") -> GET /znyy/sys/user/info，
 *    取 data.menus（字段 pval/pname/ptype/children），按 pval 匹配静态路由 meta.perm；
 *    menus 为空 -> 弹"您还没有操作权限"并跳 /401。故 mock 必须返回非空菜单。
 * 4. GetUserInfo 还会写 localStorage: set_roles / sysUserRoles / sysUserInfo /
 *    loginMerchantCode；GenerateRoutes 再调 GET /znyy/bSysConfig/getLoginRoleTag 取 roleTag，
 *    并写 roleTag / zxUserInfo / asyncRouterMap-znyy / aggregationModule。
 *
 * ============ 本脚本做四件事 ============
 *   1. 写入本地会话（cookie Admin-Token + 全套 localStorage 用户态），使守卫放行；
 *   2. 拦截 4401/4403/4433 引发的"登录已过期/无权限"弹窗与跳转，避免遮挡走查；
 *   3. 拦截 gateway.dxznjy.com 的 XHR/fetch，返回带业务码 20000 的 mock 数据；
 *      /znyy/sys/user/info 返回可渲染的菜单树，其余接口返回结构合理的空数据；
 *   4. 给 mock 响应加"缺失字段兜底"代理，页面取到不存在的字段时返回空数组哨兵，
 *      避免字段名对不上导致渲染期白屏。真实后端数据不受影响。
 *
 * ============ 使用方式 ============
 *   A. 本地服务注入（推荐）：把本文件放到站点根目录，在 index.html 的
 *      <head> 里、app.js 之前加一行 <script src="./__dev-auth.js"></script>
 *   B. 浏览器控制台：粘贴本文件内容回车，会自动刷新生效
 *
 * ============ 运行时开关（控制台）============
 *   __dxDevAuth.status()    查看当前状态
 *   __dxDevAuth.off()       清除注入并刷新，恢复未登录
 *   __dxDevAuth.mock(false) 关闭接口 mock 并刷新（改打真实网关）
 *
 * ============ URL 参数 ============
 *   ?devauth=0 本次不注入   ?mock=0 本次不 mock 接口
 */
(function () {
  "use strict";

  if (window.__dxDevAuth && window.__dxDevAuth.__installed) return;

  var COOKIE_TOKEN = "Admin-Token";
  var COOKIE_ZX = "zx-Token";
  var LS = {
    sessionVersion: "Admin-Auth-Session-Version",
    roles: "set_roles",
    sysUserRoles: "sysUserRoles",
    sysUserInfo: "sysUserInfo",
    merchantCode: "loginMerchantCode",
    roleTag: "roleTag",
    zxUserInfo: "zxUserInfo",
    firstLoginTag: "firstLoginTag",
  };
  var FLAG = "__dxDevAuthEnabled";
  var MOCK_FLAG = "__dxDevAuthMock";
  var API_HOST = "gateway.dxznjy.com";
  var SUCC = 20000;

  var FAKE_TOKEN = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIxMDAwMDAiLCJ1c2VySWQiOjEwMDAwMCwidXNlcm5hbWUiOiJkZXZhZG1pbiIsInJvbGVUYWciOiJhZG1pbiIsImlhdCI6MTc5NzM1MDc0NCwiZXhwIjoxOTAwMDAwMDAwfQ.eyJzaWciOiJkZXZsb2NhbCJ9x";
  var FAKE_USER = {
    id: 100000,
    username: "devadmin",
    nick: "mc_lhz",
    realname: "本地走查账号",
    merchantCode: "DEVLOCAL001",
    avatar: "",
    introduction: "本地走查 mock 账号，非真实数据",
    roles: [{ val: "admin", name: "超级管理员" }],
    sysUserRoles: [{ userId: 100000, roleTag: "admin", name: "超级管理员" }],
  };
  var FAKE_ROLE_TAG = "admin";

  // ---------- 菜单树：pval 必须匹配静态路由 meta.perm 才能生成路由 ----------
  // 结构：{ pval, pname, path, ptype, children }  ptype 1=菜单 2=按钮
  // 关键：GetUserInfo action 里会执行 e.path.includes(t.fileName)，菜单项必须带 path 字符串，
  // 否则抛 TypeError -> GetUserInfo reject -> 守卫 FedLogOut -> 登出死循环 + 白屏。
  function menu(pval, pname, children) {
    var path = "/" + String(pval).replace(/^m:/, "").replace(/:/g, "/");
    return { pval: pval, pname: pname, path: path, ptype: 1, children: children || [] };
  }
  // 注意：静态 asyncRouterMap 顶层只有一个聚合路由 /znyyManagement（perm m:znyyManagement），
  // m() 只对顶层建 perm 映射，子路由通过递归 children 匹配。故顶层必须是 m:znyyManagement，
  // 二级 pval 用子路由的真实 perm（如 m:dashboard），否则会被全部过滤只剩 "*" 兜底。
  var MENUS = [
    menu("m:znyyManagement", "渠道管理", [
      menu("m:dashboard", "我的桌面", [menu("m:dashboard:dashboard", "我的桌面")]),
      menu("m:student", "学员管理", [menu("m:student:studentList", "学员列表")]),
      menu("m:merchant", "商户管理", [menu("m:merchant:agentList", "代理商列表")]),
      menu("m:areas", "区域管理", [menu("m:areas:areasDealerList", "经销商列表")]),
      menu("m:contractManagement", "合同管理"),
      menu("m:finance", "财务管理", [menu("m:fin:merchantFlowList", "商户流水")]),
      menu("m:channel", "渠道管理"),
      menu("m:brandIncentive", "品牌激励"),
      menu("m:historyVersion", "历史版本", [
        menu("m:merchant:divisionList", "事业部列表"),
        menu("m:merchant:cityCenterList", "城市中心列表"),
        menu("m:merchant:branchOfficeList", "分部列表"),
        menu("m:merchant:agentList", "代理商列表"),
        menu("m:merchant:areaAgent", "区域代理列表"),
        menu("m:merchant:dealerList", "经销商列表"),
      ]),
      menu("m:businessLocationManagement", "业务开展地管理"),
    ]),
  ];

  // 通用 mock 数据：按接口路径关键字返回结构合理的空数据
  function dataFor(url) {
    var u = String(url || "").toLowerCase();
    // 用户信息（守卫核心）
    if (u.indexOf("/sys/user/info") !== -1) {
      return {
        menus: MENUS,
        roles: FAKE_USER.roles,
        perms: [],
        nick: FAKE_USER.nick,
        username: FAKE_USER.username,
        realname: FAKE_USER.realname,
        merchantCode: FAKE_USER.merchantCode,
        avatar: "",
        introduction: FAKE_USER.introduction,
      };
    }
    // 角色标签
    if (u.indexOf("getloginroletag") !== -1 || u.indexOf("roleTag".toLowerCase()) !== -1) {
      return { roleTag: FAKE_ROLE_TAG };
    }
    // 当前管理员
    if (u.indexOf("currentadmin") !== -1 || u.indexOf("getjlbinfo") !== -1) {
      return { id: 100000, realname: FAKE_USER.realname, roleTag: FAKE_ROLE_TAG, schoolType: 1, needRenew: false };
    }
    // 账户余额：处理器读 t.data.data.money / roleTag / operationsFreeSchoolNum（三层嵌套）
    if (u.indexOf("checkaccountbalance") !== -1) {
      return { data: { money: 0, roleTag: FAKE_ROLE_TAG, operationsFreeSchoolNum: 0 } };
    }
    // 首页"我的桌面"总览：读 schoolCount/dealerCount/agentCount/num/remark/itAboutToExpire
    if (u.indexOf("/home/main/data") !== -1) {
      return {
        schoolCount: 0, dealerCount: 0, agentCount: 0, num: 0,
        remark: "", itAboutToExpire: false, vipMember: false,
      };
    }
    // 招商/招生/班级流水量图表：读 t.data.data.{data,dates,chartDtos}
    if (u.indexOf("elasticsearch") !== -1) {
      var chart = {
        data: [],
        dates: ["12-01", "12-02", "12-03", "12-04", "12-05", "12-06", "12-07"],
        chartDtos: [
          { name: "招商数据", data: [0, 0, 0, 0, 0, 0, 0] },
          { name: "招生数据", data: [0, 0, 0, 0, 0, 0, 0] },
        ],
        money: 0, total: 0, count: 0,
      };
      return chart;
    }
    // 通知/公告：读 n.data.notice.length / .map，notice 必须是数组
    if (u.indexOf("merchantnotice") !== -1 || u.indexOf("getallnotice") !== -1) {
      return { notice: [], records: [], total: 0, size: 10, current: 1, pages: 0, list: [] };
    }
    if (u.indexOf("getnoticenum") !== -1 || u.indexOf("contracts/number") !== -1) {
      return { num: 0, count: 0, number: 0 };
    }
    // 渠道管理方列表：t.data.data=行数组（body.data.data），分页字段在 body.data 顶层
    if (u.indexOf("channelmanager/getlist") !== -1) {
      return {
        data: [
          {
            id: 100001,
            name: "dx_walkthrough_001",
            realname: "走查账号甲",
            clubNameList: [{ merchantName: "鼎校甄选" }],
            regions: ["华东/上海"],
            isEnable: 1,
            createTime: "2025-12-16 10:00:00",
          },
          {
            id: 100002,
            name: "dx_walkthrough_002",
            realname: "走查账号乙",
            clubNameList: [{ merchantName: "鼎星星" }],
            regions: ["华北/北京"],
            isEnable: 1,
            createTime: "2025-12-16 11:00:00",
          },
        ],
        total: 2, size: 10, current: 1, pages: 1, totalItems: 2, totalPage: 1,
      };
    }
    // 渠道下拉 / 自定义列：data 必须是数组；自定义列的 value 是 JSON 字符串
    if (u.indexOf("getchannellist") !== -1) {
      return [];
    }
    if (u.indexOf("custom/column/get") !== -1) {
      return {
        value: JSON.stringify([
          { label: "编号", prop: "id" },
          { label: "登录账号", prop: "name" },
          { label: "姓名", prop: "realname" },
          { label: "状态", prop: "isEnable" },
          { label: "操作", prop: "operate" },
        ]),
      };
    }
    // OSS STS 凭证
    if (u.indexOf("/sts") !== -1) {
      return { accessKeyId: "", accessKeySecret: "", securityToken: "", bucket: "", endpoint: "", region: "", objectKey: "" };
    }
    // 权限类
    if (u.indexOf("permission") !== -1) return [];
    // 配置/字典类：返回空对象
    if (/\/(config|dict|select|option)/.test(u)) return {};
    // 分页列表类：返回标准分页结构，避免 list/total 取值崩溃
    if (/\/(list|page|records|query|search|history|flow|detail)/.test(u)) {
      return { records: [], total: 0, size: 20, current: 1, pages: 0, list: [], data: [] };
    }
    // 默认空数组：既能 .filter/.length，也能被当列表遍历
    return [];
  }

  function wrap(url) {
    // 站点响应拦截器的成功判定：data.succ || data.success || status===1 || (acceptCode20000 && code===20000)
    // 单纯 code:20000 不够（除非请求显式带 acceptCode20000），必须带 succ:true 标志。
    return { succ: true, code: SUCC, status: 1, message: "ok (dev mock)", data: dataFor(url) };
  }

  var qs = new URLSearchParams(location.search);
  if (qs.get("devauth") === "0") localStorage.setItem(FLAG, "0");
  else if (qs.get("devauth") === "1") localStorage.setItem(FLAG, "1");
  if (qs.get("mock") === "0") localStorage.setItem(MOCK_FLAG, "0");
  if (qs.get("mock") === "1") localStorage.setItem(MOCK_FLAG, "1");

  var enabled = localStorage.getItem(FLAG) !== "0";
  var mockEnabled = localStorage.getItem(MOCK_FLAG) !== "0";

  // ---------- cookie 读写 ----------
  function setCookie(name, value) {
    document.cookie = name + "=" + encodeURIComponent(value) + "; path=/; SameSite=Lax";
  }
  function getCookie(name) {
    var m = document.cookie.match(new RegExp("(?:^|; )" + name + "=([^;]*)"));
    return m ? decodeURIComponent(m[1]) : null;
  }
  function delCookie(name) {
    document.cookie = name + "=; path=/; max-age=0; SameSite=Lax";
  }

  // ---------- 1. 写入本地会话 ----------
  var FIXED_VERSION = "dev-fixed-session-version";
  function writeSession() {
    var version = FIXED_VERSION;
    setCookie(COOKIE_TOKEN, FAKE_TOKEN);
    setCookie(COOKIE_ZX, FAKE_TOKEN);
    // 关键：会话版本必须与 token 同步，否则跨标签检测触发无限 reload
    localStorage.setItem(LS.sessionVersion, version);
    localStorage.setItem(LS.roles, JSON.stringify(FAKE_USER.roles));
    localStorage.setItem(LS.sysUserRoles, JSON.stringify(FAKE_USER.sysUserRoles));
    localStorage.setItem(LS.sysUserInfo, JSON.stringify(FAKE_USER));
    localStorage.setItem(LS.merchantCode, FAKE_USER.merchantCode);
    localStorage.setItem(LS.roleTag, FAKE_ROLE_TAG);
    localStorage.setItem(LS.zxUserInfo, JSON.stringify({
      username: FAKE_USER.username,
      roleTag: FAKE_ROLE_TAG,
      realname: FAKE_USER.realname,
    }));
    localStorage.setItem(LS.firstLoginTag, "1");
    localStorage.setItem(FLAG, "1");
  }
  function clearSession() {
    delCookie(COOKIE_TOKEN);
    delCookie(COOKIE_ZX);
    Object.keys(LS).forEach(function (k) { localStorage.removeItem(LS[k]); });
    localStorage.removeItem("aggregationModule");
    localStorage.removeItem("asyncRouterMap-znyy");
    localStorage.setItem(FLAG, "0");
  }

  // ---------- 2. 屏蔽 401/无权限 引发的弹窗与跳转 ----------
  // 站点对 4401/4433 会 dispatch(FedLogOut) 并弹"登录已过期"。
  // 由于我们 mock 全部返回 20000，正常不会触发；这里额外兜底拦截。
  function blockAuthErrors() {
    window.addEventListener("unhandledrejection", function (e) {
      var r = e.reason;
      var s = r && (r.message || r.code || r);
      if (typeof s === "string" && /4401|4433|登录已过期|未登录/.test(s)) {
        e.stopImmediatePropagation();
        e.preventDefault();
        console.debug("[dx-dev-auth] 已拦截登录态异常:", s);
      }
    }, true);
  }

  // ---------- 3.5 缺失字段兜底代理 ----------
  var MARK = "__dxDevAuthMock";
  var EMPTY = Object.freeze([]);
  var SKIP = {
    then: 1, toJSON: 1, constructor: 1, nodeType: 1, tagName: 1,
    __v_skip: 1, __v_isRef: 1, __v_raw: 1, __v_isReactive: 1, __v_isReadonly: 1,
  };
  var SENTINEL = (function () {
    var base = function () { return EMPTY; };
    return new Proxy(base, {
      get: function (t, k) {
        if (k === Symbol.toPrimitive) return function (hint) { return hint === "number" ? 0 : ""; };
        if (typeof k === "symbol") return k === Symbol.iterator ? EMPTY[Symbol.iterator].bind(EMPTY) : undefined;
        if (SKIP[k]) return undefined;
        if (k === "length") return 0;
        if (k === "toString" || k === "valueOf") return function () { return ""; };
        return SENTINEL_PROXY;
      },
      apply: function () { return EMPTY; },
    });
  })();
  var SENTINEL_PROXY = SENTINEL;
  function permissive(value, cache) {
    if (value === null || typeof value !== "object") return value;
    cache = cache || new WeakMap();
    if (cache.has(value)) return cache.get(value);
    var proxy = new Proxy(value, {
      get: function (t, k, r) {
        if (k === Symbol.toPrimitive) return function (hint) { return hint === "number" ? 0 : ""; };
        if (typeof k === "symbol" || SKIP[k]) return Reflect.get(t, k, r);
        if (k === MARK) return undefined;
        if (k in t) {
          var out = Reflect.get(t, k, r);
          return typeof out === "function" ? out.bind(t) : permissive(out, cache);
        }
        return SENTINEL;
      },
    });
    cache.set(value, proxy);
    return proxy;
  }
  function patchJSONParse() {
    var orig = JSON.parse;
    if (orig.__dxPatched) return;
    var patched = function (text, reviver) {
      var out = orig.call(JSON, text, reviver);
      if (out && typeof out === "object" && out[MARK]) return permissive(out);
      return out;
    };
    patched.__dxPatched = true;
    JSON.parse = patched;
  }

  // ---------- 3. XHR / fetch mock ----------
  function shouldMock(url) {
    if (!mockEnabled || !url) return false;
    var s = String(url);
    // axios 请求多为相对路径（/znyy/...），new URL(相对, location) 的 host 会是页面自身，
    // 因此除了绝对网关地址，还要按路径前缀匹配业务接口。
    if (s.indexOf("/znyy/") !== -1) return true;
    if (s.indexOf("/deliver/") !== -1) return true;
    try {
      var u = new URL(s, location.href);
      return u.hostname === API_HOST;
    } catch (e) { return false; }
  }
  function payload(url) {
    var p = wrap(url);
    p[MARK] = 1;
    return p;
  }
  function define(obj, prop, value) {
    try {
      Object.defineProperty(obj, prop, { configurable: true, get: function () { return value; } });
    } catch (e) {}
  }
  function patchXHR() {
    var OrigOpen = XMLHttpRequest.prototype.open;
    var OrigSend = XMLHttpRequest.prototype.send;
    XMLHttpRequest.prototype.open = function (method, url) {
      this.__dxUrl = url;
      return OrigOpen.apply(this, arguments);
    };
    XMLHttpRequest.prototype.send = function () {
      var self = this;
      if (!shouldMock(self.__dxUrl)) return OrigSend.apply(self, arguments);
      setTimeout(function () {
        var text = JSON.stringify(payload(self.__dxUrl));
        define(self, "readyState", 4);
        define(self, "status", 200);
        define(self, "statusText", "OK");
        define(self, "responseURL", String(self.__dxUrl));
        define(self, "responseText", text);
        define(self, "response", self.responseType === "json" ? JSON.parse(text) : text);
        self.getAllResponseHeaders = function () { return "content-type: application/json\r\n"; };
        self.getResponseHeader = function (n) { return /content-type/i.test(n) ? "application/json" : null; };
        if (typeof self.onreadystatechange === "function") self.onreadystatechange();
        try {
          self.dispatchEvent(new Event("readystatechange"));
          self.dispatchEvent(new Event("load"));
          self.dispatchEvent(new Event("loadend"));
        } catch (e) {}
        if (typeof self.onload === "function") self.onload();
        if (typeof self.onloadend === "function") self.onloadend();
      }, 15);
    };
  }
  function patchFetch() {
    if (typeof window.fetch !== "function") return;
    var orig = window.fetch.bind(window);
    window.fetch = function (input, init) {
      var url = typeof input === "string" ? input : input && input.url;
      if (!shouldMock(url)) return orig(input, init);
      var p = payload(url);
      var text = JSON.stringify(p, function (k, v) { return k === MARK ? undefined : v; });
      var resp = new Response(text, { status: 200, headers: { "Content-Type": "application/json" } });
      return Promise.resolve(resp);
    };
  }

  // ---------- 2.5 cookie 防御 ----------
  // 站点的 FedLogOut/removeToken 会删除 Admin-Token 并改写 Admin-Auth-Session-Version，
  // 跨标签检测 f() 发现变化后 reload，形成死循环。
  // 本地走查期间：拦截 cookie 写入，把对这两个 key 的删除/改写请求"改写"成固定值，
  // 从而让 token 与会话版本恒定，守卫不再因登出而重试。
  function guardCookie() {
    var proto = Document.prototype;
    var desc = Object.getOwnPropertyDescriptor(proto, "cookie");
    if (!desc || !desc.set || desc.__dxGuarded) return;
    var origSet = desc.set;
    Object.defineProperty(proto, "cookie", {
      configurable: true,
      get: function () { return desc.get.call(this); },
      set: function (v) {
        var s = String(v);
        if (s.indexOf(COOKIE_TOKEN) === 0 && (s.indexOf("max-age=0") !== -1 || s.indexOf("expires=") !== -1)) {
          v = COOKIE_TOKEN + "=" + encodeURIComponent(FAKE_TOKEN) + "; path=/; SameSite=Lax";
        } else if (s.indexOf(LS.sessionVersion) === 0) {
          v = LS.sessionVersion + "=" + FIXED_VERSION + "; path=/; SameSite=Lax";
        }
        return origSet.call(this, v);
      },
    });
    Object.defineProperty(desc, "__dxGuarded", { value: true, configurable: true });
  }

  // ---------- 4. 主动补齐路由 ----------
  // 站点守卫的 GetUserInfo 流程较复杂（generator 流程控制），mock 响应下偶发走不到
  // GenerateRoutes，导致 addRouters 为空、页面空白。这里在应用挂载后检测并补齐：
  // 从 mock 的 menus 主动 dispatch GenerateRoutes，再由 router.addRoutes 注入并跳首页。
  function bootstrapRoutes() {
    var tries = 0;
    var timer = setInterval(function () {
      tries++;
      var el = document.querySelector("#app");
      var vm = el && el[Object.keys(el).filter(function (k) { return k.indexOf("__vue") === 0; })[0]];
      var store = vm && vm.$store;
      var router = vm && vm.$router;
      if (!store) {
        if (tries > 60) clearInterval(timer);
        return;
      }
      clearInterval(timer);
      if (qs.get("devauth") === "0") return;
      // 守卫已原生走通（路由非空）则完全不干预
      if (store.getters.addRouters && store.getters.addRouters.length > 0) return;
      // store 初始化时若没读到 cookie，token 会是空；主动补写，避免守卫判未登录
      try {
        if (!store.state.user.token) store.commit("SET_TOKEN", FAKE_TOKEN);
        if (!store.state.user.name) store.commit("SET_NAME", FAKE_USER.username);
        if (!store.state.user.nick) store.commit("SET_NICK", FAKE_USER.nick);
      } catch (e) {}
      // 让 GenerateRoutes/addRoutes 幂等：站点守卫每次导航都会 addRoutes，
      // 重复添加导致 vue-router 导航守卫递归（RangeError）。这里只放行第一次。
      try {
        var origDispatch = store.dispatch.bind(store);
        var genDone = false;
        store.dispatch = function (type, payload) {
          if (type === "GenerateRoutes" && genDone) return Promise.resolve();
          if (type === "GenerateRoutes") genDone = true;
          return origDispatch(type, payload);
        };
        if (router) {
          var origAdd = router.addRoutes.bind(router);
          var added = false;
          router.addRoutes = function (routes) { if (added) return; added = true; return origAdd(routes); };
        }
      } catch (e) {}
      if (store.getters.addRouters && store.getters.addRouters.length > 0) return;
      console.debug("[dx-dev-auth] addRouters 为空，主动补齐动态路由…");
      try {
        store.dispatch("GenerateRoutes", { menus: MENUS, sysUserInfo: FAKE_USER })
          .then(function () {
            var routers = store.getters.addRouters || [];
            if (router && routers.length > 0 && !router.options.routes.some(function (r) {
              return r.path === routers[0].path;
            })) {
              router.addRoutes(routers);
            }
            var target = (routers[0] && routers[0].meta && routers[0].meta.redirect) || "/dashboard/dashboard";
            // 不主动改 hash：避免与站点守卫的导航形成递归。若当前在根路径，交给守卫/用户点击。
            console.log("[dx-dev-auth] 动态路由已补齐，目标:", target, "当前:", location.hash);
          })
          .catch(function (e) { console.warn("[dx-dev-auth] 路由补齐失败:", e); });
      } catch (e) {
        console.warn("[dx-dev-auth] 路由补齐异常:", e);
      }
    }, 400);
  }

  // ---------- 安装 ----------
  if (enabled) {
    // guardCookie();  // 暂不启用：hook Document.prototype.cookie 可能破坏 js-cookie 读取
    writeSession();
    blockAuthErrors();
    if (mockEnabled) {
      // patchJSONParse() 的 permissive 代理会让 Vue 深度响应式观察时递归爆栈，
      // 本站 mock 数据结构完整（不依赖缺失字段兜底），故不启用。
      patchXHR();
      patchFetch();
    }
    // 菜单已补全 path 字段，GetUserInfo 不再抛错，站点守卫可原生走通。
    // bootstrapRoutes 仅作为兜底：若 2s 后仍无路由再补。
    setTimeout(bootstrapRoutes, 2000);
  }

  window.__dxDevAuth = {
    __installed: true,
    enabled: enabled,
    mockEnabled: mockEnabled,
    menus: MENUS,
    user: FAKE_USER,
    status: function () {
      console.log("[dx-dev-auth] 会话注入:", enabled ? "开启" : "关闭");
      console.log("[dx-dev-auth] 接口 mock:", mockEnabled ? "开启(返回 20000 空数据)" : "关闭(打真实网关)");
      console.log("[dx-dev-auth] cookie Admin-Token:", getCookie(COOKIE_TOKEN));
      console.log("[dx-dev-auth] roleTag:", localStorage.getItem(LS.roleTag));
      return { enabled: enabled, mockEnabled: mockEnabled };
    },
    on: function () { writeSession(); location.reload(); },
    off: function () { clearSession(); location.reload(); },
    mock: function (flag) { localStorage.setItem(MOCK_FLAG, flag === false ? "0" : "1"); location.reload(); },
  };

  if (enabled) {
    console.log(
      "%c[dx-dev-auth]%c 已注入鼎校后台本地登录态（仅本地走查，非真实账号）。" +
        (mockEnabled ? "接口 mock 已开启。" : "接口 mock 已关闭。") +
        " 输入 __dxDevAuth.off() 可恢复未登录。",
      "color:#fff;background:#2563eb;padding:2px 6px;border-radius:3px", ""
    );
  }

  // 控制台粘贴场景：主 bundle 早已执行完，需要刷新让 store 读到新会话
  if (enabled && document.readyState === "complete" && !window.__dxDevAuthBootstrapped) {
    console.log("[dx-dev-auth] 检测到页面已加载完成，1 秒后自动刷新以应用登录态…");
    setTimeout(function () { location.reload(); }, 1000);
  }
  window.__dxDevAuthBootstrapped = true;
})();
