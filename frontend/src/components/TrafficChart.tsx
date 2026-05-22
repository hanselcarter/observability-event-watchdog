import { useEffect, useRef, useState } from 'react'
import {
  Area,
  AreaChart,
  CartesianGrid,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'

export type TrafficChartPoint = {
  time: string
  total: number
  errors: number
}

type TrafficChartProps = {
  data: TrafficChartPoint[]
}

export default function TrafficChart({ data }: TrafficChartProps) {
  const containerRef = useRef<HTMLDivElement>(null)
  const [size, setSize] = useState({ width: 0, height: 300 })

  useEffect(() => {
    const element = containerRef.current
    if (!element) return undefined

    const updateSize = () => {
      const rect = element.getBoundingClientRect()
      if (rect.width > 0 && rect.height > 0) {
        setSize({
          width: Math.floor(rect.width),
          height: Math.floor(rect.height),
        })
      }
    }

    updateSize()

    if (typeof ResizeObserver === 'undefined') {
      return undefined
    }

    const observer = new ResizeObserver(updateSize)
    observer.observe(element)
    return () => observer.disconnect()
  }, [])

  return (
    <div ref={containerRef} className="h-[300px] min-h-[300px] w-full min-w-0 overflow-hidden">
      {size.width > 0 ? (
        <AreaChart data={data} width={size.width} height={size.height}>
          <defs>
            <linearGradient id="total" x1="0" x2="0" y1="0" y2="1">
              <stop offset="5%" stopColor="#2563eb" stopOpacity={0.28} />
              <stop offset="95%" stopColor="#2563eb" stopOpacity={0.02} />
            </linearGradient>
            <linearGradient id="errors" x1="0" x2="0" y1="0" y2="1">
              <stop offset="5%" stopColor="#dc2626" stopOpacity={0.32} />
              <stop offset="95%" stopColor="#dc2626" stopOpacity={0.02} />
            </linearGradient>
          </defs>
          <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" />
          <XAxis dataKey="time" tickLine={false} axisLine={false} fontSize={12} />
          <YAxis tickLine={false} axisLine={false} fontSize={12} />
          <Tooltip contentStyle={{ borderRadius: 8, border: '1px solid hsl(var(--border))' }} />
          <Area type="monotone" dataKey="total" stroke="#2563eb" fill="url(#total)" strokeWidth={2} name="Total events" />
          <Area type="monotone" dataKey="errors" stroke="#dc2626" fill="url(#errors)" strokeWidth={2} name="Errors" />
        </AreaChart>
      ) : (
        <div className="h-full w-full" data-testid="chart-measure-placeholder" />
      )}
    </div>
  )
}
