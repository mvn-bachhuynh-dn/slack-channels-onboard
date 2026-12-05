import { jsxs as o, Fragment as X, jsx as n } from "react/jsx-runtime";
import { useAppApi as M } from "@kirocrew/app-sdk";
import { PageHeader as G, Btn as _, Card as S, StatCard as H, CardTitle as I, EmptyState as j, Badge as E, Input as A, Toggle as T } from "@kirocrew/app-sdk/ui";
import { useState as f, useCallback as V, useEffect as q } from "react";
const U = {
  subtitle: "One agent, workspace and private memory per Slack channel",
  refresh: "Refresh",
  saving: "Saving…",
  creating: "Creating…",
  save: "Save",
  add: "Add",
  remove: "Remove",
  statConfigured: "Configured",
  statPending: "Waiting",
  statOpen: "Open channels",
  statMode: "Mode",
  slackError: "Could not read the channel list from Slack: ",
  rolesError: "The roles file is invalid, not overwriting it: ",
  pendingTitle: "Waiting for onboarding",
  pendingEmptyTitle: "No channel is waiting",
  pendingEmptySub: "Add the bot to a new channel and it shows up here.",
  pendingPlan: (e, i, d) => `→ agent ${e}, workspace ${i}/${e}, ${d ? "private memory" : "shared memory"}`,
  configuredTitle: "Configured channels",
  openHelp: "Open: every member of the channel (not guests, not people from another workspace) may talk to the bot in that channel, read-only, even when they are not in the Members list.",
  colChannel: "Channel",
  colAgent: "Agent",
  colWorkspace: "Workspace",
  colActivation: "Activation",
  colFollow: "thread_follow",
  colOpen: "Open",
  colBackend: "Agent backend",
  backendInherit: (e) => `Gateway default (${e})`,
  backendMissing: " (not installed)",
  backendUnusable: " (unusable)",
  backendAria: (e) => `Backend of agent ${e}`,
  backendConfirm: (e, i, d) => [
    `Switch agent ${e} to the ${i} backend?`,
    "Applies to new threads only; a running thread keeps its backend.",
    "Every channel bound to this agent switches with it.",
    ...d ? ["This channel has maintainers: their rules are tested most on Claude."] : []
  ].join(`
`),
  backendSaved: (e, i, d) => `Agent ${e} → ${i}. Applies to new threads${d ? `; ${d} other channel(s) sharing this agent switched too` : ""}.`,
  backendHelp: (e) => e ? "Agent backend: the harness the channel's agent runs on, for new threads. A backend that is not installed or is blocked makes the bot refuse and say why in the thread; it never falls back to Kiro CLI." : "Agent backend: the harness the channel's agent runs on, for new threads. On this gateway a backend that cannot run falls back to Kiro CLI.",
  botLeft: "bot is no longer in the channel",
  unbind: "Unbind",
  unbindConfirm: (e) => `Remove the configuration of #${e}? The bot has left this channel. Its agent, workspace and memory are kept.`,
  openConfirm: (e) => `Open #${e} to EVERY member of the channel (not guests or people from another workspace)? They can only read files in this channel's workspace.`,
  openToggle: (e) => `Open #${e} to every channel member`,
  workspaceOf: (e) => `Workspace of #${e}`,
  defaultAgent: "(default agent)",
  // people
  peopleUnsupportedTitle: "Members and maintainers",
  peopleUnsupported: "This Kiro Crew gateway only lets the owner use the bot on Slack, so members, maintainers, approved commands and open channels would have no effect and are disabled here. They need per-user Slack access control, which a stock gateway up to Kiro Crew 0.11.1 does not have. The optional gateway patches add it: run gateway-patches/apply.sh on the host that runs the gateway, then restart the gateway.",
  patchesLink: "Gateway patches: what each one adds and how to apply it",
  backendUnsupported: "Agent backend per channel is hidden: this gateway cannot pin a backend per agent. Kiro Crew 0.12.0 can; on 0.9.0 to 0.11.1, gateway patch Set U adds it.",
  membersTitle: "Members",
  membersHelp: [
    "May talk to the bot in every channel it is in, read-only: they can read files in that channel's workspace (not .env, keys, .git/…), cannot edit files or run commands.",
    "No DMs, no clicking the bot's buttons, no spawn/cron/sending messages.",
    "People outside this list can still talk in a channel whose Open switch is on, with the same read-only rights."
  ],
  ownerBadge: "owner · full access",
  addMemberLabel: "Slack user ID to add",
  addMemberPlaceholder: "Slack user ID, e.g. U0XXXXXXXXX",
  addMember: "Add member",
  memberIdHint: "To get an ID: open the person's Slack profile → ⋮ → Copy member ID.",
  removeMemberConfirm: (e) => `Remove ${e} from the members? They also lose maintainer rights in every channel.`,
  savedLive: "Saved, effective immediately.",
  savedNeedsRestart: "Saved. The gateway did not hot-apply it; restart it to take effect.",
  maintainersTitle: "Maintainers per channel",
  maintainersHelpConfined: [
    "A maintainer has full power INSIDE the channel's workspace: edit files, run any command, deploy. The agent process of that channel runs in an OS sandbox, so other workspaces and the owner's secrets do not exist for it.",
    "In other channels they are a plain member. They must be a member first.",
    "Whatever they need to deploy (scoped tokens, deploy keys) the owner puts into the workspace itself."
  ],
  maintainersHelp: [
    "A maintainer can edit files in that channel's workspace (not .git/, .kiro/, .env*, keys, build config) and run the approved commands. In other channels they are a plain member. They must be a member first.",
    'A command they are not allowed yet: the bot asks the owner on Slack (Allow once / Allow this turn / Always allow / Deny). "Always allow" shows up here.',
    "Extra programs are still path-checked (inside the workspace, never a secret file). Shells, python/node, curl, npm… and package installs or remote databases can never be approved."
  ],
  noWorkspace: "(no workspace yet)",
  noMaintainer: "No maintainer",
  removeMaintainer: (e) => `Remove maintainer ${e}`,
  rulesSummary: (e, i, d) => `${e} commands · ${i} programs ${d ? "▴" : "▾"}`,
  addMaintainerLabel: (e) => `Add a maintainer to #${e}`,
  addMaintainer: "Add maintainer…",
  noMoreMembers: "No member left",
  maintainersSaved: "Maintainers saved, effective immediately.",
  commandsHelp: "Approved commands — a maintainer runs them without asking:",
  deployConfirm: "Deploy runs against PRODUCTION with your cloud account. Let maintainers deploy on their own?",
  saveCommands: "Save commands",
  commandsSaved: "Approved commands saved, effective immediately.",
  programsHelp: "Extra approved programs:",
  programsPlaceholder: "e.g. sed, jq",
  addProgramLabel: (e) => `Add a program to #${e}`,
  removeProgram: (e) => `Remove program ${e}`,
  programsSaved: "Approved programs saved.",
  // settings
  settingsTitle: "Automatic onboarding",
  detectMode: "Detection mode",
  workspaceRoot: "Workspace root directory",
  defaultActivation: "Default activation",
  defaultFollow: "Default thread_follow",
  ownerMember: "Only when the owner is in the channel",
  dedicatedMemory: "Private memory per channel",
  repoWatch: "Watch the channel's GitHub repositories",
  repoWatchSecs: "Repository check interval (seconds)",
  pollSecs: "Poll interval (seconds, 60–3600)",
  saveSettings: "Save settings",
  modeHelp: "auto: create the agent as soon as the bot joins a new channel, then DM you. notify: DM only. off: no background polling.",
  // auto-continue
  autoTitle: "Auto-continue",
  autoHelp: [
    'When a thread goes quiet, the bot sends one "[auto-resume]" message so the agent carries on. Applies at the next detector run, no restart.',
    "Never resumed: backend errors. Per channel, at most the daily limit of nudges, one per hour per thread."
  ],
  autoMasterAria: (e) => `Auto-continue in #${e}`,
  autoStall: "Stalled",
  autoPipeline: "Waiting on pipeline",
  autoChoice: "Waiting for your choice",
  autoChoiceWarn: "The agent then picks the recommended option on its own. Never for merge, deploy to production, deleting data, money, credentials or anything irreversible: it stops and waits.",
  autoIdle: "Idle (min)",
  autoIdleAria: (e) => `Minutes of silence before auto-continue in #${e} (5–240)`,
  autoCap: "Daily limit",
  autoCapAria: (e) => `Auto-continues per thread per day in #${e} (1–10)`,
  autoSaved: (e) => `Auto-continue of #${e} saved, applies at the next detector run.`
}, z = {
  subtitle: "Mỗi Slack channel một agent, workspace và memory riêng",
  refresh: "Làm mới",
  saving: "Đang lưu…",
  creating: "Đang tạo…",
  save: "Lưu",
  add: "Thêm",
  remove: "Gỡ",
  statConfigured: "Đã cấu hình",
  statPending: "Chờ onboard",
  statOpen: "Channel mở",
  statMode: "Chế độ",
  slackError: "Không đọc được danh sách channel từ Slack: ",
  rolesError: "File vai trò lỗi, không ghi đè: ",
  pendingTitle: "Chờ onboard",
  pendingEmptyTitle: "Không có channel nào đang chờ",
  pendingEmptySub: "Thêm bot vào một channel mới để nó xuất hiện ở đây.",
  pendingPlan: (e, i, d) => `→ agent ${e}, workspace ${i}/${e}, ${d ? "memory riêng" : "memory chung"}`,
  configuredTitle: "Channel đã cấu hình",
  openHelp: "Mở: mọi thành viên của channel (không gồm guest và người ngoài workspace) chat được với bot ở channel đó, quyền chỉ đọc, kể cả khi không có trong danh sách Member.",
  colOpen: "Mở",
  colBackend: "Agent backend",
  backendInherit: (e) => `Mặc định gateway (${e})`,
  backendMissing: " (chưa cài)",
  backendUnusable: " (không dùng được)",
  backendAria: (e) => `Backend của agent ${e}`,
  backendConfirm: (e, i, d) => [
    `Chuyển agent ${e} sang backend ${i}?`,
    "Chỉ áp dụng cho thread mới; thread đang chạy giữ backend cũ.",
    "Mọi channel dùng chung agent này đều đổi theo.",
    ...d ? ["Channel này có maintainer: rule của maintainer mới được kiểm thử kỹ trên Claude."] : []
  ].join(`
`),
  backendSaved: (e, i, d) => `Agent ${e} → ${i}. Áp dụng cho thread mới${d ? `; đổi luôn ${d} channel khác dùng chung agent này` : ""}.`,
  backendHelp: (e) => e ? "Agent backend: harness mà agent của channel chạy trên, áp dụng cho thread mới. Backend chưa cài hoặc bị chặn thì bot từ chối chạy và báo lý do trong thread, không tự chuyển sang Kiro CLI." : "Agent backend: harness mà agent của channel chạy trên, áp dụng cho thread mới. Trên gateway này, backend không chạy được sẽ tự chuyển sang Kiro CLI.",
  botLeft: "bot không còn trong channel",
  unbind: "Gỡ",
  unbindConfirm: (e) => `Gỡ cấu hình của #${e}? Bot đã rời channel này. Agent, workspace và memory được giữ nguyên.`,
  openConfirm: (e) => `Mở #${e} cho MỌI thành viên của channel (không gồm guest và người ngoài workspace) chat với bot? Họ chỉ đọc được file trong workspace của channel này.`,
  openToggle: (e) => `Mở #${e} cho mọi thành viên channel`,
  workspaceOf: (e) => `Workspace của #${e}`,
  peopleUnsupportedTitle: "Member và maintainer",
  peopleUnsupported: "Gateway Kiro Crew này chỉ cho owner dùng bot trên Slack, nên member, maintainer, lệnh được duyệt và channel mở sẽ không có tác dụng và bị tắt ở đây. Cần kiểm soát truy cập Slack theo từng người, mà gateway gốc tới Kiro Crew 0.11.1 chưa có. Bộ patch gateway (tuỳ chọn) bổ sung việc này: chạy gateway-patches/apply.sh trên máy chạy gateway rồi restart gateway.",
  patchesLink: "Patch gateway: mỗi set thêm gì và cách áp dụng",
  backendUnsupported: "Cột Agent backend đang ẩn: gateway này chưa cho chọn backend theo từng agent. Kiro Crew 0.12.0 đã có; trên 0.9.0 tới 0.11.1, patch gateway Set U bổ sung việc này.",
  membersTitle: "Member",
  membersHelp: [
    "Chat được với bot ở mọi channel bot có mặt, nhưng chỉ đọc: đọc file trong workspace của channel đó (trừ .env, khoá, .git/…), không sửa file, không chạy lệnh.",
    "Không DM, không bấm nút của bot, không spawn/cron/gửi tin.",
    "Người ngoài danh sách vẫn chat được ở channel bật cột Mở, với cùng quyền chỉ đọc."
  ],
  ownerBadge: "owner · toàn quyền",
  addMemberLabel: "Slack user ID cần thêm",
  addMemberPlaceholder: "Slack user ID, ví dụ U0XXXXXXXXX",
  addMember: "Thêm member",
  memberIdHint: "Lấy ID: mở profile người đó trên Slack → ⋮ → Copy member ID.",
  removeMemberConfirm: (e) => `Gỡ ${e} khỏi danh sách member? Người này cũng mất quyền maintainer ở mọi channel.`,
  savedLive: "Đã lưu, có hiệu lực ngay.",
  savedNeedsRestart: "Đã lưu. Gateway chưa nhận nóng — cần restart để áp dụng.",
  maintainersTitle: "Maintainer theo channel",
  maintainersHelpConfined: [
    "Maintainer toàn quyền TRONG workspace của channel: sửa file, chạy mọi lệnh, deploy. Process agent của channel đó chạy trong sandbox của hệ điều hành, nên workspace khác và bí mật của owner không tồn tại với nó.",
    "Ở channel khác họ chỉ là member. Phải là member trước.",
    "Thứ cần để deploy (token phạm vi hẹp, deploy key) owner đặt vào chính workspace đó."
  ],
  maintainersHelp: [
    "Maintainer sửa được file trong workspace của channel đó (trừ .git/, .kiro/, .env*, khoá, file cấu hình build) và chạy các lệnh đã duyệt. Ở channel khác họ chỉ là member. Phải là member trước.",
    "Lệnh chưa có quyền: bot hỏi owner trên Slack (Cho phép 1 lần / Cho phép cả lượt này / Luôn cho phép / Từ chối). «Luôn cho phép» hiện ở đây.",
    "Chương trình duyệt thêm vẫn bị kiểm đường dẫn (trong workspace, không phải file bí mật). Shell, python/node, curl, npm… và npm install, DB remote không bao giờ duyệt được."
  ],
  noWorkspace: "(chưa có workspace)",
  noMaintainer: "Chưa có maintainer",
  removeMaintainer: (e) => `Gỡ maintainer ${e}`,
  rulesSummary: (e, i, d) => `${e} lệnh · ${i} chương trình ${d ? "▴" : "▾"}`,
  addMaintainerLabel: (e) => `Thêm maintainer cho #${e}`,
  addMaintainer: "Thêm maintainer…",
  noMoreMembers: "Không còn member",
  maintainersSaved: "Đã lưu maintainer, có hiệu lực ngay.",
  commandsHelp: "Lệnh được duyệt — maintainer chạy không cần hỏi:",
  deployConfirm: "Deploy chạy lên PRODUCTION bằng tài khoản cloud của bạn. Cho phép maintainer tự deploy?",
  saveCommands: "Lưu lệnh",
  commandsSaved: "Đã lưu lệnh được duyệt, có hiệu lực ngay.",
  programsHelp: "Chương trình được duyệt thêm:",
  programsPlaceholder: "vd: sed, jq",
  addProgramLabel: (e) => `Thêm chương trình cho #${e}`,
  removeProgram: (e) => `Gỡ chương trình ${e}`,
  programsSaved: "Đã lưu chương trình được duyệt.",
  settingsTitle: "Cài đặt tự động",
  detectMode: "Chế độ phát hiện",
  workspaceRoot: "Thư mục gốc workspace",
  defaultActivation: "Activation mặc định",
  defaultFollow: "thread_follow mặc định",
  ownerMember: "Chỉ khi owner ở trong channel",
  dedicatedMemory: "Memory riêng cho mỗi channel",
  repoWatch: "Theo dõi các repo GitHub của channel",
  repoWatchSecs: "Chu kỳ kiểm tra repo (giây)",
  pollSecs: "Chu kỳ quét (giây, 60–3600)",
  saveSettings: "Lưu cài đặt",
  modeHelp: "auto: tự tạo agent khi bot được thêm vào channel mới rồi DM cho bạn. notify: chỉ DM báo. off: tắt quét nền.",
  autoTitle: "Tự tiếp tục",
  autoHelp: [
    'Khi một thread im lặng, bot gửi một tin "[auto-resume]" để agent làm tiếp. Áp dụng ở lần quét kế tiếp, không cần restart.',
    "Không bao giờ tự tiếp tục khi backend lỗi. Mỗi channel có giới hạn số lần mỗi ngày, mỗi thread tối đa một lần mỗi giờ."
  ],
  autoMasterAria: (e) => `Tự tiếp tục ở #${e}`,
  autoStall: "Bị đứng",
  autoPipeline: "Đang chờ pipeline",
  autoChoice: "Đang chờ bạn chọn",
  autoChoiceWarn: "Khi bật, agent tự chọn phương án được khuyến nghị. Không bao giờ áp dụng cho merge, deploy production, xoá dữ liệu, tiền, thông tin xác thực hay việc không thể hoàn tác: các trường hợp đó nó dừng và chờ.",
  autoIdle: "Im lặng (phút)",
  autoIdleAria: (e) => `Số phút im lặng trước khi tự tiếp tục ở #${e} (5–240)`,
  autoCap: "Giới hạn mỗi ngày",
  autoCapAria: (e) => `Số lần tự tiếp tục mỗi thread mỗi ngày ở #${e} (1–10)`,
  autoSaved: (e) => `Đã lưu tự tiếp tục của #${e}, áp dụng ở lần quét kế tiếp.`
};
function Y() {
  return [document.documentElement.lang, ...navigator.languages || [], navigator.language].some((i) => (i || "").toLowerCase().startsWith("vi")) ? "vi" : "en";
}
const a = Y() === "vi" ? { ...U, ...z } : U, x = "/api/apps/slack-channels-onboard", K = "https://github.com/mvn-bachhuynh-dn/slack-channels-onboard/blob/main/gateway-patches/README.md", F = ["mention", "always", "observe", "review", "off"], W = { enabled: !0, stall: !0, pipeline: !0, choice: !1, idle_minutes: 25, daily_cap: 3 }, J = (e, i, d) => Math.min(d, Math.max(i, Math.round(e)));
function R({ value: e, options: i, onChange: d, label: l }) {
  return /* @__PURE__ */ n(
    "select",
    {
      "aria-label": l,
      className: "bg-[var(--bg-input,transparent)] border border-[var(--border)] rounded px-2 py-1 text-sm",
      value: e,
      onChange: (r) => d(r.target.value),
      children: i.map((r) => /* @__PURE__ */ n("option", { value: r, children: r }, r))
    }
  );
}
const D = "__inherit__", B = (e) => e || "kiro";
function Q({ row: e, backends: i, hasMaintainers: d, onSaved: l, onError: r }) {
  const g = M(), [c, s] = f(!1), b = e.acp_backend ?? null, u = b === null || i.options.some((p) => p.id === b), v = a.backendInherit(B(i.default)), m = async (p) => {
    const h = p === D ? null : p, k = h === null ? v : B(h), w = e.agent || "";
    if (window.confirm(a.backendConfirm(w, k, d && h !== null && h !== "claude"))) {
      s(!0);
      try {
        const y = await g.put(`${x}/backend`, { channel_id: e.id, acp_backend: h });
        l(a.backendSaved(y.agent, k, y.channels.filter((t) => t !== e.id).length));
      } catch (y) {
        r(String(y));
      } finally {
        s(!1);
      }
    }
  };
  return /* @__PURE__ */ o(
    "select",
    {
      "aria-label": a.backendAria(e.agent || ""),
      className: "bg-[var(--bg-input,transparent)] border border-[var(--border)] rounded px-2 py-1 text-sm",
      value: b === null ? D : b,
      disabled: c || !e.agent,
      onChange: (p) => {
        m(p.target.value);
      },
      children: [
        /* @__PURE__ */ n("option", { value: D, children: v }),
        i.options.map((p) => /* @__PURE__ */ o("option", { value: p.id, disabled: p.installed === "missing", children: [
          p.label,
          p.installed === "missing" ? a.backendMissing : ""
        ] }, p.id || "kiro")),
        !u && b !== null && /* @__PURE__ */ o("option", { value: b, children: [
          B(b),
          a.backendUnusable
        ] })
      ]
    }
  );
}
function Z({ row: e, open: i, canOpen: d, backends: l, hasMaintainers: r, onSaved: g, onNotice: c, onError: s }) {
  const b = M(), [u, v] = f(e.workspace_dir || ""), [m, p] = f(e.activation || "mention"), [h, k] = f(e.thread_follow ?? !0), [w, y] = f(!1), t = u !== (e.workspace_dir || "") || m !== e.activation || h !== e.thread_follow, N = async () => {
    y(!0);
    try {
      await b.post(`${x}/reconfigure`, {
        channel_id: e.id,
        workspace_dir: u !== (e.workspace_dir || "") ? u : void 0,
        activation: m !== e.activation ? m : void 0,
        thread_follow: h !== e.thread_follow ? h : void 0
      }), g();
    } catch (C) {
      s(String(C));
    } finally {
      y(!1);
    }
  }, $ = async (C) => {
    if (!(C && !window.confirm(a.openConfirm(e.name || e.id)))) {
      y(!0);
      try {
        await b.put(`${x}/open`, { channel_id: e.id, open: C }), g();
      } catch (L) {
        s(String(L));
      } finally {
        y(!1);
      }
    }
  }, O = async () => {
    if (window.confirm(a.unbindConfirm(e.name || e.id))) {
      y(!0);
      try {
        await b.post(`${x}/unbind`, { channel_id: e.id }), g();
      } catch (C) {
        s(String(C));
      } finally {
        y(!1);
      }
    }
  };
  return /* @__PURE__ */ o("tr", { className: "border-t border-[var(--border)] align-top", "data-testid": `row-${e.id}`, children: [
    /* @__PURE__ */ o("td", { className: "py-2 pr-3", children: [
      /* @__PURE__ */ o("div", { className: "font-medium", children: [
        "#",
        e.name || e.id
      ] }),
      /* @__PURE__ */ n("div", { className: "text-xs text-muted", children: e.id }),
      !e.bot_member && /* @__PURE__ */ o("div", { className: "mt-1 flex items-center gap-2", children: [
        /* @__PURE__ */ n(E, { variant: "warn", children: a.botLeft }),
        /* @__PURE__ */ n(_, { danger: !0, disabled: w, onClick: O, children: a.unbind })
      ] })
    ] }),
    /* @__PURE__ */ o("td", { className: "py-2 pr-3", children: [
      /* @__PURE__ */ n("div", { className: "font-mono text-sm whitespace-nowrap", children: e.agent || a.defaultAgent }),
      /* @__PURE__ */ o("div", { className: "text-xs text-muted", children: [
        "memory: ",
        e.memory_store || "—"
      ] })
    ] }),
    (l == null ? void 0 : l.supported) && /* @__PURE__ */ n("td", { className: "py-2 pr-3", children: /* @__PURE__ */ n(Q, { row: e, backends: l, hasMaintainers: r, onSaved: c, onError: s }) }),
    /* @__PURE__ */ n("td", { className: "py-2 pr-3 w-[38%] min-w-[320px]", children: /* @__PURE__ */ n(A, { "aria-label": a.workspaceOf(e.name || e.id), title: u, className: "w-full font-mono text-xs", value: u, onChange: (C) => v(C.target.value), disabled: !e.agent }) }),
    /* @__PURE__ */ n("td", { className: "py-2 pr-3", children: /* @__PURE__ */ n(R, { label: "Activation", value: m, options: F, onChange: p }) }),
    /* @__PURE__ */ n("td", { className: "py-2 pr-3", children: /* @__PURE__ */ n(T, { checked: h, onChange: k, label: "thread_follow" }) }),
    d && /* @__PURE__ */ n("td", { className: "py-2 pr-3", children: /* @__PURE__ */ n(T, { checked: i, onChange: (C) => {
      $(C);
    }, label: a.openToggle(e.name || e.id) }) }),
    /* @__PURE__ */ n("td", { className: "py-2 w-[72px]", children: t && /* @__PURE__ */ n(_, { primary: !0, disabled: w, onClick: N, children: w ? a.saving : a.save }) })
  ] });
}
function ee({ row: e, settings: i, onDone: d, onError: l }) {
  const r = M(), [g, c] = f(!1), s = async () => {
    c(!0);
    try {
      await r.post(`${x}/onboard`, { channel_id: e.id, channel_name: e.name }), d();
    } catch (b) {
      l(String(b));
    } finally {
      c(!1);
    }
  };
  return /* @__PURE__ */ o("tr", { className: "border-t border-[var(--border)]", "data-testid": `pending-${e.id}`, children: [
    /* @__PURE__ */ o("td", { className: "py-2 pr-3", children: [
      /* @__PURE__ */ o("div", { className: "font-medium", children: [
        "#",
        e.name || e.id
      ] }),
      /* @__PURE__ */ n("div", { className: "text-xs text-muted", children: e.id })
    ] }),
    /* @__PURE__ */ n("td", { className: "py-2 pr-3 text-sm text-muted", children: /* @__PURE__ */ n("span", { className: "font-mono", children: a.pendingPlan(e.name || e.id, i.workspace_root, i.dedicated_memory) }) }),
    /* @__PURE__ */ n("td", { className: "py-2", children: /* @__PURE__ */ n(_, { primary: !0, disabled: g, onClick: s, children: g ? a.creating : "Onboard" }) })
  ] });
}
const ne = { members: !1, maintainers: !1, commands: !1, programs: !1, open_channel: !1, confinement: !1, any: !1 }, P = (e, i) => e && (e.display || e.name) || i;
function ae({ people: e, onSaved: i, onError: d }) {
  const l = M(), [r, g] = f(""), [c, s] = f(!1), b = async (m) => {
    s(!0);
    try {
      const p = await l.put(`${x}/members`, { members: m.map(({ slack_id: h, name: k }) => ({ slack_id: h, name: k })) });
      i(p.hot_applied ? a.savedLive : a.savedNeedsRestart);
    } catch (p) {
      d(String(p));
    } finally {
      s(!1);
    }
  }, u = async () => {
    const m = r.trim().toUpperCase();
    if (m) {
      s(!0);
      try {
        const p = await l.post(`${x}/resolve-user`, { slack_id: m });
        g(""), await b([...e.members, { slack_id: p.slack_id, name: p.name }]);
      } catch (p) {
        d(String(p)), s(!1);
      }
    }
  }, v = (m) => {
    const p = e.members.find((h) => h.slack_id === m);
    window.confirm(a.removeMemberConfirm(P(p, m))) && b(e.members.filter((h) => h.slack_id !== m));
  };
  return /* @__PURE__ */ o(S, { children: [
    /* @__PURE__ */ n(I, { children: a.membersTitle }),
    /* @__PURE__ */ n("ul", { className: "text-xs text-muted mb-2 list-disc pl-5 space-y-0.5", children: a.membersHelp.map((m) => /* @__PURE__ */ n("li", { children: m }, m)) }),
    /* @__PURE__ */ n("table", { className: "w-full text-left text-sm", children: /* @__PURE__ */ o("tbody", { children: [
      /* @__PURE__ */ o("tr", { className: "border-t border-[var(--border)]", children: [
        /* @__PURE__ */ n("td", { className: "py-2 pr-3", children: e.owner.display || e.owner.slack_id }),
        /* @__PURE__ */ n("td", { className: "py-2 pr-3 font-mono text-xs text-muted", children: e.owner.slack_id }),
        /* @__PURE__ */ n("td", { className: "py-2", children: /* @__PURE__ */ n(E, { variant: "ok", children: a.ownerBadge }) })
      ] }),
      e.members.map((m) => /* @__PURE__ */ o("tr", { className: "border-t border-[var(--border)]", "data-testid": `member-${m.slack_id}`, children: [
        /* @__PURE__ */ n("td", { className: "py-2 pr-3", children: P(m, m.slack_id) }),
        /* @__PURE__ */ n("td", { className: "py-2 pr-3 font-mono text-xs text-muted", children: m.slack_id }),
        /* @__PURE__ */ n("td", { className: "py-2", children: /* @__PURE__ */ n(_, { disabled: c, onClick: () => v(m.slack_id), children: a.remove }) })
      ] }, m.slack_id))
    ] }) }),
    /* @__PURE__ */ o("div", { className: "mt-3 flex gap-2 items-center", children: [
      /* @__PURE__ */ n(A, { "aria-label": a.addMemberLabel, placeholder: a.addMemberPlaceholder, value: r, onChange: (m) => g(m.target.value) }),
      /* @__PURE__ */ n(_, { primary: !!r.trim(), disabled: c || !r.trim(), onClick: u, children: c ? a.saving : a.addMember })
    ] }),
    /* @__PURE__ */ n("p", { className: "text-xs text-muted mt-2", children: a.memberIdHint })
  ] });
}
function te({ ch: e, members: i, catalog: d, caps: l, onSaved: r, onError: g }) {
  const c = M(), [s, b] = f(!1), [u, v] = f(""), [m, p] = f(!1), h = new Map(i.map((t) => [t.slack_id, t])), k = i.filter((t) => !e.maintainers.includes(t.slack_id)), w = e.commands.length > 0 || e.programs.length > 0, y = async (t) => {
    b(!0);
    try {
      await c.put(`${x}/maintainers`, { channel_id: e.id, maintainers: t }), r(a.maintainersSaved);
    } catch (N) {
      g(String(N));
    } finally {
      b(!1);
    }
  };
  return /* @__PURE__ */ o("div", { className: "border-t border-[var(--border)] py-2", "data-testid": `maint-${e.id}`, children: [
    /* @__PURE__ */ o("div", { className: "flex flex-wrap items-center gap-x-4 gap-y-2", children: [
      /* @__PURE__ */ o("div", { className: "min-w-[180px]", children: [
        /* @__PURE__ */ o("div", { className: "font-medium", children: [
          "#",
          e.name || e.id
        ] }),
        /* @__PURE__ */ n("div", { className: "text-xs text-muted font-mono truncate max-w-[260px]", title: e.workspace_dir, children: e.workspace_dir || a.noWorkspace })
      ] }),
      /* @__PURE__ */ o("div", { className: "flex flex-wrap gap-1 flex-1 min-w-[160px]", children: [
        e.maintainers.map((t) => /* @__PURE__ */ o("span", { className: "inline-flex items-center gap-1", children: [
          /* @__PURE__ */ n(E, { variant: "aim", children: P(h.get(t), t) }),
          /* @__PURE__ */ n(
            "button",
            {
              type: "button",
              "aria-label": a.removeMaintainer(P(h.get(t), t)),
              className: "text-xs text-muted hover:text-danger",
              disabled: s,
              onClick: () => y(e.maintainers.filter((N) => N !== t)),
              children: "✕"
            }
          )
        ] }, t)),
        e.maintainers.length === 0 && /* @__PURE__ */ n("span", { className: "text-xs text-muted", children: a.noMaintainer })
      ] }),
      l.commands && (e.maintainers.length > 0 || w) && /* @__PURE__ */ n(
        "button",
        {
          type: "button",
          className: "text-xs text-accent hover:underline",
          "aria-expanded": m,
          onClick: () => p((t) => !t),
          "data-testid": `maint-toggle-${e.id}`,
          children: a.rulesSummary(e.commands.length, e.programs.length, m)
        }
      ),
      /* @__PURE__ */ o("div", { className: "flex gap-2 items-center", children: [
        /* @__PURE__ */ o(
          "select",
          {
            "aria-label": a.addMaintainerLabel(e.name || e.id),
            className: "bg-[var(--bg-input,transparent)] border border-[var(--border)] rounded px-2 py-1 text-sm",
            value: u,
            onChange: (t) => v(t.target.value),
            disabled: s || k.length === 0 || !e.workspace_dir,
            children: [
              /* @__PURE__ */ n("option", { value: "", children: k.length ? a.addMaintainer : a.noMoreMembers }),
              k.map((t) => /* @__PURE__ */ n("option", { value: t.slack_id, children: P(t, t.slack_id) }, t.slack_id))
            ]
          }
        ),
        u && /* @__PURE__ */ n(_, { primary: !0, disabled: s, onClick: () => {
          y([...e.maintainers, u]), v("");
        }, children: a.add })
      ] })
    ] }),
    m && l.commands && /* @__PURE__ */ n(ie, { ch: e, catalog: d, caps: l, onSaved: r, onError: g })
  ] });
}
function ie({ ch: e, catalog: i, caps: d, onSaved: l, onError: r }) {
  const g = M(), [c, s] = f(e.commands), [b, u] = f(!1), v = c.slice().sort().join(",") !== e.commands.slice().sort().join(","), m = (h, k) => s((w) => k ? [...w.filter((y) => y !== h), h] : w.filter((y) => y !== h)), p = async () => {
    if (!(c.includes("deploy") && !e.commands.includes("deploy") && !window.confirm(a.deployConfirm))) {
      u(!0);
      try {
        await g.put(`${x}/commands`, { channel_id: e.id, commands: c }), l(a.commandsSaved);
      } catch (h) {
        r(String(h));
      } finally {
        u(!1);
      }
    }
  };
  return /* @__PURE__ */ o("div", { className: "mt-2 ml-2 pl-3 border-l-2 border-[var(--border)]", "data-testid": `cmds-${e.id}`, children: [
    /* @__PURE__ */ n("div", { className: "text-xs text-muted mb-1", children: a.commandsHelp }),
    /* @__PURE__ */ n("div", { className: "flex flex-wrap gap-x-4 gap-y-1", children: i.map((h) => /* @__PURE__ */ o("label", { className: "inline-flex items-center gap-1 text-sm", title: h.example, children: [
      /* @__PURE__ */ n("input", { type: "checkbox", checked: c.includes(h.id), disabled: b, onChange: (k) => m(h.id, k.target.checked) }),
      h.label
    ] }, h.id)) }),
    v && /* @__PURE__ */ n("div", { className: "mt-2", children: /* @__PURE__ */ n(_, { primary: !0, disabled: b, onClick: p, children: b ? a.saving : a.saveCommands }) }),
    d.programs && /* @__PURE__ */ n(re, { ch: e, onSaved: l, onError: r })
  ] });
}
function re({ ch: e, onSaved: i, onError: d }) {
  const l = M(), [r, g] = f(""), [c, s] = f(!1), b = async (u) => {
    s(!0);
    try {
      await l.put(`${x}/programs`, { channel_id: e.id, programs: u }), i(a.programsSaved);
    } catch (v) {
      d(String(v));
    } finally {
      s(!1);
    }
  };
  return /* @__PURE__ */ o("div", { className: "mt-3", children: [
    /* @__PURE__ */ n("div", { className: "text-xs text-muted mb-1", children: a.programsHelp }),
    /* @__PURE__ */ o("div", { className: "flex flex-wrap gap-2 items-center", children: [
      e.programs.map((u) => /* @__PURE__ */ o("span", { className: "inline-flex items-center gap-1", children: [
        /* @__PURE__ */ n(E, { variant: "aim", children: u }),
        /* @__PURE__ */ n(
          "button",
          {
            type: "button",
            "aria-label": a.removeProgram(u),
            className: "text-xs text-muted hover:text-danger",
            disabled: c,
            onClick: () => {
              b(e.programs.filter((v) => v !== u));
            },
            children: "✕"
          }
        )
      ] }, u)),
      /* @__PURE__ */ n(A, { "aria-label": a.addProgramLabel(e.name || e.id), placeholder: a.programsPlaceholder, className: "max-w-[220px]", value: r, onChange: (u) => g(u.target.value) }),
      r.trim() && /* @__PURE__ */ n(_, { primary: !0, disabled: c, onClick: () => {
        const u = r.trim();
        g(""), b([...e.programs, u]);
      }, children: a.add })
    ] })
  ] });
}
function le({ people: e, caps: i, onSaved: d, onError: l }) {
  const r = (c) => c.maintainers.length ? 0 : c.commands.length || c.programs.length ? 1 : 2, g = [...e.channels].sort((c, s) => r(c) - r(s));
  return /* @__PURE__ */ o(S, { children: [
    /* @__PURE__ */ n(I, { children: a.maintainersTitle }),
    /* @__PURE__ */ n("ul", { className: "text-xs text-muted mb-2 list-disc pl-5 space-y-0.5", children: (i.confinement ? a.maintainersHelpConfined : a.maintainersHelp).map((c) => /* @__PURE__ */ n("li", { children: c }, c)) }),
    /* @__PURE__ */ n("div", { className: "text-sm", children: g.map((c) => /* @__PURE__ */ n(
      te,
      {
        ch: c,
        members: e.members,
        catalog: e.command_catalog,
        caps: i,
        onSaved: d,
        onError: l
      },
      `${c.id}:${c.maintainers.join(",")}:${c.commands.join(",")}:${c.programs.join(",")}`
    )) }),
    /* @__PURE__ */ n("p", { className: "text-xs text-muted mt-2 font-mono", children: e.roles_path })
  ] });
}
function oe({ row: e, onSaved: i, onError: d }) {
  const l = M(), [r, g] = f(e.autocontinue ?? W), [c, s] = f(String((e.autocontinue ?? W).idle_minutes)), [b, u] = f(String((e.autocontinue ?? W).daily_cap)), [v, m] = f(!1), p = e.name || e.id, h = (t) => {
    g(t), s(String(t.idle_minutes)), u(String(t.daily_cap));
  }, k = async (t) => {
    const N = r;
    h({ ...r, ...t }), m(!0);
    try {
      const $ = await l.put(`${x}/autocontinue`, { channel_id: e.id, autocontinue: t });
      h($.autocontinue), i(a.autoSaved(p));
    } catch ($) {
      h(N), d(String($));
    } finally {
      m(!1);
    }
  }, w = (t, N, $, O) => {
    const C = Number(N);
    if (N.trim() === "" || !Number.isFinite(C)) {
      h(r);
      return;
    }
    const L = J(C, $, O);
    if (L === r[t]) {
      h(r);
      return;
    }
    k({ [t]: L });
  }, y = [["stall", a.autoStall], ["pipeline", a.autoPipeline], ["choice", a.autoChoice]];
  return /* @__PURE__ */ o("div", { className: "border-t border-[var(--border)] py-2", "data-testid": `auto-${e.id}`, children: [
    /* @__PURE__ */ o("div", { className: "flex flex-wrap items-center gap-x-4 gap-y-2", children: [
      /* @__PURE__ */ o("div", { className: "min-w-[180px] font-medium", children: [
        "#",
        p
      ] }),
      /* @__PURE__ */ n(T, { checked: r.enabled, onChange: (t) => {
        v || k({ enabled: t });
      }, label: a.autoMasterAria(p) }),
      r.enabled && /* @__PURE__ */ o(X, { children: [
        y.map(([t, N]) => /* @__PURE__ */ o("label", { className: "inline-flex items-center gap-1 text-sm", children: [
          /* @__PURE__ */ n("input", { type: "checkbox", checked: r[t], disabled: v, onChange: ($) => {
            k({ [t]: $.target.checked });
          } }),
          N
        ] }, t)),
        /* @__PURE__ */ o("label", { className: "inline-flex items-center gap-1 text-sm", children: [
          a.autoIdle,
          /* @__PURE__ */ n(
            A,
            {
              type: "number",
              min: 5,
              max: 240,
              className: "w-[80px]",
              "aria-label": a.autoIdleAria(p),
              value: c,
              disabled: v,
              onChange: (t) => s(t.target.value),
              onBlur: () => w("idle_minutes", c, 5, 240),
              onKeyDown: (t) => {
                t.key === "Enter" && w("idle_minutes", c, 5, 240);
              }
            }
          )
        ] }),
        /* @__PURE__ */ o("label", { className: "inline-flex items-center gap-1 text-sm", children: [
          a.autoCap,
          /* @__PURE__ */ n(
            A,
            {
              type: "number",
              min: 1,
              max: 10,
              className: "w-[70px]",
              "aria-label": a.autoCapAria(p),
              value: b,
              disabled: v,
              onChange: (t) => u(t.target.value),
              onBlur: () => w("daily_cap", b, 1, 10),
              onKeyDown: (t) => {
                t.key === "Enter" && w("daily_cap", b, 1, 10);
              }
            }
          )
        ] })
      ] })
    ] }),
    r.enabled && r.choice && /* @__PURE__ */ n("p", { className: "text-xs text-warn mt-1", role: "note", children: a.autoChoiceWarn })
  ] });
}
function ce({ rows: e, onSaved: i, onError: d }) {
  return e.length === 0 ? null : /* @__PURE__ */ o(S, { children: [
    /* @__PURE__ */ n(I, { children: a.autoTitle }),
    /* @__PURE__ */ n("ul", { className: "text-xs text-muted mb-2 list-disc pl-5 space-y-0.5", children: a.autoHelp.map((l) => /* @__PURE__ */ n("li", { children: l }, l)) }),
    /* @__PURE__ */ n("div", { className: "text-sm", children: e.map((l) => /* @__PURE__ */ n(oe, { row: l, onSaved: i, onError: d }, l.id)) })
  ] });
}
function se({ settings: e, onSaved: i, onError: d }) {
  const l = M(), [r, g] = f(e);
  q(() => g(e), [e]);
  const c = async () => {
    try {
      await l.put(`${x}/settings`, r), i();
    } catch (s) {
      d(String(s));
    }
  };
  return /* @__PURE__ */ o(S, { children: [
    /* @__PURE__ */ n(I, { children: a.settingsTitle }),
    /* @__PURE__ */ o("div", { className: "grid gap-3 text-sm grid-cols-[180px_1fr] items-center", children: [
      /* @__PURE__ */ n("label", { htmlFor: "co-mode", children: a.detectMode }),
      /* @__PURE__ */ n(R, { label: a.detectMode, value: r.mode, options: ["auto", "notify", "off"], onChange: (s) => g({ ...r, mode: s }) }),
      /* @__PURE__ */ n("label", { htmlFor: "co-root", children: a.workspaceRoot }),
      /* @__PURE__ */ n(A, { id: "co-root", value: r.workspace_root, onChange: (s) => g({ ...r, workspace_root: s.target.value }) }),
      /* @__PURE__ */ n("span", { children: a.defaultActivation }),
      /* @__PURE__ */ n(R, { label: a.defaultActivation, value: r.activation, options: F, onChange: (s) => g({ ...r, activation: s }) }),
      /* @__PURE__ */ n("span", { children: a.defaultFollow }),
      /* @__PURE__ */ n(T, { checked: r.thread_follow, onChange: (s) => g({ ...r, thread_follow: s }), label: a.defaultFollow }),
      /* @__PURE__ */ n("span", { children: a.ownerMember }),
      /* @__PURE__ */ n(T, { checked: r.require_owner_member, onChange: (s) => g({ ...r, require_owner_member: s }), label: a.ownerMember }),
      /* @__PURE__ */ n("span", { children: a.dedicatedMemory }),
      /* @__PURE__ */ n(T, { checked: r.dedicated_memory, onChange: (s) => g({ ...r, dedicated_memory: s }), label: a.dedicatedMemory }),
      /* @__PURE__ */ n("span", { children: a.repoWatch }),
      /* @__PURE__ */ n(T, { checked: r.repo_watch, onChange: (s) => g({ ...r, repo_watch: s }), label: a.repoWatch }),
      /* @__PURE__ */ n("label", { htmlFor: "co-watch", children: a.repoWatchSecs }),
      /* @__PURE__ */ n(A, { id: "co-watch", type: "number", min: 600, max: 86400, value: r.repo_watch_secs, onChange: (s) => g({ ...r, repo_watch_secs: Number(s.target.value) }) }),
      /* @__PURE__ */ n("label", { htmlFor: "co-poll", children: a.pollSecs }),
      /* @__PURE__ */ n(A, { id: "co-poll", type: "number", min: 60, max: 3600, value: r.poll_secs, onChange: (s) => g({ ...r, poll_secs: Number(s.target.value) }) })
    ] }),
    /* @__PURE__ */ n("div", { className: "mt-3", children: /* @__PURE__ */ n(_, { primary: !0, onClick: c, children: a.saveSettings }) }),
    /* @__PURE__ */ n("p", { className: "text-xs text-muted mt-2", children: a.modeHelp })
  ] });
}
function ue() {
  const e = M(), [i, d] = f(null), [l, r] = f(null), [g, c] = f(""), [s, b] = f(""), u = V(() => {
    c(""), e.get(`${x}/channels`).then(d).catch((t) => c(String(t))), e.get(`${x}/people`).then(r).catch((t) => c(String(t)));
  }, []);
  q(() => {
    u();
  }, [u]);
  const v = (t) => {
    b(t), u();
  }, m = (i == null ? void 0 : i.channels.filter((t) => t.configured)) ?? [], p = (i == null ? void 0 : i.channels.filter((t) => !t.configured && t.bot_member && !t.id.startsWith("D"))) ?? [], h = (l == null ? void 0 : l.capabilities) ?? ne, k = new Set(((l == null ? void 0 : l.channels) ?? []).filter((t) => t.open).map((t) => t.id)), w = new Set(((l == null ? void 0 : l.channels) ?? []).filter((t) => t.maintainers.length > 0).map((t) => t.id)), y = i == null ? void 0 : i.backends;
  return /* @__PURE__ */ o(X, { children: [
    /* @__PURE__ */ n(G, { title: "Slack Channels Onboard", subtitle: a.subtitle, actions: /* @__PURE__ */ n(_, { onClick: u, children: a.refresh }) }),
    /* @__PURE__ */ o("div", { className: "px-6 pb-8 overflow-y-auto flex-1 min-h-0 space-y-4", children: [
      g && /* @__PURE__ */ n(S, { children: /* @__PURE__ */ n("div", { role: "alert", className: "text-danger text-sm", children: g }) }),
      s && /* @__PURE__ */ n(S, { children: /* @__PURE__ */ n("div", { role: "status", className: "text-sm", children: s }) }),
      (i == null ? void 0 : i.slack_error) && /* @__PURE__ */ n(S, { children: /* @__PURE__ */ o("div", { role: "alert", className: "text-warn text-sm", children: [
        a.slackError,
        i.slack_error
      ] }) }),
      (l == null ? void 0 : l.roles_error) && /* @__PURE__ */ n(S, { children: /* @__PURE__ */ o("div", { role: "alert", className: "text-danger text-sm", children: [
        a.rolesError,
        l.roles_error
      ] }) }),
      /* @__PURE__ */ o("div", { className: "grid gap-3.5 grid-cols-[repeat(auto-fit,minmax(150px,1fr))]", children: [
        /* @__PURE__ */ n(H, { label: a.statConfigured, value: i ? m.length : null, accent: !0 }),
        /* @__PURE__ */ n(H, { label: a.statPending, value: i ? p.length : null }),
        h.open_channel && /* @__PURE__ */ n(H, { label: a.statOpen, value: l ? k.size : null }),
        /* @__PURE__ */ n(H, { label: a.statMode, value: i ? i.settings.mode : null })
      ] }),
      /* @__PURE__ */ o(S, { children: [
        /* @__PURE__ */ n(I, { children: a.pendingTitle }),
        i && p.length === 0 ? /* @__PURE__ */ n(j, { icon: "✓", title: a.pendingEmptyTitle, subtitle: a.pendingEmptySub }) : /* @__PURE__ */ n("table", { className: "w-full text-left", children: /* @__PURE__ */ n("tbody", { children: p.map((t) => i && /* @__PURE__ */ n(ee, { row: t, settings: i.settings, onDone: u, onError: c }, t.id)) }) })
      ] }),
      /* @__PURE__ */ o(S, { children: [
        /* @__PURE__ */ n(I, { children: a.configuredTitle }),
        h.open_channel && /* @__PURE__ */ n("p", { className: "text-xs text-muted mb-2", children: a.openHelp }),
        (y == null ? void 0 : y.supported) && /* @__PURE__ */ n("p", { className: "text-xs text-muted mb-2", children: a.backendHelp(y.refuses) }),
        y && !y.supported && /* @__PURE__ */ o("p", { className: "text-xs text-muted mb-2", children: [
          a.backendUnsupported,
          " ",
          /* @__PURE__ */ n("a", { href: K, target: "_blank", rel: "noreferrer", className: "underline", children: a.patchesLink })
        ] }),
        /* @__PURE__ */ o("table", { className: "w-full text-left text-sm", children: [
          /* @__PURE__ */ n("thead", { children: /* @__PURE__ */ o("tr", { className: "text-xs text-muted", children: [
            /* @__PURE__ */ n("th", { className: "pb-2 pr-3", children: a.colChannel }),
            /* @__PURE__ */ n("th", { className: "pb-2 pr-3", children: a.colAgent }),
            (y == null ? void 0 : y.supported) && /* @__PURE__ */ n("th", { className: "pb-2 pr-3", children: a.colBackend }),
            /* @__PURE__ */ n("th", { className: "pb-2 pr-3", children: a.colWorkspace }),
            /* @__PURE__ */ n("th", { className: "pb-2 pr-3", children: a.colActivation }),
            /* @__PURE__ */ n("th", { className: "pb-2 pr-3", children: a.colFollow }),
            h.open_channel && /* @__PURE__ */ n("th", { className: "pb-2 pr-3", children: a.colOpen }),
            /* @__PURE__ */ n("th", { className: "pb-2" })
          ] }) }),
          /* @__PURE__ */ n("tbody", { children: m.map((t) => /* @__PURE__ */ n(
            Z,
            {
              row: t,
              open: k.has(t.id),
              canOpen: h.open_channel,
              backends: y,
              hasMaintainers: w.has(t.id),
              onSaved: u,
              onNotice: v,
              onError: c
            },
            `${t.id}:${t.workspace_dir}:${t.activation}:${t.thread_follow}:${k.has(t.id)}:${t.acp_backend ?? D}`
          )) })
        ] })
      ] }),
      /* @__PURE__ */ n(ce, { rows: m, onSaved: b, onError: c }),
      l && !h.any && /* @__PURE__ */ o(S, { children: [
        /* @__PURE__ */ n(I, { children: a.peopleUnsupportedTitle }),
        /* @__PURE__ */ n("p", { className: "text-sm text-muted", children: a.peopleUnsupported }),
        /* @__PURE__ */ n("p", { className: "text-sm mt-2", children: /* @__PURE__ */ n("a", { href: K, target: "_blank", rel: "noreferrer", className: "underline", children: a.patchesLink }) })
      ] }),
      l && h.members && /* @__PURE__ */ n(ae, { people: l, onSaved: v, onError: c }),
      l && h.maintainers && /* @__PURE__ */ n(le, { people: l, caps: h, onSaved: v, onError: c }),
      i && /* @__PURE__ */ n(se, { settings: i.settings, onSaved: u, onError: c })
    ] })
  ] });
}
export {
  ue as default
};
