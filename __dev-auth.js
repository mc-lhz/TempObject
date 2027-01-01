/* eslint-disable */
/**
 * xmyz.xmedu.cn/m.html —— 本地走查用 mock 注入脚本（外部注入，业务源码零改动）
 *
 * 仿照 mc-lhz/XMYZStudentVue 的 __dev-auth.js 走查模式，针对厦门一中移动门户
 * （Vue2 + vue-resource，Spring Security cookie 会话）定制。
 *
 * ── 目标站机制（逆向 app.02c3d62fa9edd1f59bda.js 得到）────────────────────
 *   * baseUrl = "./"，接口全部同源相对路径，形如 `xxx!yyy.action`；
 *   * 请求库 vue-resource（this.$http），带 credentials:true，响应用 a.json()/n.text() 读取；
 *   * 登录态在 Vuex `e.currentUser`（内存对象，不在 localStorage/sessionStorage）：
 *       根组件 ready() → GET account/user!status.action
 *         {success:true, loggedIn, dtype:"Student"|"Teacher"|"Parent", ...}
 *       写入 currentUser；路由守卫对 auth 路由再查 account/user!simpleStatus.action；
 *   * 首页路由 "/" 不是 auth 路由（同步组件，无异步 chunk），未登录也能渲染；
 *   * 首页三个子组件各自取 m3/message!list.action(categoryId)：
 *       - 轮播 swiperMessageCategoryId = 8aee8dc63d365754013d3b1b1ec00c7a
 *       - 滚动 rollingNewsCategoryId = 402880e316ffb6ce01170057561e00f3
 *       - 列表 indexCategoryId = "waiwang"（另有 intranetCategoryId）
 *   * system/parameter!getParameterValue.action 返回 AES 密文文本，
 *       站点自带 AES.decrypt(text, "Tk8IVNJ8B75nHDgb") + JSON.parse。
 *
 * ── 本脚本做了什么 ────────────────────────────────────────────────────────
 *   1. 拦截同源 XHR / fetch，对 .action 与 j_spring_security* 请求返回 mock；
 *   2. status / simpleStatus 返回「已登录学生」态，放行所有 auth 路由，便于走查任意页；
 *   3. parameter 返回录制的上游真实密文，站点自行解密出真实参数；
 *   4. message!list 按 categoryId 返回结构化示例消息，首屏有内容；
 *   5. 缺失字段兜底代理：mock 数据缺字段时返回空数组哨兵，避免渲染期抛异常白屏；
 *   6. 图片（<img src=attachment!send.action>）走 DOM 替换，指向内嵌占位图 data URI。
 *
 * ── 用法 ──────────────────────────────────────────────────────────────────
 *   本地：在 m.html 的 bundle<script> 之前 <script src="./__dev-auth.js"></script>；
 *   线上控制台：粘贴本文件内容回车，会自动刷新生效。
 *   URL 参数：?mock=0 关闭接口 mock（打真实后端）；?role=teacher|parent|student 切换角色。
 *   角色默认 teacher（放行全部 46 条 teacher:true 教师专属路由/教师首页）。
 *   控制台：__devMock.status() 查看；__devMock.setRole('teacher') 切角色并刷新；
 *           __devMock.mock(false) 关闭 mock 并刷新。
 */
(function () {
  "use strict";
  if (window.__devMock && window.__devMock.__installed) return;

  var MOCK_FLAG = "__xmyzDevMock";
  var MOCK_MARK = "__devMockPayload";

  // 录制的上游真实参数接口密文（站点自带 AES 解密），使 parameter 得到真实配置
  var PARAM_CIPHER = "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";
  // 内嵌占位图（轮播 420x310），用于替换 <img src=attachment!send.action>
  var PLACEHOLDER_DATAURI = "data:image/png;base64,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";

  // 站点配置里的分类 ID（来自 config.init 模块 1292）
  var CAT = {
    swiper: "8aee8dc63d365754013d3b1b1ec00c7a",
    rolling: "402880e316ffb6ce01170057561e00f3",
    index: "waiwang",
    intranet: "402881dd1bd9ac94011bd9b637c4002f",
  };

  // 角色可切换：teacher / parent / student（教师专属 teacher:true 路由需教师态放行）
  // 站点 dtype 取值 "Teacher"|"Parent"|"Student"|"User"，路由守卫据此判 isXxx。
  var ROLE_FLAG = "__xmyzDevRole";
  var ROLE_MAP = {
    teacher: { dtype: "Teacher", name: "本地走查·教师", id: 100001 },
    parent: { dtype: "Parent", name: "本地走查·家长", id: 100002 },
    student: { dtype: "Student", name: "本地走查·学生", id: 100003 },
  };
  var role = localStorage.getItem(ROLE_FLAG) || "teacher";
  if (!ROLE_MAP[role]) role = "teacher";

  function currentUser() {
    var r = ROLE_MAP[role] || ROLE_MAP.teacher;
    var dt = r.dtype;
    return {
      success: true,
      loggedIn: true,
      isLoggedIn: true,
      dtype: dt,
      Dtype: dt,
      isTeacher: dt === "Teacher",
      isParent: dt === "Parent",
      isStudent: dt === "Student",
      isUser: dt === "User",
      needChangePassword: false,
      principalSize: 124,
      username: "dev-local",
      name: r.name,
      realName: r.name,
      userId: r.id,
      message: "ok (dev mock)",
    };
  }
  function simpleStatus() {
    var u = currentUser();
    return {
      success: true,
      loggedIn: true,
      dtype: u.dtype,
      principalSize: 124,
      message: "ok (dev mock)",
    };
  }

  function isoDaysAgo(days, h, m) {
    var d = new Date();
    d.setDate(d.getDate() - days);
    d.setHours(h, m, 0, 0);
    return d.toISOString();
  }

  function msg(id, title, text, img, strong, color) {
    return {
      id: id,
      title: title,
      contentText200: text,
      content: text,
      attachmentFirstImageId: img || ("mock-" + id),
      hasImage: !!img || true,
      strong: !!strong,
      color: color || "",
      createdAt: isoDaysAgo(id % 7, 9 + (id % 8), (id * 7) % 60),
      publisher: "厦门一中",
      readCount: 100 + id,
    };
  }

  var MESSAGES = {};
  MESSAGES[CAT.swiper] = [
    msg(1001, "厦门一中第46届田径运动会精彩集锦", "速度与激情的碰撞，青春在这一刻定格。", "s1", true, ""),
    msg(1002, "2026 年校园文化艺术节节目单出炉", "歌舞、器乐、朗诵，精彩不容错过。", "s2", false, ""),
    msg(1003, "图书馆全新自习空间正式开放", "安静舒适，欢迎同学们前来打卡学习。", "s3", false, ""),
    msg(1004, "高考倒计时 · 愿你笔锋所至皆是星辰", "为每一位全力以赴的追梦人加油。", "s4", true, "c0392b"),
  ];
  MESSAGES[CAT.rolling] = [
    msg(2001, "关于 2026 年春季学期开学工作安排的通知", "请全体同学按时返校报到。", "", true, "c0392b"),
    msg(2002, "校车运行时刻表（春季版）已更新", "请乘坐校车的同学留意最新站点时间。", "", false, ""),
    msg(2003, "本周社团活动安排", "机器人社、文学社、合唱团活动预告。", "", false, ""),
    msg(2004, "宿舍文明评比结果公示", "本月文明宿舍名单已公布。", "", false, "2980b9"),
    msg(2005, "心理健康主题月：遇见更好的自己", "系列讲座与团辅活动同步开展。", "", false, ""),
  ];
  MESSAGES[CAT.index] = [
    msg(3001, "校园头条 · 我校学子在全国学科竞赛中获奖", "经过激烈角逐，我校代表队取得优异成绩，为学校争光。", "n1", true, ""),
    msg(3002, "一周校园新闻回顾", "带你看遍这一周发生在校园里的大事小情。", "n2", false, ""),
    msg(3003, "食堂新增窗口试运行公告", "新窗口主打营养简餐，欢迎同学们品尝反馈。", "n3", false, ""),
    msg(3004, "关于图书馆借阅系统升级的公告", "升级期间暂停借还服务，具体时间请留意通知。", "", false, ""),
    msg(3005, "学生会招新开始啦", "只要你有一技之长或满腔热情，这里就有你的舞台。", "n5", false, ""),
    msg(3006, "秋季研学活动报名通道开启", "本次研学目的地已确定，名额有限，报名从速。", "n6", false, ""),
  ];
  MESSAGES[CAT.intranet] = MESSAGES[CAT.index];

  // ---------- 功能菜单 mock(探测 app.js 路由表 + 各 chunk change-header-title 还原) ----------
  // 数据形状: M[r].main=[cid,name]; M[r].tree[cid]=[group,[ [name,href] | [name,href,children] ]]
  var MENUS = {"teacher":{"main":[["activiti","审批事务"],["teach","教学教研"],["office","校务办公"],["attend","考勤管理"],["stu","学生成长"],["quality","素质评价"],["finance","财务资产"],["service","后勤服务"],["psych","心理服务"],["form","表单登记"],["msg","消息通讯"],["account","个人中心"]],"tree":{"":[["常用功能",[["待办工作","/activiti/personal-task"],["请假申请","/activiti/xmyz/leave-application"],["加班申请","/activiti/xmyz/overtime-application"],["疫情期间教职员工外出报告","/activiti/xmyz/out-report-application"],["每周安排提交","/office/weekly-arrange-submit"],["工资明细","/wage/wages"],["我的场馆申请","/venue/my-venue-apply"],["日常考勤","/shake-attendance/daily-attendance"],["教师课表","/teacher-curriculum"],["通知公告","/notice-list"],["教师通讯录","/teacher-contact"],["我的请假单","/activiti/xmyz/my-leave"]]]],"activiti":[["公文流转",[["上级公文","/activiti/currency/hcedu-to-currency"],["公文查看","/activiti/currency/document-flow-list"],["发起公文","/activiti/currency/document-flow-registration"]]],["加班管理",[["加班·审批未通过","/activiti/xmyz/overtime-not-approved"],["加班·审批通过","/activiti/xmyz/overtime-approved"],["加班申请","/activiti/xmyz/overtime-application"],["我参与的加班","/activiti/xmyz/my-participate-overtime"],["我申请的加班","/activiti/xmyz/my-overtime"]]],["外出报备",[["外出·审批未通过","/activiti/xmyz/out-report-not-approved"],["外出·审批通过","/activiti/xmyz/out-report-approved"],["我参与的外出","/activiti/xmyz/my-participate-out-report"],["我的外出单","/activiti/xmyz/my-out-report"],["疫情期间教职员工外出报告","/activiti/xmyz/out-report-application"]]],["学生请假",[["学生请假·审批未通过","/activiti/currency/student-leave-not-approval"],["学生请假·审批通过","/activiti/currency/student-leave-approval"],["学生请假·通知校长","/activiti/currency/student-leave-notify-principal"],["学生请假·通知段长","/activiti/currency/student-leave-notify-grade-teacher"],["我参与的学生请假","/activiti/currency/my-participate-student-leave"],["我审批的学生请假","/activiti/currency/my-approval-student-leave"],["我的请假单","/activiti/currency/my-student-leave"]]],["待办流程",[["待办工作","/activiti/personal-task"],["待办工作","/activiti/task"],["我参与的流程","/activiti/my-involved-process"]]],["活动请假",[["我参与的活动请假","/activiti/xmyz/my-participate-activity-leave"],["我的请假单","/activiti/xmyz/my-activity-leave"],["活动请假·审批未通过","/activiti/xmyz/activity-leave-not-approved"],["活动请假·审批通过","/activiti/xmyz/activity-leave-approved"],["活动请假·通知办公室","/activiti/xmyz/activity-leave-notification-office"],["活动请假申请","/activiti/xmyz/activity-leave-application"]]],["请假与销假",[["我参与的请假","/activiti/currency/my-participate-leave"],["我参与的销假","/activiti/xmyz/my-participate-leave-cancellation"],["我审批的请假","/activiti/xmyz/my-approval-leave"],["我申请的销假","/activiti/xmyz/my-leave-cancellation"],["我的请假单","/activiti/currency/my-leave"],["我的请假单","/activiti/xmyz/my-leave"],["请假·办公室确认","/activiti/xmyz/leave-office-confirmation-approval"],["请假·审批未通过","/activiti/currency/leave-not-approved"],["请假·审批未通过","/activiti/xmyz/leave-cancellation-not-approved"],["请假·审批未通过","/activiti/xmyz/leave-not-approved"],["请假·审批通过","/activiti/currency/leave-approved"],["请假·审批通过","/activiti/xmyz/leave-approved"],["请假·审批通过","/activiti/xmyz/leave-cancellation-approved"],["请假·销假申请","/activiti/xmyz/leave-cancellation-application"],["请假申请","/activiti/currency/leave-application"],["请假申请","/activiti/currency/leave-application-substitute"],["请假申请","/activiti/xmyz/leave-application"],["请假申请","/activiti/xmyz/make-up-leave-application"]]]],"teach":[["体检体测",[["体检信息","/edu/physical-examination-yz-by-student-or-parent"],["体能测试","/edu/physical-fitness-test-yz-by-student-or-parent"]]],["作业",[["作业","/edu/parent-class-work"],["作业","/edu/student-class-work"]]],["信息提交",[["学生信息提交","/edu/student-info-submit"],["父母亲信息提交","/edu/parents-info-submit"]]],["听课评课",[["开课反馈","/archive/lesson-evaluation-feedback"],["我的听课","/archive/my-lesson-evaluation"],["评课","/archive/lesson-evaluation"],["评课","/archive/lesson-evaluation-detail"],["评课反馈","/archive/lesson-evaluation-view"],["随堂听课","/archive/attend-class-lesson-evaluation-detail"]]],["班级年级通知",[["班级/年级通知","/edu/class-grade-notice"]]],["素质报告",[["综合素质发展报告单","/edu/bsdhc-overall-quality-evaluation-report"],["综合素质发展报告单","/edu/hcjxfx-overall-quality-evaluation-report"],["高中学生素质报告册","/edu/high-school-quality-report"]]],["评比报名",[["文明班级评比登记","/class-evaluation/register"]]],["课表",[["教师课表","/teacher"],["教师课表","/teacher-curriculum"],["班级课表","/class"],["班级课表","/class-curriculum"],["班级课表","/class-detail"],["班级课表","/edu/class-curriculum-by-teacher-or-student"],["课程明细","/elective/course-detail"]]],["调代课",[["我的调代课","/edu/my-substitute"],["调代课明细","/edu/substitute-detail"]]],["选课",[["活动记录","/elective/activity-record",[["查看","/elective/activity-record"],["提交","/elective/activity-record-submit"]]],["选课","/shift-class/student-or-parent-elective"],["选课结果","/elective/elective-record-class-teacher"],["选课结果","/elective/elective-record-teacher"]]]],"office":[["会议登记",[["会议登记","/office/meeting-registration-submit"],["会议登记","/office/party-meeting-submit"]]],["周安排管理",[["周安排初审","/office/weekly-arrange-by-initial-audited"],["周安排复审","/office/weekly-arrange-by-audited"],["我提交的周安排","/office/weekly-arrange-by-operator"],["每周安排","/office/weekly-arrange",[["查看","/office/weekly-arrange"],["提交","/office/weekly-arrange-submit"]]],["每周安排","/office/weekly-arrange-released"]]],["外出登记",[["外出修改","/office/go-out-registration"],["外出查看","/office/go-out-detail"],["外出查看","/office/go-out-view"],["我的外出登记","/office/my-go-out-registration"]]],["学年通讯录",[["学年通讯录","/office/school-year-address-book-submit"]]],["带班日志",[["带班日志","/office/on-duty-log-submit"],["带班日志查看","/office/on-duty-log"],["带班日志查看","/office/on-duty-log-view"],["我的带班日志","/office/on-duty-log-by-teacher"]]],["考勤异常",[["考勤异常修改","/office/attendance-abnormal-declaration"],["考勤异常查看","/office/attendance-abnormal-detail"]]],["通知管理",[["通知查看","/office/notification-feedback"],["通知管理","/office/notification"]]]],"attend":[["会议考勤",[["我的会议考勤","/shake-attendance/my-attendance"],["考勤","/shake-attendance/attendance"],["考勤","/shake-attendance/attendance-check-time"],["考勤","/shake-attendance/attendance-not-check-ip"]]],["刷脸考勤",[["刷脸记录查看","/dingtalk/my-attendance-record"],["刷脸记录通知","/dingtalk/attendance-record-notice"]]],["学生考勤",[["到离校明细","/student-attendance/student-attend-detail"],["到离校记录","/student-attendance/my-student-attend"],["学生考勤记录","/student-attendance/student-attendance-record"],["学生考勤记录","/student-attendance/student-attendance-record-by-class-teacher"],["学生考勤记录","/student-attendance/student-attendance-record-by-grade-teacher"],["学生考勤记录","/student-attendance/student-attendance-record-by-leader-dept"],["学生考勤记录","/student-attendance/student-attendance-record-by-parent"],["考勤附件","/student-attendance/student-attendance-record-attachment"]]],["弹性坐班",[["弹性坐班考勤","/attendance/flexible-shift"]]],["日常考勤",[["我的日常考勤","/shake-attendance/my-daily-attendance"],["日常签到点位置","/shake-attendance/daily-attendance-device"],["日常考勤","/shake-attendance/daily-attendance"],["日常考勤明细","/shake-attendance/daily-attendance-record-detail"],["日常考勤综合查询","/shake-attendance/daily-attendance-overall-table"],["日常考勤综合查询","/shake-attendance/daily-attendance-overall-table_"]]],["特殊考勤",[["特殊考勤统计","/shake-attendance/special-attendance-statistics"]]],["考勤登记",[["已登记","/attendance-registered"],["已登记","/attendance-registered-by-grade-teacher"],["未登记","/attendance-unregistered"],["未登记","/attendance-unregistered-by-grade-teacher"]]]],"stu":[["成绩查询",[["小题成绩","/score/question-score-detail"]]]],"quality":[["招生考试",[["中考社会生报考","/recruit/senior-entrance-exam"],["学考号查询","/recruit/social-unified-exam-student-number"],["我登记的集体获奖","/recruit/my-collective-award-submit"],["我的获奖","/recruit/my-teacher-award-submit"],["收件查看","/recruit/college-entrance-recipient"],["收件查看","/recruit/social-unified-exam-recipient"],["教师个人获奖登记","/recruit/teacher-award-submit"],["社会生建档","/recruit/social-unified-exam-filing"],["社会生报考","/recruit/social-unified-exam"],["绑定考生","/recruit/binding-student"],["集体获奖登记","/recruit/collective-award-submit"],["高考社会考生报名","/recruit/college-entrance"]]],["特长生",[["发送考勤短信","/specialty/attendance-send"],["消息明细","/specialty/specialty-item-detail"],["特长生考勤","/specialty/attendance"]]],["素质评价",[["主题班会","/quality/theme-class-meeting",[["查看","/quality/theme-class-meeting"],["提交","/quality/theme-class-meeting-submit"]]],["互评结果查看","/quality/student-result-stat"],["党团活动","/quality/party-activity",[["查看","/quality/party-activity"],["提交","/quality/party-activity-submit"]]],["公益劳动","/quality/volunteer-labour",[["查看","/quality/volunteer-labour"],["提交","/quality/volunteer-labour-submit"]]],["其他活动","/quality/social-practice-other-activity",[["查看","/quality/social-practice-other-activity"],["提交","/quality/social-practice-other-activity-submit"]]],["典型案例材料","/quality/typical-case-material",[["查看","/quality/typical-case-material"],["提交","/quality/typical-case-material-submit"]]],["军事训练","/quality/military-training",[["查看","/quality/military-training"],["提交","/quality/military-training-submit"]]],["创造发明成果","/quality/create-invention",[["查看","/quality/create-invention"],["提交","/quality/create-invention-submit"]]],["勤工俭学","/quality/work-study-program",[["查看","/quality/work-study-program"],["提交","/quality/work-study-program-submit"]]],["参加体育比赛","/quality/sports-competition",[["查看","/quality/sports-competition"],["提交","/quality/sports-competition-submit"]]],["参加学生艺术团队","/quality/student-art"],["参加学生艺术提交","/quality/student-art-submit"],["参加艺术活动","/quality/art-activity",[["查看","/quality/art-activity"],["提交","/quality/art-activity-submit"]]],["参观体验","/quality/visit-experience",[["查看","/quality/visit-experience"],["提交","/quality/visit-experience-submit"]]],["奖励","/quality/reward",[["查看","/quality/reward"],["提交","/quality/reward-submit"]]],["学科竞赛成绩","/quality/competition-result",[["查看","/quality/competition-result"],["提交","/quality/competition-result-submit"]]],["志愿服务","/quality/volunteer-service",[["查看","/quality/volunteer-service"],["提交","/quality/volunteer-service-submit"]]],["思政课实践活动","/quality/political-course",[["查看","/quality/political-course"],["提交","/quality/political-course-submit"]]],["爱党爱国教育","/quality/patriotic-education",[["查看","/quality/patriotic-education"],["提交","/quality/patriotic-education-submit"]]],["生产劳动","/quality/productive-labor",[["查看","/quality/productive-labor"],["提交","/quality/productive-labor-submit"]]],["研学旅行","/quality/research-travel",[["查看","/quality/research-travel"],["提交","/quality/research-travel-submit"]]],["社会调查","/quality/social-survey",[["查看","/quality/social-survey"],["提交","/quality/social-survey-submit"]]],["社团活动","/quality/community-activity",[["查看","/quality/community-activity"],["提交","/quality/community-activity-submit"]]],["自我陈述报告","/quality/student-self-description"],["评价信息明细","/quality/student-quality"],["运动员国家技术等级","/quality/athletes-level",[["查看","/quality/athletes-level"],["提交","/quality/athletes-level-submit"]]],["违纪违规","/quality/violation-discipline"],["集体活动","/quality/collective-activity",[["查看","/quality/collective-activity"],["提交","/quality/collective-activity-submit"]]]]],["荣誉查询",[["先进个人荣誉称号","/quality/personal-honor",[["查看","/quality/personal-honor"],["提交","/quality/personal-honor-submit"]]]]],["获奖登记",[["学校荣誉查询","/award/school-honor-query"],["学生获奖查询","/award/student-award-query"],["学生获奖登记","/award/student-award-submit"],["我登记的学生获奖","/award/my-student-award-submit"],["我登记的集体获奖","/award/my-collective-award-submit"],["我的获奖","/award/my-teacher-award-submit"],["教师个人获奖登记","/award/teacher-award-submit"],["集体获奖登记","/award/collective-award-submit"]]],["评价",[["行政人员评价","/admin-evaluation/evaluation"]]]],"finance":[["工资查询",[["工资明细","/wage/wages"],["工资查询","/wage/wages-search"],["工资查询","/wage/wages-search-bsdhc"]]],["物品领用",[["我参与的物品领用","/warehouse/my-participate-goods-use-apply"],["我的物品使用申请","/warehouse/my-goods-use-apply"],["物品领用申请","/warehouse/goods-use-apply-apply"],["物品领用申请","/warehouse/single-goods-use-apply-apply"]]],["预算执行",[["预算执行条目","/budget/budget-execution-item"]]]],"service":[["场馆申请",[["会议室申请","/venues/venues-application-application"],["场馆审核","/venue/venue-apply-audit"],["场馆审核","/venue/venue-audit"],["场馆服务响应","/venue/venue-response"],["场馆服务响应","/venue/venue-response-detail"],["场馆申请明细","/venue/venue-apply-detail"],["场馆申请记录查看","/venues/venues-application-record-view"],["我参与的场馆申请","/venues/my-participate-venues-application"],["我的场馆申请","/venue/my-venue-apply"],["我的场馆申请","/venues/my-venues-application"]]],["多功能教室",[["多功能教室申请","/function-room-reservation/function-room-reservation-application"],["我审批的多功能教室预约","/function-room-reservation/my-approval-function-room-reservation"],["我的多功能教室预约申请","/function-room-reservation/my-function-room-reservation"]]],["校车接送",[["接回","/shuttle/meet"],["离校详情","/shuttle/student-shuttle-send"],["返校详情","/shuttle/student-shuttle-meet"],["送出","/shuttle/send"]]],["订餐",[["我的订餐记录","/order-meal/my-order-meal"],["教师订餐","/order-meal/teacher-single-order-meal"],["班级订餐","/student-ordering/class-ordering"],["订餐明细","/order-meal/order-meal-detail"],["订餐统计","/order-meal/daily-order-meal-stat"],["订餐统计","/order-meal/order-meal-stat"],["订餐统计","/student-ordering/student-ordering-stat"]]],["设备报修",[["我的报修单","/repair/my-repair"],["我的报修单","/service/my-repair"],["报修","/service/service-repair"],["报修查看","/repair/repair-detail"],["结案","/repair/repair-close"],["维修查看","/repair/maintenance-detail"],["维修查看","/service/service-service-view"],["维修查看","/service/service-service-view-all"],["设备报修","/repair/repair"],["设备维修","/repair/device-maintenance"]]],["食物管理",[["食物管理","/recipe/food"]]]],"psych":[["心理咨询",[["心理咨询预约","/psychology/psychological-counseling-application"],["心理预约查看","/psychological/appointment-by-teacher"],["心里咨询预约","/psychological/appointment-application"],["我参与的心理咨询预约","/psychology/my-participate-psychological-counseling"],["我申请的心理预约","/psychological/my-appointment-application"],["我的心理咨询预约申请","/psychology/my-psychological-counseling"],["预约审核","/psychological/appointment-audit"],["预约查看","/psychological/appointment-view"]]]],"form":[["健康收集",[["健康信息收集","/health/health-submit"]]],["岗位申报",[["岗位申报","/post-declaration/post-declaration"]]],["投票问卷",[["关于开展2019年度工会会员评“家”民主测评的通知","/form/temporary001_3"],["投票","/form/temporary001"],["投票","/form/temporary001_2"]]],["离厦报备",[["我参与的离厦申请","/form/my-participate-departure-report"],["我的离厦申请","/form/my-departure-report"],["新冠疫情期间教职工离厦报备单","/form/departure-report-update-application"],["新冠疫情期间教职工离厦报备单","/form/departure-report2"]]],["返校登记",[["返校登记","/form/return-school"]]],["进出校登记",[["进出校登记","/enteringSchool/entering-school"]]]],"msg":[["反馈",[["反馈情况","/feedback-situation"]]],["发件箱",[["发件箱","/outbox"]]],["收件箱",[["收件箱","/inbox"]]],["栏目",[["栏目","/message/category"]]],["留言查询",[["留言查询","/query"]]],["短信发送",[["网站留言","/send"]]],["网站留言",[["留言回复","/message/website-message-reply"],["网站留言","/message/website-message-list"]]],["通知公告",[["通知公告","/notice-list"],["通知公告","/notice-list-unread"]]],["通讯录",[["学生及家长通讯录","/class-contact"],["教师通讯录","/teacher-contact"],["部门通讯录","/dept-contact"]]]],"account":[["个人信息",[["个人信息修改","/account/user-form"],["个人信息修改","/account/user-form-campus"]]],["切换用户",[["切换用户","/account/switch-user"]]],["密码管理",[["密码修改","/change-password"]]],["打卡",[["打卡","/work-card/student-or-parent-work-card"]]],["电子工作证",[["电子工作证","/account/work-certificate"],["电子工作证","/account/work-certificate-campus"]]],["账号绑定",[["已绑定的微信","/account/bind-weixin"],["已绑定的用户","/account/bind-user"]]],["远程门控",[["我的远程门控","/system/my-manager-remote-gating"],["远程门控开门","/system/remote-gating-open-door"]]]]}},"parent":{"main":[["activiti","审批事务"],["teach","教学教研"],["attend","考勤管理"],["stu","学生成长"],["quality","素质评价"],["service","后勤服务"],["msg","消息通讯"],["account","个人中心"]],"tree":{"":[["常用功能",[["学生请假申请","/activiti/currency/student-leave-application"],["成绩单","/transcript/parent-transcript"],["成绩查询","/score/parent-score-table"],["选课","/elective/parent-elective"],["特长生报名","/specialty/parent-registration"],["作业","/edu/parent-class-work"],["班级/年级通知","/edu/class-grade-notice"],["学生考勤记录","/student-attendance/student-attendance-record-by-parent"],["打卡","/work-card/student-or-parent-work-card"],["学生及家长通讯录","/class-contact"],["通知公告","/notice-list"],["栏目","/message/category"]]]],"activiti":[["学生请假",[["学生请假申请","/activiti/currency/student-leave-application"],["学生请假申请","/activiti/currency/student-leave-application-bsdhc"],["学生请假申请","/activiti/currency/student-leave-application-xyxx"]]]],"teach":[["体检体测",[["体检信息","/edu/physical-examination-yz-by-student-or-parent"],["体能测试","/edu/physical-fitness-test-yz-by-student-or-parent"]]],["作业",[["作业","/edu/parent-class-work"]]],["信息提交",[["学生信息提交","/edu/student-info-submit"],["父母亲信息提交","/edu/parents-info-submit"]]],["班级年级通知",[["班级/年级通知","/edu/class-grade-notice"]]],["素质报告",[["综合素质发展报告单","/edu/bsdhc-overall-quality-evaluation-report"],["高中学生素质报告册","/edu/high-school-quality-report"]]],["选课",[["选课","/elective/parent-elective"],["选课","/shift-class/student-or-parent-elective"]]]],"attend":[["学生考勤",[["到离校记录","/student-attendance/my-student-attend"],["学生考勤记录","/student-attendance/student-attendance-record-by-parent"]]]],"stu":[["成绩单",[["成绩单","/transcript/parent-transcript"]]],["成绩查询",[["成绩查询","/score/parent-score-table"]]]],"quality":[["特长生",[["特长生报名","/specialty/parent-registration"]]],["素质评价",[["互评结果查看","/quality/student-result-stat"],["自我陈述报告","/quality/student-self-description"],["评价信息明细","/quality/student-quality"]]]],"service":[["校车接送",[["接回","/shuttle/meet"],["离校详情","/shuttle/student-shuttle-send"],["返校详情","/shuttle/student-shuttle-meet"],["送出","/shuttle/send"]]],["订餐",[["我的订餐记录","/order-meal/my-order-meal"]]]],"msg":[["发件箱",[["发件箱","/outbox"]]],["收件箱",[["收件箱","/inbox"]]],["栏目",[["栏目","/message/category"]]],["留言查询",[["留言查询","/query"]]],["网站留言",[["网站留言","/message/website-message-list"]]],["通知公告",[["通知公告","/notice-list"]]],["通讯录",[["学生及家长通讯录","/class-contact"],["教师通讯录","/teacher-contact"]]]],"account":[["个人信息",[["个人信息修改","/account/user-form"]]],["密码管理",[["密码修改","/change-password"]]],["打卡",[["打卡","/work-card/student-or-parent-work-card"]]],["电子工作证",[["电子工作证","/account/work-certificate"]]]]}},"student":{"main":[["teach","教学教研"],["attend","考勤管理"],["stu","学生成长"],["quality","素质评价"],["msg","消息通讯"],["account","个人中心"]],"tree":{"":[["常用功能",[["成绩单","/transcript/student-transcript"],["成绩查询","/score/student-score-table"],["选课","/elective/student-elective"],["作业","/edu/student-class-work"],["班级/年级通知","/edu/class-grade-notice"],["班级课表","/class-curriculum"],["打卡","/work-card/student-or-parent-work-card"],["通知公告","/notice-list"],["学生及家长通讯录","/class-contact"],["栏目","/message/category"]]]],"teach":[["体检体测",[["体检信息","/edu/physical-examination-yz-by-student-or-parent"],["体能测试","/edu/physical-fitness-test-yz-by-student-or-parent"]]],["作业",[["作业","/edu/student-class-work"]]],["信息提交",[["学生信息提交","/edu/student-info-submit"]]],["班级年级通知",[["班级/年级通知","/edu/class-grade-notice"]]],["课表",[["教师课表","/teacher-curriculum"],["班级课表","/class-curriculum"],["课程明细","/shift-class/course-detail"]]],["选课",[["选课","/elective/student-elective"]]]],"attend":[["学生考勤",[["到离校记录","/student-attendance/my-student-attend"]]]],"stu":[["成绩单",[["成绩单","/transcript/student-transcript"]]],["成绩查询",[["成绩查询","/score/student-score-table"]]]],"quality":[["特长生",[["特长生报名","/specialty/student-registration"]]],["素质评价",[["互评结果查看","/quality/student-result-stat"],["自我陈述报告","/quality/student-self-description"],["评价信息明细","/quality/student-quality"]]]],"msg":[["发件箱",[["发件箱","/outbox"]]],["收件箱",[["收件箱","/inbox"]]],["栏目",[["栏目","/message/category"]]],["通知公告",[["通知公告","/notice-list"]]],["通讯录",[["学生及家长通讯录","/class-contact"],["教师通讯录","/teacher-contact"]]]],"account":[["个人信息",[["个人信息修改","/account/user-form"]]],["密码管理",[["密码修改","/change-password"]]],["打卡",[["打卡","/work-card/student-or-parent-work-card"]]]]}}};
  var MENUTREE_ICONS = ["&#xe601;","&#xe602;","&#xe603;","&#xe604;","&#xe606;","&#xe607;","&#xe608;","&#xe609;","&#xe60a;","&#xe60b;","&#xe60c;","&#xe60e;","&#xe616;","&#xe617;","&#xe61d;","&#xe61e;","&#xe62b;","&#xe6a3;"];
  var MENUTREE_COLORS = ["e8452b","0f9d58","4285f4","f4b400","7b61ff","00b8a9","e84393","d35400","16a085","2c3e50","e67e22","2980b9","c0392b","27ae60","8e44ad","e91e63","00bcd4","795548"];
  function menuExpand(raw, seq) {
    var node = {
      id: raw[1] || raw[0],
      name: raw[0],
      href: raw[1],
      icon: MENUTREE_ICONS[seq() % MENUTREE_ICONS.length],
      color: MENUTREE_COLORS[seq() % MENUTREE_COLORS.length],
    };
    if (raw[2]) node.children = raw[2].map(function (c) { return menuExpand(c, seq); });
    return node;
  }
  function menuData() { return MENUS[role] || MENUS.teacher; }
  function menuMain() {
    // href 带 menuId：模板 v-link=item.href，点击靠 v-link 完成 query 切换
    return menuData().main.map(function (m) {
      return { id: m[0], name: m[1], href: "/manager?menuId=" + m[0] };
    });
  }
  function menuTree(id) {
    var groups = menuData().tree[id || ""] || [];
    var n = 0, seq = function () { return n++; };
    return groups.map(function (g) {
      return { group: g[0], items: g[1].map(function (i) { return menuExpand(i, seq); }) };
    });
  }
  function menuTwoMap(id) {
    var groups = menuData().tree[id || ""] || [];
    var n = 0, seq = function () { return n++; };
    var map = {};
    groups.forEach(function (g) {
      map[g[0]] = g[1].map(function (i) { return menuExpand(i, seq); });
    });
    return map;
  }


  var qs = new URLSearchParams(location.search);
  if (qs.get("mock") === "0") localStorage.setItem(MOCK_FLAG, "0");
  if (qs.get("mock") === "1") localStorage.setItem(MOCK_FLAG, "1");
  var qRole = qs.get("role");
  if (qRole && ROLE_MAP[qRole.toLowerCase()]) {
    role = qRole.toLowerCase();
    localStorage.setItem(ROLE_FLAG, role);
  }
  var mockEnabled = localStorage.getItem(MOCK_FLAG) !== "0";

  function isApi(url) {
    if (!url) return false;
    var path;
    try { path = new URL(url, location.href).pathname.toLowerCase(); }
    catch (e) { path = String(url).split("?")[0].toLowerCase(); }
    return /\.action$/.test(path) || path.indexOf("j_spring_security") !== -1;
  }

  // 返回 {raw: string} 表示裸文本(parameter 密文)；{data: any} 走 JSON.stringify + 兜底代理
  function mockFor(url, method) {
    var u;
    try { u = new URL(url, location.href); }
    catch (e) { u = { pathname: String(url).split("?")[0], search: "" }; }
    var path = u.pathname.toLowerCase();
    var cat = "";
    try { cat = new URLSearchParams(u.search).get("categoryId") || ""; } catch (e) {}

    if (/parameter!getparametervalue\.action/.test(path)) return { raw: PARAM_CIPHER };
    if (/account\/user!simplestatus\.action/.test(path)) return { data: simpleStatus() };
    if (/account\/user!status\.action/.test(path)) return { data: currentUser() };
    if (/j_spring_security_logout/.test(path)) return { data: { loggedIn: true, success: true } };
    if (/j_spring_security_check/.test(path)) return { data: currentUser() };
    if (/m3\/message!list(action|tree)?\.action/.test(path)) {
      var list = MESSAGES[cat] || MESSAGES[CAT.index];
      var start = 0, limit = list.length;
      try {
        var sp = new URLSearchParams(u.search);
        start = parseInt(sp.get("start") || "0", 10) || 0;
        limit = parseInt(sp.get("limit") || String(list.length), 10) || list.length;
      } catch (e) {}
      return { data: list.slice(start, start + limit) };
    }
    // 教师首页：message/category!getSubCategory.action → 分类数组，每项 {id,title,...}
    if (/category!getsubcategory\.action/.test(path)) {
      return { data: [
        { id: "cat-notice", title: "校园通知", description: "学校最新通知公告" },
        { id: "cat-teach", title: "教学教研", description: "教学安排与教研活动" },
        { id: "cat-news", title: "校园新闻", description: "校园动态与新闻" },
      ] };
    }
    if (/existsweixinuserid\.action/.test(path)) return { data: false };
    // 功能菜单(m3/menu!*)：侧栏分类 / 宫格树 / 分组两键菜单，按角色还原完整功能入口
    if (/m3\/menu!getmainmenu\.action/.test(path)) return { data: menuMain(), plain: true };
    if (/m3\/menu!menutree\.action/.test(path)) {
      var mid = "";
      try { mid = new URLSearchParams(u.search).get("id") || ""; } catch (e) {}
      return { data: menuTree(mid), plain: true };
    }
    if (/m3\/menu!getgrouptwomenu\.action/.test(path)) {
      var mid2 = "";
      try { mid2 = new URLSearchParams(u.search).get("id") || ""; } catch (e) {}
      return { data: menuTwoMap(mid2), plain: true };
    }
    if (/system\/menu-log!log\.action/.test(path)) return { data: { success: true }, plain: true };
    if (/getbindinguserlist\.action/.test(path)) return { data: [] };
    if (/checkbind\.action/.test(path)) return { data: true };
    if (/\/(me|profile|userinfo)\b/.test(path)) return { data: currentUser() };
    return { data: [] };
  }

  // ---------- 缺失字段兜底代理（移植自参考站）----------
  var EMPTY = Object.freeze([]);
  var SKIP = {
    then: 1, toJSON: 1, constructor: 1, nodeType: 1, tagName: 1,
    __v_skip: 1, __v_isRef: 1, __v_raw: 1, __v_isReactive: 1, __v_isReadonly: 1,
  };
  var SENTINEL = (function () {
    var base = function () { return EMPTY; };
    var p = new Proxy(base, {
      get: function (t, k) {
        if (k === Symbol.toPrimitive) return function (hint) { return hint === "number" ? 0 : ""; };
        if (typeof k === "symbol") return k === Symbol.iterator ? EMPTY[Symbol.iterator].bind(EMPTY) : undefined;
        if (k === "toString" || k === "valueOf") return function () { return ""; };
        if (k === "toJSON") return function () { return ""; };
        if (SKIP[k]) return undefined;
        if (k === "length") return 0;
        return p;
      },
      apply: function () { return EMPTY; },
    });
    return p;
  })();
  function permissive(value, cache) {
    if (value === null || typeof value !== "object") return value;
    cache = cache || new WeakMap();
    if (cache.has(value)) return cache.get(value);
    var proxy = new Proxy(value, {
      get: function (t, k, r) {
        if (k === Symbol.toPrimitive) return function (hint) { return hint === "number" ? 0 : ""; };
        // Vue2 的 _s() 直接调 t.toString()；保证缺失/存在的 toString 都是真函数
        if (k === "toString" || k === "valueOf") {
          var raw = typeof t === "object" && t !== null ? t.toString : undefined;
          return typeof raw === "function" ? raw.bind(t) : function () { return ""; };
        }
        if (k === "toJSON") return function () { return ""; };
        if (typeof k === "symbol" || SKIP[k]) return Reflect.get(t, k, r);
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
  // 用「mock 响应文本」集合识别哪些 JSON.parse 结果需要套惰性代理。
  // 不能靠在 data 上打标记：数组无法序列化字符串属性（JSON.stringify 忽略非索引键），
  // 导致教师审批页那种「期望对象却拿到 []」的场景丢失标记、取 .content/.list 抛错。
  var MOCK_TEXTS = Object.create(null);
  function patchJSONParse() {
    var orig = JSON.parse;
    if (orig.__devMockPatched) return;
    var patched = function (text, reviver) {
      var out = orig.call(JSON, text, reviver);
      if (MOCK_TEXTS[text] && out && typeof out === "object") return permissive(out);
      return out;
    };
    patched.__devMockPatched = true;
    JSON.parse = patched;
  }
  function define(obj, prop, value) {
    try { Object.defineProperty(obj, prop, { configurable: true, get: function () { return value; } }); }
    catch (err) {}
  }

  function buildText(m) {
    if (m.raw !== undefined) return { text: String(m.raw), obj: null, marked: false };
    var data = m.data;
    var text = JSON.stringify(data);
    // plain: 结构完整的载荷(如功能菜单)不套兜底代理——
    // permissive 代理会破坏 Vue1 对 v-for 片段的 diff(insertBefore 崩溃)。
    var marked = !m.plain;
    if (marked) MOCK_TEXTS[text] = 1;
    return { text: text, obj: data, marked: marked };
  }

  // ---------- XHR 拦截（vue-resource 走 XMLHttpRequest）----------
  function patchXHR() {
    var OrigOpen = XMLHttpRequest.prototype.open;
    var OrigSend = XMLHttpRequest.prototype.send;
    XMLHttpRequest.prototype.open = function (method, url) {
      this.__devMockUrl = url;
      this.__devMockMethod = method;
      return OrigOpen.apply(this, arguments);
    };
    XMLHttpRequest.prototype.send = function () {
      var self = this;
      if (!mockEnabled || !isApi(self.__devMockUrl)) return OrigSend.apply(self, arguments);
      var built = buildText(mockFor(self.__devMockUrl, self.__devMockMethod));
      setTimeout(function () {
        define(self, "readyState", 4);
        define(self, "status", 200);
        define(self, "statusText", "OK");
        define(self, "responseURL", String(self.__devMockUrl));
        define(self, "responseText", built.text);
        define(self, "response", self.responseType === "json"
          ? (built.marked ? permissive(built.obj) : built.obj) || built.text
          : built.text);
        self.getAllResponseHeaders = function () { return "content-type: application/json;charset=UTF-8\r\n"; };
        self.getResponseHeader = function (name) { return /content-type/i.test(name) ? "application/json;charset=UTF-8" : null; };
        if (typeof self.onreadystatechange === "function") self.onreadystatechange();
        try {
          self.dispatchEvent(new Event("readystatechange"));
          self.dispatchEvent(new Event("load"));
          self.dispatchEvent(new Event("loadend"));
        } catch (err) {}
        if (typeof self.onload === "function") self.onload();
        if (typeof self.onloadend === "function") self.onloadend();
      }, 12);
    };
  }

  // ---------- fetch 拦截 ----------
  function patchFetch() {
    if (typeof window.fetch !== "function") return;
    var origFetch = window.fetch.bind(window);
    window.fetch = function (input, init) {
      var url = typeof input === "string" ? input : input && input.url;
      if (!mockEnabled || !isApi(url)) return origFetch(input, init);
      var built = buildText(mockFor(url, (init && init.method) || "GET"));
      var resp = new Response(built.text, { status: 200, headers: { "Content-Type": "application/json;charset=UTF-8" } });
      var origJson = resp.json.bind(resp);
      var origText = resp.text.bind(resp);
      resp.text = function () { return origText(); };
      resp.json = function () {
        return origJson().then(function (o) { return built.marked ? permissive(o) : o; });
      };
      return Promise.resolve(resp);
    };
  }

  // ---------- 图片兜底：把 attachment!send.action 换成内嵌占位图 ----------
  // 目标站两种用法：<img src=...> 与轮播 .vux-img 的 inline background-image。
  // 两种都要替换，否则轮播位留白且控制台刷 404。
  var IMG_QUICK = 'img[src*="attachment!send.action"]';
  function patchImages() {
    var seen = new WeakSet();
    function fixOne(el) {
      if (!el || seen.has(el)) return;
      seen.add(el);
      if (el.tagName === "IMG") {
        el.setAttribute("src", PLACEHOLDER_DATAURI);
      } else {
        var bg = el.style && el.style.backgroundImage;
        if (bg && bg.indexOf("attachment!send.action") !== -1) {
          el.style.backgroundImage = 'url("' + PLACEHOLDER_DATAURI + '")';
          el.style.backgroundSize = "cover";
          el.style.backgroundPosition = "center";
        }
      }
    }
    function fix(root) {
      if (!root || !root.querySelectorAll) return;
      var imgs = root.querySelectorAll(IMG_QUICK);
      for (var i = 0; i < imgs.length; i++) fixOne(imgs[i]);
      // 所有带 inline style 的元素，检查 background-image
      var styled = root.querySelectorAll("[style]");
      for (var j = 0; j < styled.length; j++) {
        if (styled[j].style && styled[j].style.backgroundImage &&
            styled[j].style.backgroundImage.indexOf("attachment!send.action") !== -1) fixOne(styled[j]);
      }
    }
    function scan() { fix(document); }
    if (window.MutationObserver) {
      new MutationObserver(function (muts) {
        for (var i = 0; i < muts.length; i++) {
          var added = muts[i].addedNodes;
          for (var j = 0; j < added.length; j++) if (added[j].nodeType === 1) fix(added[j]);
        }
      }).observe(document.documentElement, { childList: true, subtree: true, attributes: true, attributeFilter: ["style", "src"] });
    }
    if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", scan);
    else scan();
    setInterval(scan, 1000);
  }

  // ---------- 安装 ----------
  if (mockEnabled) {
    patchJSONParse();
    patchXHR();
    patchFetch();
  }
  patchImages();

  window.__devMock = {
    __installed: true,
    enabled: mockEnabled,
    role: role,
    roles: Object.keys(ROLE_MAP),
    status: function () {
      console.log("[dev-mock] 接口 mock:", mockEnabled ? "开启" : "关闭");
      console.log("[dev-mock] 站点: xmyz.xmedu.cn/m.html （Vue2 + vue-resource）");
      console.log("[dev-mock] 当前角色:", role, "(dtype=" + ROLE_MAP[role].dtype + ")");
      console.log("[dev-mock] 教师专属路由(teacher:true): 46 条，教师态全部放行");
      return { enabled: mockEnabled, role: role };
    },
    // 切换角色并刷新：teacher / parent / student
    setRole: function (r) {
      r = String(r || "").toLowerCase();
      if (!ROLE_MAP[r]) { console.warn("[dev-mock] 未知角色，可选:", Object.keys(ROLE_MAP)); return role; }
      localStorage.setItem(ROLE_FLAG, r);
      location.reload();
      return r;
    },
    on: function () { localStorage.setItem(MOCK_FLAG, "1"); location.reload(); },
    off: function () { localStorage.setItem(MOCK_FLAG, "0"); location.reload(); },
    mock: function (flag) { localStorage.setItem(MOCK_FLAG, flag === false ? "0" : "1"); location.reload(); },
  };
  console.log(
    "%c[dev-mock]%c 已启用 xmyz 本地走查 mock（业务源码零改动）。当前角色:" + role +
      "（teacher/parent/student 可切）。status/message/parameter 已 mock。__devMock.status() 查看。",
    "color:#fff;background:#c0392b;padding:2px 6px;border-radius:3px", ""
  );

  // 控制台粘贴场景：页面已加载完成，自动刷新让 vue-resource 首次请求走 mock
  if (mockEnabled && document.readyState === "complete" && !window.__devMockBootstrapped) {
    console.log("[dev-mock] 页面已加载，1 秒后刷新以应用 mock…");
    setTimeout(function () { location.reload(); }, 1000);
  }
  window.__devMockBootstrapped = true;
})();
