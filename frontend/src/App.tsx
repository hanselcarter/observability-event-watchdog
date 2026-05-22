import { Suspense, lazy, useEffect, useMemo, useState, type DragEvent } from 'react'
import {
  Activity,
  AlertTriangle,
  Bell,
  Check,
  Copy,
  Database,
  FileUp,
  Loader2,
  Moon,
  Play,
  RefreshCw,
  Server,
  ShieldCheck,
  Sparkles,
  Sun,
  X,
} from 'lucide-react'
import { api, type Alert, type Anomaly, type DashboardSummary, type HealthResponse, type LogEvent, type TimeseriesPoint } from './lib/api'
import { cn, formatNumber, formatPercent, formatTime } from './lib/utils'
import { Alert as InlineAlert } from './components/ui/alert'
import { Badge } from './components/ui/badge'
import { Button } from './components/ui/button'
import { Card, CardContent, CardHeader } from './components/ui/card'
import { Skeleton } from './components/ui/skeleton'

const TrafficChart = lazy(() => import('./components/TrafficChart'))

type DashboardState = {
  health: HealthResponse | null
  summary: DashboardSummary | null
  timeseries: TimeseriesPoint[]
  events: LogEvent[]
  anomalies: Anomaly[]
  alerts: Alert[]
}

const emptyState: DashboardState = {
  health: null,
  summary: null,
  timeseries: [],
  events: [],
  anomalies: [],
  alerts: [],
}

const severityTone = {
  low: 'blue',
  medium: 'amber',
  high: 'orange',
  critical: 'red',
} as const

function App() {
  const [dashboard, setDashboard] = useState<DashboardState>(emptyState)
  const [loading, setLoading] = useState(true)
  const [action, setAction] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [controlNotice, setControlNotice] = useState<string | null>(null)
  const [summaryNotice, setSummaryNotice] = useState<string | null>(null)
  const [selectedAnomalyId, setSelectedAnomalyId] = useState<number | null>(null)
  const [lastFetchAt, setLastFetchAt] = useState<Date | null>(null)
  const [clockNow, setClockNow] = useState(() => Date.now())
  const [isDraggingUpload, setIsDraggingUpload] = useState(false)
  const [dark, setDark] = useState(false)

  const selectedAnomaly = useMemo(
    () => dashboard.anomalies.find((item) => item.id === selectedAnomalyId) ?? dashboard.anomalies[0],
    [dashboard.anomalies, selectedAnomalyId],
  )

  async function refreshDashboard() {
    const [health, summary, timeseries, events, anomalies, alerts] = await Promise.all([
      api.health(),
      api.summary(),
      api.timeseries(),
      api.events(),
      api.anomalies(),
      api.alerts(),
    ])

    setDashboard({
      health,
      summary,
      timeseries: timeseries.items,
      events: events.items,
      anomalies: anomalies.items,
      alerts: alerts.items,
    })
    setLastFetchAt(new Date())
    setSelectedAnomalyId((current) => current ?? anomalies.items[0]?.id ?? null)
  }

  async function loadInitial() {
    setLoading(true)
    setError(null)
    try {
      await refreshDashboard()
    } catch (err) {
      setError(`Unable to load dashboard: ${(err as Error).message}`)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    void loadInitial()
  }, [])

  useEffect(() => {
    document.documentElement.classList.toggle('dark', dark)
  }, [dark])

  useEffect(() => {
    const intervalId = window.setInterval(() => setClockNow(Date.now()), 15000)
    return () => window.clearInterval(intervalId)
  }, [])

  async function runAction(label: string, callback: () => Promise<string>) {
    setAction(label)
    setError(null)
    setControlNotice(null)
    setSummaryNotice(null)
    try {
      await callback()
    } catch (err) {
      setError(`${label} failed: ${(err as Error).message}`)
    } finally {
      setAction(null)
    }
  }

  async function handleGenerateDemo() {
    await runAction('Generate demo data', async () => {
      await api.generateDemo()
      const detection = await api.runDetection()
      await refreshDashboard()
      const message = `Demo data generated. Detection created ${detection.created_anomalies} anomaly and ${detection.created_alerts} alert.`
      setControlNotice(message)
      return message
    })
  }

  async function handleRunDetection() {
    await runAction('Run detection', async () => {
      const detection = await api.runDetection()
      await refreshDashboard()
      const existingCount = dashboard.summary?.active_anomalies ?? 0
      const existingLabel = `${existingCount} active ${existingCount === 1 ? 'anomaly is' : 'anomalies are'}`
      const message = detection.created_anomalies > 0
        ? `Detection scanned ${detection.scanned_events} events and created ${detection.created_anomalies} new anomalies.`
        : `Detection scanned ${detection.scanned_events} events. No new anomalies were created; ${existingLabel} already tracked.`
      setControlNotice(message)
      return message
    })
  }

  async function handleUpload(file: File | null) {
    if (!file) return
    await runAction('Upload logs', async () => {
      const ingestion = await api.uploadLogs(file)
      await refreshDashboard()
      const message = `${ingestion.filename} uploaded with ${ingestion.parsed_events} parsed events. Run detection to analyze it.`
      setControlNotice(message)
      return message
    })
  }

  function handleUploadDragOver(event: DragEvent<HTMLLabelElement>) {
    event.preventDefault()
    setIsDraggingUpload(true)
  }

  function handleUploadDragLeave(event: DragEvent<HTMLLabelElement>) {
    event.preventDefault()
    setIsDraggingUpload(false)
  }

  function handleUploadDrop(event: DragEvent<HTMLLabelElement>) {
    event.preventDefault()
    setIsDraggingUpload(false)
    void handleUpload(event.dataTransfer.files?.[0] ?? null)
  }

  async function handleSummary(refresh = false) {
    if (!selectedAnomaly) return
    await runAction(refresh ? 'Regenerate summary' : 'Generate summary', async () => {
      const summary = await api.summarize(selectedAnomaly.id, refresh)
      setDashboard((current) => ({
        ...current,
        anomalies: current.anomalies.map((anomaly) => (
          anomaly.id === summary.anomaly_id
            ? {
                ...anomaly,
                summary_status: summary.summary_status,
                summary_provider: summary.summary_provider,
                summary_text: summary.summary_text,
              }
            : anomaly
        )),
      }))
      setSelectedAnomalyId(summary.anomaly_id)
      const message = `${summary.summary_provider} summary ${summary.cached ? 'loaded from cache' : 'generated'}.`
      setSummaryNotice(message)
      return message
    })
  }

  const chartData = dashboard.timeseries.map((point) => ({
    time: formatTime(point.bucket_start),
    total: point.total_count,
    errors: point.error_count,
  }))

  const hasData = (dashboard.summary?.total_events ?? 0) > 0
  const lastUpdated = lastUpdatedLabel(dashboard.timeseries)
  const dashboardFreshness = dashboardFreshnessLabel(lastFetchAt, clockNow)
  const health = dashboard.summary?.health_score ?? 100
  const healthAssessment = healthScoreAssessment(health)
  const summaryHasText = Boolean(selectedAnomaly?.summary_text)
  const summaryActionLabel = summaryHasText ? 'Regenerate' : 'Generate Summary'
  const isSummaryActionRunning = action === 'Generate summary' || action === 'Regenerate summary'

  return (
    <main className="min-h-screen bg-background text-foreground">
      <div className="mx-auto flex max-w-7xl flex-col gap-5 px-4 py-5 sm:px-6 lg:px-8">
        <header className="flex flex-col gap-3 border-b border-border pb-4 md:flex-row md:items-center md:justify-between">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-primary text-primary-foreground">
              <Activity className="h-5 w-5" />
            </div>
            <div>
              <h1 className="text-lg font-semibold tracking-normal">Observability Event Watchdog</h1>
              <p className="text-sm text-muted-foreground">Service health, anomaly detection, and incident response</p>
            </div>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <Badge tone="green">Local</Badge>
            <Badge tone={dashboard.health?.ai_provider === 'gemini' ? 'blue' : 'neutral'}>
              AI Summaries: {dashboard.health?.ai_provider === 'gemini' ? 'Gemini' : 'Local fallback'}
            </Badge>
            <Button variant="ghost" size="icon" aria-label="Toggle theme" onClick={() => setDark((value) => !value)}>
              {dark ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </Button>
          </div>
        </header>

        {error && (
          <InlineAlert role="alert" className="flex items-center justify-between gap-3">
            <span>{error}</span>
            <div className="flex items-center gap-2">
              <Button variant="secondary" size="sm" onClick={() => void loadInitial()}>
                Retry
              </Button>
              <Button variant="ghost" size="icon" aria-label="Dismiss error" onClick={() => setError(null)}>
                <X className="h-4 w-4" />
              </Button>
            </div>
          </InlineAlert>
        )}

        <section className="grid gap-3 md:grid-cols-2 xl:grid-cols-4" aria-label="Service status">
          <StatCard
            loading={loading}
            icon={Database}
            label="Total events"
            value={formatNumber(dashboard.summary?.total_events ?? 0)}
            detail={bucketTrend(dashboard.timeseries, 'total_count')}
          />
          <StatCard
            loading={loading}
            icon={AlertTriangle}
            label="Error rate"
            value={formatPercent(dashboard.summary?.error_rate ?? 0)}
            detail={bucketTrend(dashboard.timeseries, 'error_count')}
            tone="red"
          />
          <StatCard
            loading={loading}
            icon={Bell}
            label="Active anomalies"
            value={formatNumber(dashboard.summary?.active_anomalies ?? 0)}
            detail={lastUpdated}
            tone="orange"
          />
          <StatCard
            loading={loading}
            icon={ShieldCheck}
            label="Health score"
            value={`${health}/100`}
            detail={`${healthAssessment.label} · ${lastUpdated}`}
            tone={healthAssessment.tone}
          />
        </section>

        <section className="grid gap-5 xl:grid-cols-[1fr_360px]">
          <Card>
            <CardHeader className="flex flex-col gap-1 sm:flex-row sm:items-center sm:justify-between">
              <div>
                <h2 className="text-sm font-semibold">Traffic and errors</h2>
                <p className="text-sm text-muted-foreground">Bucketed request volume and error counts</p>
              </div>
              <div className="flex flex-wrap items-center gap-3">
                <span className="text-xs text-muted-foreground" aria-live="polite">{dashboardFreshness}</span>
                <Button variant="secondary" size="sm" onClick={() => void loadInitial()}>
                  <RefreshCw className="h-4 w-4" />
                  Refresh
                </Button>
              </div>
            </CardHeader>
            <CardContent>
              {loading ? (
                <Skeleton data-testid="chart-skeleton" className="h-[300px]" />
              ) : chartData.length ? (
                <Suspense fallback={<Skeleton data-testid="chart-skeleton" className="h-[300px]" />}>
                  <TrafficChart data={chartData} />
                </Suspense>
              ) : (
                <EmptyState onGenerateDemo={() => void handleGenerateDemo()} />
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <h2 className="text-sm font-semibold">Ingestion controls</h2>
              <p className="text-sm text-muted-foreground">Seed, upload, and analyze logs</p>
            </CardHeader>
            <CardContent className="space-y-3">
              <Button className="w-full" onClick={() => void handleGenerateDemo()} disabled={Boolean(action)}>
                {action === 'Generate demo data' ? <Loader2 className="h-4 w-4 animate-spin" /> : <Sparkles className="h-4 w-4" />}
                Generate Demo Data
              </Button>
              <Button variant="secondary" className="w-full" onClick={() => void handleRunDetection()} disabled={Boolean(action) || !hasData}>
                {action === 'Run detection' ? <Loader2 className="h-4 w-4 animate-spin" /> : <Play className="h-4 w-4" />}
                Run Detection
              </Button>
              {controlNotice && (
                <div
                  className="rounded-lg border border-blue-200 bg-blue-50 p-3 text-sm text-blue-900 dark:border-blue-900 dark:bg-blue-950 dark:text-blue-100"
                  data-testid="control-notice"
                  role="status"
                >
                  {controlNotice}
                </div>
              )}
              <label
                data-testid="upload-dropzone"
                className={cn(
                  'flex cursor-pointer flex-col gap-2 rounded-lg border border-dashed p-4 text-sm transition hover:bg-muted',
                  isDraggingUpload ? 'border-primary bg-primary/5' : 'border-border',
                )}
                onDragOver={handleUploadDragOver}
                onDragLeave={handleUploadDragLeave}
                onDrop={handleUploadDrop}
              >
                <span className="flex items-center gap-2 font-medium">
                  <FileUp className="h-4 w-4" />
                  Upload log file
                </span>
                <span className="text-muted-foreground">Drop or select JSONL/plain text logs</span>
                <input
                  className="sr-only"
                  type="file"
                  accept=".log,.txt,.json,.jsonl"
                  onChange={(event) => void handleUpload(event.target.files?.[0] ?? null)}
                />
              </label>
            </CardContent>
          </Card>
        </section>

        <section className="grid gap-5 xl:grid-cols-2">
          <Card>
            <CardHeader>
              <h2 className="text-sm font-semibold">Anomaly timeline</h2>
              <p className="text-sm text-muted-foreground">Detected service-level error spikes</p>
            </CardHeader>
            <CardContent>
              {loading ? <ListSkeleton /> : dashboard.anomalies.length ? (
                <div className="space-y-2">
                  {dashboard.anomalies.map((anomaly) => (
                    <button
                      key={anomaly.id}
                      aria-current={anomaly.id === selectedAnomaly?.id ? 'true' : undefined}
                      aria-pressed={anomaly.id === selectedAnomaly?.id}
                      className={cn(
                        'flex w-full items-center justify-between rounded-lg border p-3 text-left transition hover:bg-muted',
                        anomaly.id === selectedAnomaly?.id
                          ? 'border-primary bg-primary/5 shadow-sm'
                          : 'border-border',
                      )}
                      onClick={() => setSelectedAnomalyId(anomaly.id)}
                    >
                      <div>
                        <div className="flex items-center gap-2">
                          <span className="font-medium">{anomaly.service}</span>
                          <Badge tone={severityTone[anomaly.severity]}>{anomaly.severity}</Badge>
                        </div>
                        <div className="mt-2 flex flex-wrap gap-1.5 text-xs text-muted-foreground" data-testid="anomaly-metrics">
                          <span className="rounded-md bg-muted px-1.5 py-0.5">z={anomaly.z_score}</span>
                          <span className="rounded-md bg-muted px-1.5 py-0.5">observed={anomaly.observed_value}</span>
                          <span className="rounded-md bg-muted px-1.5 py-0.5">baseline={anomaly.baseline_value}</span>
                        </div>
                      </div>
                      <span className="font-mono text-xs text-muted-foreground">{formatTime(anomaly.bucket_start)}</span>
                    </button>
                  ))}
                </div>
              ) : (
                <EmptyPanel title="No anomalies yet" description="Generate demo data or upload logs, then run detection." />
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <h2 className="text-sm font-semibold">Alert table</h2>
              <p className="text-sm text-muted-foreground">Webhook simulation results</p>
            </CardHeader>
            <CardContent>
              {loading ? <ListSkeleton /> : dashboard.alerts.length ? (
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-sm">
                    <thead className="border-b border-border text-xs text-muted-foreground">
                      <tr>
                        <th className="h-9 font-medium">ID</th>
                        <th className="h-9 font-medium">Status</th>
                        <th className="h-9 font-medium">Anomaly</th>
                        <th className="h-9 font-medium">Created</th>
                      </tr>
                    </thead>
                    <tbody>
                      {dashboard.alerts.map((alert) => (
                        <tr key={alert.id} className="border-b border-border last:border-0">
                          <td className="h-9 font-mono text-xs">{alert.id}</td>
                          <td className="h-9"><Badge tone={alert.status === 'simulated' || alert.status === 'sent' ? 'green' : 'red'}>{alert.status}</Badge></td>
                          <td className="h-9 font-mono text-xs">{alert.anomaly_id ?? '-'}</td>
                          <td className="h-9 text-xs text-muted-foreground">{formatTime(alert.created_at)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : (
                <EmptyPanel title="No alerts yet" description="Alerts are created when detection finds anomalies." />
              )}
            </CardContent>
          </Card>
        </section>

        <Card>
          <CardHeader className="flex flex-col gap-2 md:flex-row md:items-center md:justify-between">
            <div>
              <h2 className="text-sm font-semibold">Incident summary</h2>
              <p className="text-sm text-muted-foreground">SRE-oriented summary and investigation steps</p>
            </div>
            <div className="flex flex-col items-start gap-2 md:items-end">
              <Button
                variant="secondary"
                size="sm"
                onClick={() => void handleSummary(summaryHasText)}
                disabled={!selectedAnomaly || Boolean(action)}
              >
                {isSummaryActionRunning ? <Loader2 className="h-4 w-4 animate-spin" /> : <Sparkles className="h-4 w-4" />}
                {summaryActionLabel}
              </Button>
              {summaryNotice && (
                <span className="text-xs text-emerald-700 dark:text-emerald-300" role="status">
                  {summaryNotice}
                </span>
              )}
            </div>
          </CardHeader>
          <CardContent>
            {loading ? <Skeleton data-testid="summary-skeleton" className="h-40" /> : selectedAnomaly ? (
              selectedAnomaly.summary_text ? (
                <IncidentSummaryReport text={selectedAnomaly.summary_text} />
              ) : (
                <EmptyPanel title="No summary yet" description="Select Generate Summary to create Gemini or local fallback guidance for this anomaly." />
              )
            ) : (
              <EmptyPanel title="No anomaly selected" description="Run detection to populate the incident summary panel." />
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <h2 className="text-sm font-semibold">Recent log events</h2>
            <p className="text-sm text-muted-foreground">Latest parsed records</p>
          </CardHeader>
          <CardContent>
            {loading ? <ListSkeleton /> : dashboard.events.length ? (
              <div className="space-y-2">
                {dashboard.events.slice(0, 8).map((event) => (
                  <div key={event.id} className="grid gap-2 rounded-lg border border-border p-3 text-sm md:grid-cols-[110px_120px_1fr]">
                    <Badge className="w-fit justify-self-start" tone={event.level === 'INFO' ? 'green' : event.level === 'WARN' ? 'amber' : 'red'}>{event.level}</Badge>
                    <span className="font-medium">{event.service}</span>
                    <span className="font-mono text-xs text-muted-foreground">{event.message}</span>
                  </div>
                ))}
              </div>
            ) : (
              <EmptyPanel title="No events ingested" description="Use Generate Demo Data or upload a log file to populate the dashboard." />
            )}
          </CardContent>
        </Card>
      </div>
    </main>
  )
}

type StatCardProps = {
  loading: boolean
  icon: typeof Activity
  label: string
  value: string
  detail: string
  tone?: 'blue' | 'green' | 'orange' | 'red'
}

function StatCard({ loading, icon: Icon, label, value, detail, tone = 'blue' }: StatCardProps) {
  return (
    <Card className={cn(
      tone === 'green' && 'border-emerald-200 dark:border-emerald-900',
      tone === 'orange' && 'border-orange-200 dark:border-orange-900',
      tone === 'red' && 'border-red-200 dark:border-red-900',
      tone === 'blue' && 'border-blue-200 dark:border-blue-900',
    )}>
      <CardContent className="flex items-center justify-between p-4">
        <div>
          <p className="text-sm text-muted-foreground">{label}</p>
          {loading ? (
            <div>
              <Skeleton data-testid="summary-skeleton" className="mt-2 h-8 w-24" />
              <Skeleton className="mt-2 h-3 w-28" />
            </div>
          ) : (
            <div>
              <p className="mt-1 text-2xl font-semibold">{value}</p>
              <p className="mt-1 text-xs text-muted-foreground">{detail}</p>
            </div>
          )}
        </div>
        <div className={`rounded-lg p-2 ${tone === 'green' ? 'bg-emerald-100 text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300' : tone === 'orange' ? 'bg-orange-100 text-orange-700 dark:bg-orange-950 dark:text-orange-300' : tone === 'red' ? 'bg-red-100 text-red-700 dark:bg-red-950 dark:text-red-300' : 'bg-blue-100 text-blue-700 dark:bg-blue-950 dark:text-blue-300'}`}>
          <Icon className="h-5 w-5" />
        </div>
      </CardContent>
    </Card>
  )
}

function healthScoreAssessment(score: number): { label: string; tone: StatCardProps['tone'] } {
  if (score >= 90) return { label: 'Excellent', tone: 'green' }
  if (score >= 70) return { label: 'Good', tone: 'green' }
  if (score >= 40) return { label: 'Degraded', tone: 'orange' }
  return { label: 'Critical', tone: 'red' }
}

function bucketTrend(points: TimeseriesPoint[], key: 'total_count' | 'error_count') {
  if (points.length < 2) return 'No trend yet'
  const last = points[points.length - 1][key]
  const previous = points[points.length - 2][key]
  const delta = last - previous
  if (delta === 0) return 'No change vs previous bucket'
  return `${delta > 0 ? '+' : ''}${delta} vs previous bucket`
}

function lastUpdatedLabel(points: TimeseriesPoint[]) {
  const lastPoint = points[points.length - 1]
  if (!lastPoint) return 'No recent samples'
  return `Updated ${formatTime(lastPoint.bucket_start)}`
}

function dashboardFreshnessLabel(lastFetchAt: Date | null, now: number) {
  if (!lastFetchAt) return 'Last updated: pending'
  const seconds = Math.max(0, Math.floor((now - lastFetchAt.getTime()) / 1000))
  if (seconds < 5) return 'Last updated just now'
  if (seconds < 60) return `Last updated ${seconds}s ago`
  const minutes = Math.floor(seconds / 60)
  return `Last updated ${minutes}m ago`
}

type SummarySection = {
  title: string
  lines: string[]
}

function IncidentSummaryReport({ text }: { text: string }) {
  const [copyState, setCopyState] = useState<'idle' | 'copied' | 'failed'>('idle')

  useEffect(() => {
    if (copyState === 'idle') return undefined

    const timeoutId = window.setTimeout(() => setCopyState('idle'), 1800)
    return () => window.clearTimeout(timeoutId)
  }, [copyState])

  async function handleCopySummary() {
    try {
      if (!navigator.clipboard?.writeText) {
        throw new Error('Clipboard API unavailable')
      }

      await navigator.clipboard.writeText(text)
      setCopyState('copied')
    } catch {
      setCopyState('failed')
    }
  }

  return (
    <article
      className="space-y-4 rounded-lg border border-border bg-card p-4 text-sm leading-6"
      data-testid="incident-summary-report"
    >
      <div className="flex flex-col gap-2 border-b border-border pb-3 sm:flex-row sm:items-center sm:justify-between">
        <h3 className="text-sm font-semibold">Incident report</h3>
        <div className="flex items-center gap-2">
          {copyState !== 'idle' && (
            <span
              className={cn(
                'text-xs',
                copyState === 'copied'
                  ? 'text-emerald-700 dark:text-emerald-300'
                  : 'text-red-700 dark:text-red-300',
              )}
              role="status"
            >
              {copyState === 'copied' ? 'Copied' : 'Copy failed'}
            </span>
          )}
          <Button variant="secondary" size="sm" onClick={() => void handleCopySummary()}>
            {copyState === 'copied' ? <Check className="h-4 w-4" /> : <Copy className="h-4 w-4" />}
            Copy
          </Button>
        </div>
      </div>
      {parseSummarySections(text).map((section) => (
        <section key={section.title} className="space-y-2">
          <h3 className="text-sm font-semibold">{section.title}</h3>
          <SummarySectionBody lines={section.lines} />
        </section>
      ))}
    </article>
  )
}

function parseSummarySections(text: string): SummarySection[] {
  const sections: SummarySection[] = []
  let current: SummarySection | null = null

  for (const line of text.split(/\r?\n/)) {
    const heading = line.match(/^##\s+(.+)$/)
    if (heading) {
      if (current) sections.push(current)
      current = { title: heading[1].trim(), lines: [] }
      continue
    }
    if (!current) current = { title: 'Summary', lines: [] }
    current.lines.push(line)
  }

  if (current) sections.push(current)
  return sections.filter((section) => section.title || section.lines.some((line) => line.trim()))
}

function SummarySectionBody({ lines }: { lines: string[] }) {
  const blocks = buildSummaryBlocks(lines)

  return (
    <div className="space-y-2 text-muted-foreground">
      {blocks.map((block, index) => {
        if (block.type === 'list') {
          return (
            <ul key={index} className="list-disc space-y-1 pl-5">
              {block.items.map((item) => <li key={item}>{item}</li>)}
            </ul>
          )
        }
        if (block.type === 'code') {
          return (
            <pre key={index} className="overflow-x-auto rounded-md bg-muted p-3 font-mono text-xs text-foreground">
              <code>{block.text}</code>
            </pre>
          )
        }
        return <p key={index}>{block.text}</p>
      })}
    </div>
  )
}

type SummaryBlock =
  | { type: 'paragraph'; text: string }
  | { type: 'list'; items: string[] }
  | { type: 'code'; text: string }

function buildSummaryBlocks(lines: string[]): SummaryBlock[] {
  const blocks: SummaryBlock[] = []
  let paragraph: string[] = []
  let listItems: string[] = []
  let codeLines: string[] = []
  let inCode = false

  function flushParagraph() {
    if (paragraph.length) {
      blocks.push({ type: 'paragraph', text: paragraph.join(' ') })
      paragraph = []
    }
  }

  function flushList() {
    if (listItems.length) {
      blocks.push({ type: 'list', items: listItems })
      listItems = []
    }
  }

  function flushCode() {
    if (codeLines.length) {
      blocks.push({ type: 'code', text: codeLines.join('\n') })
      codeLines = []
    }
  }

  for (const line of lines) {
    const trimmed = line.trim()

    if (trimmed.startsWith('```')) {
      if (inCode) {
        inCode = false
        flushCode()
      } else {
        flushParagraph()
        flushList()
        inCode = true
      }
      continue
    }

    if (inCode) {
      codeLines.push(line)
      continue
    }

    if (!trimmed) {
      flushParagraph()
      flushList()
      continue
    }

    if (trimmed.startsWith('- ')) {
      flushParagraph()
      listItems.push(trimmed.slice(2))
      continue
    }

    flushList()
    paragraph.push(trimmed)
  }

  flushParagraph()
  flushList()
  flushCode()
  return blocks
}

function EmptyState({ onGenerateDemo }: { onGenerateDemo: () => void }) {
  return (
    <div className="flex min-h-[300px] flex-col items-center justify-center rounded-lg border border-dashed border-border p-8 text-center">
      <Server className="h-10 w-10 text-muted-foreground" />
      <h3 className="mt-3 text-sm font-semibold">No telemetry yet</h3>
      <p className="mt-1 max-w-sm text-sm text-muted-foreground">
        Generate deterministic sample logs to see the watchdog detect a planted payment spike.
      </p>
      <Button className="mt-4" onClick={onGenerateDemo}>
        <Sparkles className="h-4 w-4" />
        Generate demo data
      </Button>
    </div>
  )
}

function EmptyPanel({ title, description }: { title: string; description: string }) {
  return (
    <div className="rounded-lg border border-dashed border-border p-6 text-center">
      <p className="text-sm font-medium">{title}</p>
      <p className="mt-1 text-sm text-muted-foreground">{description}</p>
    </div>
  )
}

function ListSkeleton() {
  return (
    <div className="space-y-2" data-testid="list-skeleton">
      <Skeleton className="h-12" />
      <Skeleton className="h-12" />
      <Skeleton className="h-12" />
    </div>
  )
}

export default App
