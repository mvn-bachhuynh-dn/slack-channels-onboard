/**
 * Slack Channels Onboard — one row per Slack channel the bot is in (or has a binding for).
 *
 * Configured rows: edit workspace directory, activation, thread_follow, and the
 * agent's backend (shown only when the gateway reads agents.<name>.acp_backend).
 * Unconfigured rows: one-click Onboard (workspace + agent + private memory + binding).
 * Settings: the background detector mode and defaults for new channels.
 *
 * Everything goes through this app's owner-only routes under
 * /api/apps/slack-channels-onboard, which reuse the gateway's own config writer.
 */
import { useAppApi } from '@kirocrew/app-sdk'
import { Badge, Btn, Card, CardTitle, EmptyState, Input, PageHeader, StatCard, Toggle } from '@kirocrew/app-sdk/ui'
import { useCallback, useEffect, useState } from 'react'
import { t } from './i18n'

const BASE = '/api/apps/slack-channels-onboard'
const PATCHES_URL = 'https://github.com/mvn-bachhuynh-dn/slack-channels-onboard/blob/main/gateway-patches/README.md'
const ACTIVATIONS = ['mention', 'always', 'observe', 'review', 'off'] as const

interface Row {
  id: string
  name: string
  bot_member: boolean
  configured: boolean
  agent?: string
  activation?: string
  thread_follow?: boolean
  workspace?: string
  workspace_dir?: string
  memory_store?: string
  acp_backend?: string | null
  autocontinue?: AutoContinue
}

interface AutoContinue {
  enabled: boolean
  stall: boolean
  pipeline: boolean
  choice: boolean
  idle_minutes: number
  daily_cap: number
}

const AC_DEFAULTS: AutoContinue = { enabled: true, stall: true, pipeline: true, choice: false, idle_minutes: 25, daily_cap: 3 }
const clampInt = (v: number, lo: number, hi: number) => Math.min(hi, Math.max(lo, Math.round(v)))

interface Settings {
  mode: 'auto' | 'notify' | 'off'
  workspace_root: string
  activation: string
  thread_follow: boolean
  require_owner_member: boolean
  dedicated_memory: boolean
  poll_secs: number
  repo_watch: boolean
  repo_watch_secs: number
}

interface BackendOption { id: string; label: string; installed: string }
interface Backends { supported: boolean; options: BackendOption[]; default: string; refuses: boolean }

interface ListResponse {
  channels: Row[]
  backends?: Backends
  settings: Settings
  slack_error: string
}

function Select({ value, options, onChange, label }: { value: string; options: readonly string[]; onChange: (v: string) => void; label: string }) {
  return (
    <select
      aria-label={label}
      className="bg-[var(--bg-input,transparent)] border border-[var(--border)] rounded px-2 py-1 text-sm"
      value={value}
      onChange={(e) => onChange(e.target.value)}
    >
      {options.map((o) => (
        <option key={o} value={o}>{o}</option>
      ))}
    </select>
  )
}

const INHERIT = '__inherit__'
const backendName = (id: string) => id || 'kiro'

function BackendSelect({ row, backends, hasMaintainers, onSaved, onError }: { row: Row; backends: Backends; hasMaintainers: boolean; onSaved: (msg: string) => void; onError: (m: string) => void }) {
  const api = useAppApi()
  const [busy, setBusy] = useState(false)
  const current = row.acp_backend ?? null
  const known = current === null || backends.options.some((o) => o.id === current)
  const inheritLabel = t.backendInherit(backendName(backends.default))

  const change = async (v: string) => {
    const next = v === INHERIT ? null : v
    const name = next === null ? inheritLabel : backendName(next)
    const agent = row.agent || ''
    if (!window.confirm(t.backendConfirm(agent, name, hasMaintainers && next !== null && next !== 'claude'))) return
    setBusy(true)
    try {
      const r = await api.put<{ agent: string; channels: string[] }>(`${BASE}/backend`, { channel_id: row.id, acp_backend: next })
      onSaved(t.backendSaved(r.agent, name, r.channels.filter((c) => c !== row.id).length))
    } catch (e) {
      onError(String(e))
    } finally {
      setBusy(false)
    }
  }

  return (
    <select
      aria-label={t.backendAria(row.agent || '')}
      className="bg-[var(--bg-input,transparent)] border border-[var(--border)] rounded px-2 py-1 text-sm"
      value={current === null ? INHERIT : current}
      disabled={busy || !row.agent}
      onChange={(e) => { void change(e.target.value) }}
    >
      <option value={INHERIT}>{inheritLabel}</option>
      {backends.options.map((o) => (
        <option key={o.id || 'kiro'} value={o.id} disabled={o.installed === 'missing'}>
          {o.label}{o.installed === 'missing' ? t.backendMissing : ''}
        </option>
      ))}
      {!known && current !== null && <option value={current}>{backendName(current)}{t.backendUnusable}</option>}
    </select>
  )
}

function ConfiguredRow({ row, open, canOpen, backends, hasMaintainers, onSaved, onNotice, onError }: { row: Row; open: boolean; canOpen: boolean; backends?: Backends; hasMaintainers: boolean; onSaved: () => void; onNotice: (msg: string) => void; onError: (m: string) => void }) {
  const api = useAppApi()
  const [dir, setDir] = useState(row.workspace_dir || '')
  const [activation, setActivation] = useState(row.activation || 'mention')
  const [follow, setFollow] = useState(row.thread_follow ?? true)
  const [busy, setBusy] = useState(false)
  const dirty = dir !== (row.workspace_dir || '') || activation !== row.activation || follow !== row.thread_follow

  const save = async () => {
    setBusy(true)
    try {
      await api.post(`${BASE}/reconfigure`, {
        channel_id: row.id,
        workspace_dir: dir !== (row.workspace_dir || '') ? dir : undefined,
        activation: activation !== row.activation ? activation : undefined,
        thread_follow: follow !== row.thread_follow ? follow : undefined,
      })
      onSaved()
    } catch (e) {
      onError(String(e))
    } finally {
      setBusy(false)
    }
  }

  const setOpen = async (v: boolean) => {
    if (v && !window.confirm(t.openConfirm(row.name || row.id))) return
    setBusy(true)
    try {
      await api.put(`${BASE}/open`, { channel_id: row.id, open: v })
      onSaved()
    } catch (e) {
      onError(String(e))
    } finally {
      setBusy(false)
    }
  }

  const unbind = async () => {
    if (!window.confirm(t.unbindConfirm(row.name || row.id))) return
    setBusy(true)
    try {
      await api.post(`${BASE}/unbind`, { channel_id: row.id })
      onSaved()
    } catch (e) {
      onError(String(e))
    } finally {
      setBusy(false)
    }
  }

  return (
    <tr className="border-t border-[var(--border)] align-top" data-testid={`row-${row.id}`}>
      <td className="py-2 pr-3">
        <div className="font-medium">#{row.name || row.id}</div>
        <div className="text-xs text-muted">{row.id}</div>
        {!row.bot_member && (
          <div className="mt-1 flex items-center gap-2">
            <Badge variant="warn">{t.botLeft}</Badge>
            <Btn danger disabled={busy} onClick={unbind}>{t.unbind}</Btn>
          </div>
        )}
      </td>
      <td className="py-2 pr-3">
        <div className="font-mono text-sm whitespace-nowrap">{row.agent || t.defaultAgent}</div>
        <div className="text-xs text-muted">memory: {row.memory_store || '—'}</div>
      </td>
      {backends?.supported && (
        <td className="py-2 pr-3">
          <BackendSelect row={row} backends={backends} hasMaintainers={hasMaintainers} onSaved={onNotice} onError={onError} />
        </td>
      )}
      <td className="py-2 pr-3 w-[38%] min-w-[320px]">
        <Input aria-label={t.workspaceOf(row.name || row.id)} title={dir} className="w-full font-mono text-xs" value={dir} onChange={(e) => setDir(e.target.value)} disabled={!row.agent} />
      </td>
      <td className="py-2 pr-3">
        <Select label="Activation" value={activation} options={ACTIVATIONS} onChange={setActivation} />
      </td>
      <td className="py-2 pr-3">
        <Toggle checked={follow} onChange={setFollow} label="thread_follow" />
      </td>
      {canOpen && (
        <td className="py-2 pr-3">
          <Toggle checked={open} onChange={(v) => { void setOpen(v) }} label={t.openToggle(row.name || row.id)} />
        </td>
      )}
      <td className="py-2 w-[72px]">
        {dirty && <Btn primary disabled={busy} onClick={save}>{busy ? t.saving : t.save}</Btn>}
      </td>
    </tr>
  )
}

function PendingRow({ row, settings, onDone, onError }: { row: Row; settings: Settings; onDone: () => void; onError: (m: string) => void }) {
  const api = useAppApi()
  const [busy, setBusy] = useState(false)
  const onboard = async () => {
    setBusy(true)
    try {
      await api.post(`${BASE}/onboard`, { channel_id: row.id, channel_name: row.name })
      onDone()
    } catch (e) {
      onError(String(e))
    } finally {
      setBusy(false)
    }
  }
  return (
    <tr className="border-t border-[var(--border)]" data-testid={`pending-${row.id}`}>
      <td className="py-2 pr-3">
        <div className="font-medium">#{row.name || row.id}</div>
        <div className="text-xs text-muted">{row.id}</div>
      </td>
      <td className="py-2 pr-3 text-sm text-muted">
        <span className="font-mono">{t.pendingPlan(row.name || row.id, settings.workspace_root, settings.dedicated_memory)}</span>
      </td>
      <td className="py-2">
        <Btn primary disabled={busy} onClick={onboard}>{busy ? t.creating : 'Onboard'}</Btn>
      </td>
    </tr>
  )
}

// ------------------------------------------------------- people (slice 4)

interface Member { slack_id: string; name: string; display?: string }
interface PeopleChannel { id: string; name: string; agent: string; workspace_dir: string; maintainers: string[]; commands: string[]; open: boolean; programs: string[] }
interface CommandDef { id: string; label: string; example: string }
interface People {
  owner: { slack_id: string; display: string }
  members: Member[]
  channels: PeopleChannel[]
  command_catalog: CommandDef[]
  roles_path: string
  roles_error: string
  capabilities?: Caps
}
interface Caps { members: boolean; maintainers: boolean; commands: boolean; programs: boolean; open_channel: boolean; confinement: boolean; any: boolean }

const NO_CAPS: Caps = { members: false, maintainers: false, commands: false, programs: false, open_channel: false, confinement: false, any: false }

const label = (m: Member | undefined, id: string) => (m && (m.display || m.name)) || id

function MembersCard({ people, onSaved, onError }: { people: People; onSaved: (msg: string) => void; onError: (m: string) => void }) {
  const api = useAppApi()
  const [newId, setNewId] = useState('')
  const [busy, setBusy] = useState(false)

  const save = async (members: Member[]) => {
    setBusy(true)
    try {
      const r = await api.put<{ hot_applied: boolean }>(`${BASE}/members`, { members: members.map(({ slack_id, name }) => ({ slack_id, name })) })
      onSaved(r.hot_applied ? t.savedLive : t.savedNeedsRestart)
    } catch (e) {
      onError(String(e))
    } finally {
      setBusy(false)
    }
  }

  const add = async () => {
    const id = newId.trim().toUpperCase()
    if (!id) return
    setBusy(true)
    try {
      const u = await api.post<{ slack_id: string; name: string }>(`${BASE}/resolve-user`, { slack_id: id })
      setNewId('')
      await save([...people.members, { slack_id: u.slack_id, name: u.name }])
    } catch (e) {
      onError(String(e))
      setBusy(false)
    }
  }

  const remove = (id: string) => {
    const m = people.members.find((x) => x.slack_id === id)
    if (!window.confirm(t.removeMemberConfirm(label(m, id)))) return
    void save(people.members.filter((x) => x.slack_id !== id))
  }

  return (
    <Card>
      <CardTitle>{t.membersTitle}</CardTitle>
      <ul className="text-xs text-muted mb-2 list-disc pl-5 space-y-0.5">
        {t.membersHelp.map((x) => <li key={x}>{x}</li>)}
      </ul>
      <table className="w-full text-left text-sm"><tbody>
        <tr className="border-t border-[var(--border)]">
          <td className="py-2 pr-3">{people.owner.display || people.owner.slack_id}</td>
          <td className="py-2 pr-3 font-mono text-xs text-muted">{people.owner.slack_id}</td>
          <td className="py-2"><Badge variant="ok">{t.ownerBadge}</Badge></td>
        </tr>
        {people.members.map((m) => (
          <tr key={m.slack_id} className="border-t border-[var(--border)]" data-testid={`member-${m.slack_id}`}>
            <td className="py-2 pr-3">{label(m, m.slack_id)}</td>
            <td className="py-2 pr-3 font-mono text-xs text-muted">{m.slack_id}</td>
            <td className="py-2"><Btn disabled={busy} onClick={() => remove(m.slack_id)}>{t.remove}</Btn></td>
          </tr>
        ))}
      </tbody></table>
      <div className="mt-3 flex gap-2 items-center">
        <Input aria-label={t.addMemberLabel} placeholder={t.addMemberPlaceholder} value={newId} onChange={(e) => setNewId(e.target.value)} />
        <Btn primary={!!newId.trim()} disabled={busy || !newId.trim()} onClick={add}>{busy ? t.saving : t.addMember}</Btn>
      </div>
      <p className="text-xs text-muted mt-2">{t.memberIdHint}</p>
    </Card>
  )
}

function ChannelRoleRow({ ch, members, catalog, caps, onSaved, onError }: { ch: PeopleChannel; members: Member[]; catalog: CommandDef[]; caps: Caps; onSaved: (msg: string) => void; onError: (m: string) => void }) {
  const api = useAppApi()
  const [busy, setBusy] = useState(false)
  const [pick, setPick] = useState('')
  const [expanded, setExpanded] = useState(false)
  const byId = new Map(members.map((m) => [m.slack_id, m]))
  const candidates = members.filter((m) => !ch.maintainers.includes(m.slack_id))
  const hasRules = ch.commands.length > 0 || ch.programs.length > 0

  const save = async (ids: string[]) => {
    setBusy(true)
    try {
      await api.put(`${BASE}/maintainers`, { channel_id: ch.id, maintainers: ids })
      onSaved(t.maintainersSaved)
    } catch (e) {
      onError(String(e))
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="border-t border-[var(--border)] py-2" data-testid={`maint-${ch.id}`}>
      <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
        <div className="min-w-[180px]">
          <div className="font-medium">#{ch.name || ch.id}</div>
          <div className="text-xs text-muted font-mono truncate max-w-[260px]" title={ch.workspace_dir}>{ch.workspace_dir || t.noWorkspace}</div>
        </div>
        <div className="flex flex-wrap gap-1 flex-1 min-w-[160px]">
          {ch.maintainers.map((id) => (
            <span key={id} className="inline-flex items-center gap-1">
              <Badge variant="aim">{label(byId.get(id), id)}</Badge>
              <button type="button" aria-label={t.removeMaintainer(label(byId.get(id), id))} className="text-xs text-muted hover:text-danger" disabled={busy}
                onClick={() => save(ch.maintainers.filter((x) => x !== id))}>✕</button>
            </span>
          ))}
          {ch.maintainers.length === 0 && <span className="text-xs text-muted">{t.noMaintainer}</span>}
        </div>
        {caps.commands && (ch.maintainers.length > 0 || hasRules) && (
          <button type="button" className="text-xs text-accent hover:underline" aria-expanded={expanded}
            onClick={() => setExpanded((v) => !v)} data-testid={`maint-toggle-${ch.id}`}>
            {t.rulesSummary(ch.commands.length, ch.programs.length, expanded)}
          </button>
        )}
        <div className="flex gap-2 items-center">
          <select aria-label={t.addMaintainerLabel(ch.name || ch.id)} className="bg-[var(--bg-input,transparent)] border border-[var(--border)] rounded px-2 py-1 text-sm"
            value={pick} onChange={(e) => setPick(e.target.value)} disabled={busy || candidates.length === 0 || !ch.workspace_dir}>
            <option value="">{candidates.length ? t.addMaintainer : t.noMoreMembers}</option>
            {candidates.map((m) => <option key={m.slack_id} value={m.slack_id}>{label(m, m.slack_id)}</option>)}
          </select>
          {pick && <Btn primary disabled={busy} onClick={() => { void save([...ch.maintainers, pick]); setPick('') }}>{t.add}</Btn>}
        </div>
      </div>
      {expanded && caps.commands && <CommandsPanel ch={ch} catalog={catalog} caps={caps} onSaved={onSaved} onError={onError} />}
    </div>
  )
}

function CommandsPanel({ ch, catalog, caps, onSaved, onError }: { ch: PeopleChannel; catalog: CommandDef[]; caps: Caps; onSaved: (msg: string) => void; onError: (m: string) => void }) {
  const api = useAppApi()
  const [sel, setSel] = useState<string[]>(ch.commands)
  const [busy, setBusy] = useState(false)
  const dirty = sel.slice().sort().join(',') !== ch.commands.slice().sort().join(',')
  const toggle = (id: string, on: boolean) => setSel((cur) => (on ? [...cur.filter((x) => x !== id), id] : cur.filter((x) => x !== id)))
  const save = async () => {
    if (sel.includes('deploy') && !ch.commands.includes('deploy')
      && !window.confirm(t.deployConfirm)) return
    setBusy(true)
    try {
      await api.put(`${BASE}/commands`, { channel_id: ch.id, commands: sel })
      onSaved(t.commandsSaved)
    } catch (e) {
      onError(String(e))
    } finally {
      setBusy(false)
    }
  }
  return (
    <div className="mt-2 ml-2 pl-3 border-l-2 border-[var(--border)]" data-testid={`cmds-${ch.id}`}>
      <div className="text-xs text-muted mb-1">{t.commandsHelp}</div>
      <div className="flex flex-wrap gap-x-4 gap-y-1">
        {catalog.map((c) => (
          <label key={c.id} className="inline-flex items-center gap-1 text-sm" title={c.example}>
            <input type="checkbox" checked={sel.includes(c.id)} disabled={busy} onChange={(e) => toggle(c.id, e.target.checked)} />
            {c.label}
          </label>
        ))}
      </div>
      {dirty && <div className="mt-2"><Btn primary disabled={busy} onClick={save}>{busy ? t.saving : t.saveCommands}</Btn></div>}
      {caps.programs && <ProgramsEditor ch={ch} onSaved={onSaved} onError={onError} />}
    </div>
  )
}

function ProgramsEditor({ ch, onSaved, onError }: { ch: PeopleChannel; onSaved: (msg: string) => void; onError: (m: string) => void }) {
  const api = useAppApi()
  const [name, setName] = useState('')
  const [busy, setBusy] = useState(false)
  const save = async (progs: string[]) => {
    setBusy(true)
    try {
      await api.put(`${BASE}/programs`, { channel_id: ch.id, programs: progs })
      onSaved(t.programsSaved)
    } catch (e) {
      onError(String(e))
    } finally {
      setBusy(false)
    }
  }
  return (
    <div className="mt-3">
      <div className="text-xs text-muted mb-1">{t.programsHelp}</div>
      <div className="flex flex-wrap gap-2 items-center">
        {ch.programs.map((p) => (
          <span key={p} className="inline-flex items-center gap-1">
            <Badge variant="aim">{p}</Badge>
            <button type="button" aria-label={t.removeProgram(p)} className="text-xs text-muted hover:text-danger" disabled={busy}
              onClick={() => { void save(ch.programs.filter((x) => x !== p)) }}>✕</button>
          </span>
        ))}
        <Input aria-label={t.addProgramLabel(ch.name || ch.id)} placeholder={t.programsPlaceholder} className="max-w-[220px]" value={name} onChange={(e) => setName(e.target.value)} />
        {name.trim() && <Btn primary disabled={busy} onClick={() => { const n = name.trim(); setName(''); void save([...ch.programs, n]) }}>{t.add}</Btn>}
      </div>
    </div>
  )
}

function MaintainersCard({ people, caps, onSaved, onError }: { people: People; caps: Caps; onSaved: (msg: string) => void; onError: (m: string) => void }) {
  // Channels that carry a maintainer or saved rules first; the rest keep the list order.
  const weight = (c: PeopleChannel) => (c.maintainers.length ? 0 : c.commands.length || c.programs.length ? 1 : 2)
  const rows = [...people.channels].sort((a, b) => weight(a) - weight(b))
  return (
    <Card>
      <CardTitle>{t.maintainersTitle}</CardTitle>
      <ul className="text-xs text-muted mb-2 list-disc pl-5 space-y-0.5">
        {(caps.confinement ? t.maintainersHelpConfined : t.maintainersHelp).map((x) => <li key={x}>{x}</li>)}
      </ul>
      <div className="text-sm">
        {rows.map((ch) => (
          <ChannelRoleRow key={`${ch.id}:${ch.maintainers.join(',')}:${ch.commands.join(',')}:${ch.programs.join(',')}`}
            ch={ch} members={people.members} catalog={people.command_catalog} caps={caps} onSaved={onSaved} onError={onError} />
        ))}
      </div>
      <p className="text-xs text-muted mt-2 font-mono">{people.roles_path}</p>
    </Card>
  )
}

function AutoContinueRow({ row, onSaved, onError }: { row: Row; onSaved: (msg: string) => void; onError: (m: string) => void }) {
  const api = useAppApi()
  const [ac, setAc] = useState<AutoContinue>(row.autocontinue ?? AC_DEFAULTS)
  const [idle, setIdle] = useState(String((row.autocontinue ?? AC_DEFAULTS).idle_minutes))
  const [cap, setCap] = useState(String((row.autocontinue ?? AC_DEFAULTS).daily_cap))
  const [busy, setBusy] = useState(false)
  const name = row.name || row.id

  const apply = (a: AutoContinue) => { setAc(a); setIdle(String(a.idle_minutes)); setCap(String(a.daily_cap)) }

  // Optimistic: show the change at once, roll back to the last saved policy on failure.
  const save = async (patch: Partial<AutoContinue>) => {
    const prev = ac
    apply({ ...ac, ...patch })
    setBusy(true)
    try {
      const r = await api.put<{ channel_id: string; autocontinue: AutoContinue }>(`${BASE}/autocontinue`, { channel_id: row.id, autocontinue: patch })
      apply(r.autocontinue)
      onSaved(t.autoSaved(name))
    } catch (e) {
      apply(prev)
      onError(String(e))
    } finally {
      setBusy(false)
    }
  }

  const commitNum = (key: 'idle_minutes' | 'daily_cap', raw: string, lo: number, hi: number) => {
    const n = Number(raw)
    if (raw.trim() === '' || !Number.isFinite(n)) { apply(ac); return }
    const v = clampInt(n, lo, hi)
    if (v === ac[key]) { apply(ac); return }
    void save({ [key]: v })
  }

  const sit: [keyof AutoContinue, string][] = [['stall', t.autoStall], ['pipeline', t.autoPipeline], ['choice', t.autoChoice]]

  return (
    <div className="border-t border-[var(--border)] py-2" data-testid={`auto-${row.id}`}>
      <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
        <div className="min-w-[180px] font-medium">#{name}</div>
        <Toggle checked={ac.enabled} onChange={(v) => { if (!busy) void save({ enabled: v }) }} label={t.autoMasterAria(name)} />
        {ac.enabled && (
          <>
            {sit.map(([k, text]) => (
              <label key={k} className="inline-flex items-center gap-1 text-sm">
                <input type="checkbox" checked={ac[k] as boolean} disabled={busy} onChange={(e) => { void save({ [k]: e.target.checked }) }} />
                {text}
              </label>
            ))}
            <label className="inline-flex items-center gap-1 text-sm">
              {t.autoIdle}
              <Input type="number" min={5} max={240} className="w-[80px]" aria-label={t.autoIdleAria(name)} value={idle} disabled={busy}
                onChange={(e) => setIdle(e.target.value)} onBlur={() => commitNum('idle_minutes', idle, 5, 240)}
                onKeyDown={(e) => { if (e.key === 'Enter') commitNum('idle_minutes', idle, 5, 240) }} />
            </label>
            <label className="inline-flex items-center gap-1 text-sm">
              {t.autoCap}
              <Input type="number" min={1} max={10} className="w-[70px]" aria-label={t.autoCapAria(name)} value={cap} disabled={busy}
                onChange={(e) => setCap(e.target.value)} onBlur={() => commitNum('daily_cap', cap, 1, 10)}
                onKeyDown={(e) => { if (e.key === 'Enter') commitNum('daily_cap', cap, 1, 10) }} />
            </label>
          </>
        )}
      </div>
      {ac.enabled && ac.choice && <p className="text-xs text-warn mt-1" role="note">{t.autoChoiceWarn}</p>}
    </div>
  )
}

function AutoContinueCard({ rows, onSaved, onError }: { rows: Row[]; onSaved: (msg: string) => void; onError: (m: string) => void }) {
  if (rows.length === 0) return null
  return (
    <Card>
      <CardTitle>{t.autoTitle}</CardTitle>
      <ul className="text-xs text-muted mb-2 list-disc pl-5 space-y-0.5">
        {t.autoHelp.map((x) => <li key={x}>{x}</li>)}
      </ul>
      <div className="text-sm">
        {rows.map((r) => <AutoContinueRow key={r.id} row={r} onSaved={onSaved} onError={onError} />)}
      </div>
    </Card>
  )
}

function SettingsCard({ settings, onSaved, onError }: { settings: Settings; onSaved: () => void; onError: (m: string) => void }) {
  const api = useAppApi()
  const [s, setS] = useState<Settings>(settings)
  useEffect(() => setS(settings), [settings])
  const save = async () => {
    try {
      await api.put(`${BASE}/settings`, s)
      onSaved()
    } catch (e) {
      onError(String(e))
    }
  }
  return (
    <Card>
      <CardTitle>{t.settingsTitle}</CardTitle>
      <div className="grid gap-3 text-sm grid-cols-[180px_1fr] items-center">
        <label htmlFor="co-mode">{t.detectMode}</label>
        <Select label={t.detectMode} value={s.mode} options={['auto', 'notify', 'off']} onChange={(v) => setS({ ...s, mode: v as Settings['mode'] })} />
        <label htmlFor="co-root">{t.workspaceRoot}</label>
        <Input id="co-root" value={s.workspace_root} onChange={(e) => setS({ ...s, workspace_root: e.target.value })} />
        <span>{t.defaultActivation}</span>
        <Select label={t.defaultActivation} value={s.activation} options={ACTIVATIONS} onChange={(v) => setS({ ...s, activation: v })} />
        <span>{t.defaultFollow}</span>
        <Toggle checked={s.thread_follow} onChange={(v) => setS({ ...s, thread_follow: v })} label={t.defaultFollow} />
        <span>{t.ownerMember}</span>
        <Toggle checked={s.require_owner_member} onChange={(v) => setS({ ...s, require_owner_member: v })} label={t.ownerMember} />
        <span>{t.dedicatedMemory}</span>
        <Toggle checked={s.dedicated_memory} onChange={(v) => setS({ ...s, dedicated_memory: v })} label={t.dedicatedMemory} />
        <span>{t.repoWatch}</span>
        <Toggle checked={s.repo_watch} onChange={(v) => setS({ ...s, repo_watch: v })} label={t.repoWatch} />
        <label htmlFor="co-watch">{t.repoWatchSecs}</label>
        <Input id="co-watch" type="number" min={600} max={86400} value={s.repo_watch_secs} onChange={(e) => setS({ ...s, repo_watch_secs: Number(e.target.value) })} />
        <label htmlFor="co-poll">{t.pollSecs}</label>
        <Input id="co-poll" type="number" min={60} max={3600} value={s.poll_secs} onChange={(e) => setS({ ...s, poll_secs: Number(e.target.value) })} />
      </div>
      <div className="mt-3"><Btn primary onClick={save}>{t.saveSettings}</Btn></div>
      <p className="text-xs text-muted mt-2">
        {t.modeHelp}
      </p>
    </Card>
  )
}

export default function SlackChannelsOnboard() {
  const api = useAppApi()
  const [data, setData] = useState<ListResponse | null>(null)
  const [people, setPeople] = useState<People | null>(null)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  const load = useCallback(() => {
    setError('')
    api.get<ListResponse>(`${BASE}/channels`).then(setData).catch((e) => setError(String(e)))
    api.get<People>(`${BASE}/people`).then(setPeople).catch((e) => setError(String(e)))
    // eslint-disable-next-line react-hooks/exhaustive-deps -- api is the host's scoped client
  }, [])
  useEffect(() => { load() }, [load])
  const saved = (msg: string) => { setNotice(msg); load() }

  const configured = data?.channels.filter((c) => c.configured) ?? []
  const pending = data?.channels.filter((c) => !c.configured && c.bot_member && !c.id.startsWith('D')) ?? []
  const caps: Caps = people?.capabilities ?? NO_CAPS
  const openIds = new Set((people?.channels ?? []).filter((c) => c.open).map((c) => c.id))
  const maintained = new Set((people?.channels ?? []).filter((c) => c.maintainers.length > 0).map((c) => c.id))
  const backends = data?.backends

  return (
    <>
      <PageHeader title="Slack Channels Onboard" subtitle={t.subtitle} actions={<Btn onClick={load}>{t.refresh}</Btn>} />
      <div className="px-6 pb-8 overflow-y-auto flex-1 min-h-0 space-y-4">
        {error && <Card><div role="alert" className="text-danger text-sm">{error}</div></Card>}
        {notice && <Card><div role="status" className="text-sm">{notice}</div></Card>}
        {data?.slack_error && <Card><div role="alert" className="text-warn text-sm">{t.slackError}{data.slack_error}</div></Card>}
        {people?.roles_error && <Card><div role="alert" className="text-danger text-sm">{t.rolesError}{people.roles_error}</div></Card>}
        <div className="grid gap-3.5 grid-cols-[repeat(auto-fit,minmax(150px,1fr))]">
          <StatCard label={t.statConfigured} value={data ? configured.length : null} accent />
          <StatCard label={t.statPending} value={data ? pending.length : null} />
          {caps.open_channel && <StatCard label={t.statOpen} value={people ? openIds.size : null} />}
          <StatCard label={t.statMode} value={data ? data.settings.mode : null} />
        </div>

        <Card>
          <CardTitle>{t.pendingTitle}</CardTitle>
          {data && pending.length === 0 ? (
            <EmptyState icon="✓" title={t.pendingEmptyTitle} subtitle={t.pendingEmptySub} />
          ) : (
            <table className="w-full text-left"><tbody>
              {pending.map((r) => data && <PendingRow key={r.id} row={r} settings={data.settings} onDone={load} onError={setError} />)}
            </tbody></table>
          )}
        </Card>

        <Card>
          <CardTitle>{t.configuredTitle}</CardTitle>
          {caps.open_channel && <p className="text-xs text-muted mb-2">{t.openHelp}</p>}
          {backends?.supported && <p className="text-xs text-muted mb-2">{t.backendHelp(backends.refuses)}</p>}
          {backends && !backends.supported && (
            <p className="text-xs text-muted mb-2">{t.backendUnsupported} <a href={PATCHES_URL} target="_blank" rel="noreferrer" className="underline">{t.patchesLink}</a></p>
          )}
          <table className="w-full text-left text-sm">
            <thead><tr className="text-xs text-muted">
              <th className="pb-2 pr-3">{t.colChannel}</th><th className="pb-2 pr-3">{t.colAgent}</th>
              {backends?.supported && <th className="pb-2 pr-3">{t.colBackend}</th>}
              <th className="pb-2 pr-3">{t.colWorkspace}</th><th className="pb-2 pr-3">{t.colActivation}</th>
              <th className="pb-2 pr-3">{t.colFollow}</th>{caps.open_channel && <th className="pb-2 pr-3">{t.colOpen}</th>}<th className="pb-2" />
            </tr></thead>
            <tbody>
              {configured.map((r) => (
                <ConfiguredRow key={`${r.id}:${r.workspace_dir}:${r.activation}:${r.thread_follow}:${openIds.has(r.id)}:${r.acp_backend ?? INHERIT}`}
                  row={r} open={openIds.has(r.id)} canOpen={caps.open_channel} backends={backends} hasMaintainers={maintained.has(r.id)}
                  onSaved={load} onNotice={saved} onError={setError} />
              ))}
            </tbody>
          </table>
        </Card>

        <AutoContinueCard rows={configured} onSaved={setNotice} onError={setError} />

        {people && !caps.any && (
          <Card>
            <CardTitle>{t.peopleUnsupportedTitle}</CardTitle>
            <p className="text-sm text-muted">{t.peopleUnsupported}</p>
            <p className="text-sm mt-2"><a href={PATCHES_URL} target="_blank" rel="noreferrer" className="underline">{t.patchesLink}</a></p>
          </Card>
        )}
        {people && caps.members && <MembersCard people={people} onSaved={saved} onError={setError} />}
        {people && caps.maintainers && <MaintainersCard people={people} caps={caps} onSaved={saved} onError={setError} />}

        {data && <SettingsCard settings={data.settings} onSaved={load} onError={setError} />}
      </div>
    </>
  )
}
