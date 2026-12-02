import type { ReactNode } from 'react'

type ButtonProps = {
  children: ReactNode
  disabled?: boolean
}

export function Button({ children, disabled = false }: ButtonProps) {
  return (
    <button type="button" className="button" disabled={disabled}>
      {children}
    </button>
  )
}
