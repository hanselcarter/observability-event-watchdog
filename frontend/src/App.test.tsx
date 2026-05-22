import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import type { ReactNode } from 'react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import App from './App'

vi.mock('recharts', () => ({
  Area: () => null,
  AreaChart: () => <div data-testid="area-chart" />,
  CartesianGrid: () => null,
  ResponsiveContainer: ({ children }: { children: ReactNode }) => (
    <div data-testid="chart-container">{children}</div>
  ),
  Tooltip: () => null,
  XAxis: () => null,
  YAxis: () => null,
}))

const emptyList = { items: [], limit: 100, offset: 0 }

const structuredSummary = [
  '## What happened',
  'Payments exceeded the error threshold.',
  '',
  '## Likely impact',
  '- Checkout requests may fail.',
  '',
  '## Remediation',
  '- Check the payment provider.',
  '',
  '## Investigation commands',
  '- docker compose logs backend',
].join('\n')

const paymentsAnomaly = {
  id: 1,
  service: 'payments',
  bucket_start: '2026-05-17T09:00:00Z',
  bucket_end: '2026-05-17T09:05:00Z',
  metric: 'error_count',
  observed_value: 13,
  baseline_value: 0,
  z_score: 13,
  severity: 'critical',
  summary_status: 'none',
  summary_provider: null,
  summary_text: null,
  created_at: '2026-05-17T09:00:00Z',
}

const checkoutAnomaly = {
  ...paymentsAnomaly,
  id: 2,
  service: 'checkout',
  severity: 'high',
}

const okResponses: Record<string, unknown> = {
  '/health': { status: 'ok', version: '0.1.0', ai_provider: 'local' },
  '/api/summary': {
    total_events: 3,
    error_rate: 33.33,
    active_anomalies: 1,
    health_score: 76,
    ai_provider: 'local',
  },
  '/api/metrics/timeseries?bucket_minutes=5&since_minutes=360': {
    bucket_minutes: 5,
    since_minutes: 360,
    items: [
      { bucket_start: '2026-05-17T09:00:00Z', total_count: 2, error_count: 1 },
      { bucket_start: '2026-05-17T09:05:00Z', total_count: 1, error_count: 0 },
    ],
  },
  '/api/events?limit=200': {
    items: [
      {
        id: 1,
        ingestion_id: 1,
        timestamp: '2026-05-17T09:00:00Z',
        service: 'payments',
        level: 'ERROR',
        message: 'provider timeout',
        raw_line: '',
        metadata_json: null,
        created_at: '2026-05-17T09:00:00Z',
      },
    ],
    limit: 100,
    offset: 0,
  },
  '/api/anomalies': {
    items: [paymentsAnomaly],
    limit: 100,
    offset: 0,
  },
  '/api/alerts': {
    items: [
      {
        id: 1,
        anomaly_id: 1,
        status: 'simulated',
        target_url: null,
        payload_json: '{}',
        response_status: null,
        response_body: null,
        created_at: '2026-05-17T09:01:00Z',
        sent_at: '2026-05-17T09:01:00Z',
      },
    ],
    limit: 100,
    offset: 0,
  },
  '/api/ingestions': emptyList,
}

function mockFetch(responses: Record<string, unknown> = okResponses) {
  const fetchMock = vi.fn((input: RequestInfo | URL) => {
    const url = String(input)
    let body = responses[url]

    if (url === '/api/ingestions/upload') {
      body = {
        id: 99,
        source_type: 'upload',
        filename: 'dropped.log',
        stored_path: 'backend/data/uploads/dropped.log',
        checksum_sha256: 'abc',
        status: 'parsed',
        total_lines: 1,
        parsed_events: 1,
        parse_errors: 0,
        created_at: '2026-05-17T09:00:00Z',
        completed_at: '2026-05-17T09:00:01Z',
        error_message: null,
      }
    }

    if (url === '/api/anomalies/1/summary?refresh=false') {
      body = {
        anomaly_id: 1,
        summary_status: 'generated',
        summary_provider: 'local',
        summary_text: structuredSummary,
        cached: false,
      }
    }

    if (url === '/api/detect') {
      body = {
        scanned_events: 238,
        created_anomalies: 0,
        created_alerts: 0,
        anomalies: [],
      }
    }

    if (!body) {
      return Promise.resolve(new Response('not found', { status: 404 }))
    }

    return Promise.resolve(
      new Response(JSON.stringify(body), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      }),
    )
  })

  vi.stubGlobal(
    'fetch',
    fetchMock,
  )
  return fetchMock
}

function mockClipboard(writeText = vi.fn().mockResolvedValue(undefined)) {
  Object.defineProperty(navigator, 'clipboard', {
    configurable: true,
    value: { writeText },
  })

  return writeText
}

describe('Dashboard', () => {
  beforeEach(() => {
    vi.unstubAllGlobals()
  })

  afterEach(() => {
    cleanup()
    vi.unstubAllGlobals()
  })

  it('renders core dashboard sections', async () => {
    mockFetch()
    render(<App />)

    expect(await screen.findByText('Observability Event Watchdog')).toBeInTheDocument()
    expect(screen.getByText('Traffic and errors')).toBeInTheDocument()
    expect(screen.getByText('Anomaly timeline')).toBeInTheDocument()
    expect(screen.getByText('Incident summary')).toBeInTheDocument()
  })

  it('shows dashboard freshness and health score quality', async () => {
    mockFetch()
    render(<App />)

    expect(await screen.findByText(/Last updated/)).toBeInTheDocument()
    expect(await screen.findByText(/Good · Updated/)).toBeInTheDocument()
  })

  it('renders loading skeletons before data resolves', () => {
    vi.stubGlobal('fetch', vi.fn(() => new Promise(() => undefined)))
    render(<App />)

    expect(screen.getAllByTestId('summary-skeleton').length).toBeGreaterThan(0)
    expect(screen.getByTestId('chart-skeleton')).toBeInTheDocument()
  })

  it('renders empty state with no telemetry', async () => {
    mockFetch({
      ...okResponses,
      '/api/summary': {
        total_events: 0,
        error_rate: 0,
        active_anomalies: 0,
        health_score: 100,
        ai_provider: 'local',
      },
      '/api/metrics/timeseries?bucket_minutes=5&since_minutes=360': {
        bucket_minutes: 5,
        since_minutes: 360,
        items: [],
      },
      '/api/events?limit=200': emptyList,
      '/api/anomalies': emptyList,
      '/api/alerts': emptyList,
    })

    render(<App />)

    expect(await screen.findByText('No telemetry yet')).toBeInTheDocument()
    expect(screen.getByText('No anomalies yet')).toBeInTheDocument()
  })

  it('marks the selected anomaly and updates selection accessibly', async () => {
    mockFetch({
      ...okResponses,
      '/api/anomalies': {
        items: [paymentsAnomaly, checkoutAnomaly],
        limit: 100,
        offset: 0,
      },
    })

    render(<App />)

    const payments = await screen.findByRole('button', { name: /payments/i })
    const checkout = screen.getByRole('button', { name: /checkout/i })

    expect(payments).toHaveAttribute('aria-pressed', 'true')
    expect(checkout).toHaveAttribute('aria-pressed', 'false')

    fireEvent.click(checkout)

    expect(payments).toHaveAttribute('aria-pressed', 'false')
    expect(checkout).toHaveAttribute('aria-pressed', 'true')
  })

  it('generates a summary, renders structured content, and updates the action label', async () => {
    mockFetch()

    render(<App />)

    expect(await screen.findByText('No summary yet')).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: /Generate Summary/i }))

    expect(await screen.findByRole('heading', { name: 'What happened' })).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: 'Likely impact' })).toBeInTheDocument()
    expect(screen.getByText('Checkout requests may fail.')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /Regenerate/i })).toBeInTheDocument()
    expect(screen.getByRole('status')).toHaveTextContent('local summary generated')
    expect(screen.queryByText('## What happened')).not.toBeInTheDocument()
  })

  it('copies the incident summary and shows copied feedback', async () => {
    const writeText = mockClipboard()
    mockFetch()

    render(<App />)

    fireEvent.click(await screen.findByRole('button', { name: /Generate Summary/i }))
    await screen.findByRole('heading', { name: 'What happened' })

    fireEvent.click(screen.getByRole('button', { name: /Copy/i }))

    await waitFor(() => {
      expect(writeText).toHaveBeenCalledWith(structuredSummary)
    })
    expect(screen.getByText('Copied')).toBeInTheDocument()
  })

  it('shows inline feedback when copying the incident summary fails', async () => {
    mockClipboard(vi.fn().mockRejectedValue(new Error('denied')))
    mockFetch()

    render(<App />)

    fireEvent.click(await screen.findByRole('button', { name: /Generate Summary/i }))
    await screen.findByRole('heading', { name: 'What happened' })

    fireEvent.click(screen.getByRole('button', { name: /Copy/i }))

    expect(await screen.findByText('Copy failed')).toBeInTheDocument()
  })

  it('uploads dropped files from the drop zone', async () => {
    const fetchMock = mockFetch()
    render(<App />)

    const dropzone = await screen.findByTestId('upload-dropzone')
    const file = new File(['{"level":"ERROR","service":"payments","message":"failed"}'], 'dropped.log', {
      type: 'text/plain',
    })

    fireEvent.dragOver(dropzone)
    fireEvent.drop(dropzone, { dataTransfer: { files: [file] } })

    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        '/api/ingestions/upload',
        expect.objectContaining({ method: 'POST', body: expect.any(FormData) }),
      )
    })
  })

  it('explains when detection finds no new anomalies', async () => {
    mockFetch()
    render(<App />)

    fireEvent.click(await screen.findByRole('button', { name: /Run Detection/i }))

    expect(await screen.findByTestId('control-notice')).toHaveTextContent(
      'No new anomalies were created',
    )
    expect(screen.getByTestId('control-notice')).toHaveTextContent(
      '1 active anomaly is already tracked',
    )
    expect(screen.queryByLabelText('Dismiss notice')).not.toBeInTheDocument()
  })

  it('renders compact anomaly metrics and log level badges', async () => {
    mockFetch()
    render(<App />)

    const metrics = await screen.findByTestId('anomaly-metrics')
    expect(metrics).toHaveTextContent('z=13')
    expect(metrics).toHaveTextContent('observed=13')
    expect(metrics).toHaveTextContent('baseline=0')
    expect(screen.getByText('ERROR')).toHaveClass('w-fit')
  })

  it('renders error state when API fails', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(() => Promise.resolve(new Response('down', { status: 500 }))),
    )

    render(<App />)

    await waitFor(() => {
      expect(screen.getByRole('alert')).toHaveTextContent('Unable to load dashboard')
    })
  })
})
