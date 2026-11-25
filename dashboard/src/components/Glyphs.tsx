export function Padlock({ className }: { className?: string }) {
  return (
    <svg className={className} width="28" height="28" viewBox="0 0 28 24" aria-hidden="true" focusable="false">
      <path
        d="M9 12V9a5 5 0 0 1 10 0v3"
        fill="none"
        stroke="currentColor"
        strokeWidth="2.4"
        strokeLinecap="round"
      />
      <rect x="6.5" y="12" width="15" height="11" rx="2.6" fill="currentColor" />
      <circle cx="14" cy="17.5" r="1.8" fill="var(--soil, #131022)" />
    </svg>
  )
}
