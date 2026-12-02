type LogoProps = {
  size?: number
}

export function Logo({ size = 16 }: LogoProps) {
  return (
    <svg
      className="logo"
      width={size}
      height={size}
      viewBox="0 0 16 16"
      fill="none"
      aria-hidden="true"
    >
      <rect x="1.75" y="1.75" width="12.5" height="12.5" stroke="currentColor" strokeWidth="1.25" />
      <path d="M8 1.75V8H14.25" stroke="currentColor" strokeWidth="1.25" />
    </svg>
  )
}
