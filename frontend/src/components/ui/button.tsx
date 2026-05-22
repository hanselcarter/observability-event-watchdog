import type { ButtonHTMLAttributes } from 'react'

import { cn } from '../../lib/utils'

type ButtonProps = ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: 'primary' | 'secondary' | 'ghost' | 'danger'
  size?: 'sm' | 'md' | 'icon'
}

export function Button({
  className,
  variant = 'primary',
  size = 'md',
  ...props
}: ButtonProps) {
  return (
    <button
      className={cn(
        'inline-flex items-center justify-center gap-2 rounded-lg border text-sm font-medium transition disabled:pointer-events-none disabled:opacity-50',
        variant === 'primary' &&
          'border-primary bg-primary text-primary-foreground hover:bg-blue-700',
        variant === 'secondary' &&
          'border-border bg-card text-foreground hover:bg-muted',
        variant === 'ghost' && 'border-transparent bg-transparent hover:bg-muted',
        variant === 'danger' && 'border-red-600 bg-red-600 text-white hover:bg-red-700',
        size === 'sm' && 'h-8 px-3',
        size === 'md' && 'h-10 px-4',
        size === 'icon' && 'h-9 w-9',
        className,
      )}
      {...props}
    />
  )
}
