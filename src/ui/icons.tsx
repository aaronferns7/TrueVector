import type { SourceId } from '../data/scenario'

const common = { fill: 'none', stroke: 'currentColor', strokeWidth: 1.7, strokeLinecap: 'round' as const, strokeLinejoin: 'round' as const }

export function SourceIcon({ id, size = 22 }: { id: SourceId; size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" {...common} aria-hidden>
      {id === 'gps' && (
        <>
          <rect x="9" y="9" width="6" height="6" rx="1" transform="rotate(45 12 12)" />
          <path d="M5 5l3 3M16 16l3 3M3.5 9.5l3-3 3 3-3 3zM14.5 17.5l3-3 3 3-3 3z" />
        </>
      )}
      {id === 'ins' && (
        <>
          <circle cx="12" cy="12" r="6.5" />
          <circle cx="12" cy="12" r="2" />
          <path d="M12 2.5v4M12 17.5v4M2.5 12h4M17.5 12h4" />
        </>
      )}
      {id === 'magnav' && <path d="M6 4v8a6 6 0 0 0 12 0V4M6 8h3M15 8h3M9 4v8a3 3 0 0 0 6 0V4" />}
      {id === 'vision' && (
        <>
          <path d="M3 8.5A2.5 2.5 0 0 1 5.5 6H8l1.5-2h5L16 6h2.5A2.5 2.5 0 0 1 21 8.5v8a2.5 2.5 0 0 1-2.5 2.5h-13A2.5 2.5 0 0 1 3 16.5z" />
          <circle cx="12" cy="12.5" r="3.5" />
        </>
      )}
      {id === 'terrain' && <path d="M2.5 19l6-10 4 6 2.5-3.5 6.5 7.5zM8.5 9l1.5 2.4" />}
    </svg>
  )
}

export function Icon({ name, size = 20 }: { name: string; size?: number }) {
  const paths: Record<string, React.ReactNode> = {
    play: <path d="M8 5.5v13l10.5-6.5z" fill="currentColor" stroke="none" />,
    pause: (
      <>
        <rect x="7" y="5.5" width="3.5" height="13" rx="1" fill="currentColor" stroke="none" />
        <rect x="13.5" y="5.5" width="3.5" height="13" rx="1" fill="currentColor" stroke="none" />
      </>
    ),
    plus: <path d="M12 5v14M5 12h14" />,
    minus: <path d="M5 12h14" />,
    recenter: (
      <>
        <circle cx="12" cy="12" r="3" />
        <path d="M12 2v4M12 18v4M2 12h4M18 12h4" />
      </>
    ),
    focus: <path d="M4 9V5a1 1 0 0 1 1-1h4M15 4h4a1 1 0 0 1 1 1v4M20 15v4a1 1 0 0 1-1 1h-4M9 20H5a1 1 0 0 1-1-1v-4" />,
    check: <path d="M5 12.5l4.5 4.5L19 7.5" />,
    warn: <path d="M12 4l9 16H3zM12 10v4.5M12 17.5v.01" />,
    shield: <path d="M12 3l7.5 3v5.5c0 4.5-3.2 8-7.5 9.5-4.3-1.5-7.5-5-7.5-9.5V6zM9 12l2 2 4-4" />,
    bell: <path d="M6 16V11a6 6 0 0 1 12 0v5l1.5 2h-15zM10 20.5a2.2 2.2 0 0 0 4 0" />,
    layers: <path d="M12 3l9 5-9 5-9-5zM3 13l9 5 9-5" />,
    back: <path d="M15 5l-7 7 7 7" />,
    chevron: <path d="M9 5l7 7-7 7" />,
    plane: <path d="M12 3c.9 0 1.5.8 1.5 1.8V10l7 4v2l-7-2.2V18l2 1.5V21L12 20l-3.5 1v-1.5l2-1.5v-4.2L3.5 16v-2l7-4V4.8C10.5 3.8 11.1 3 12 3z" />,
    moon: <path d="M20 14.5A8 8 0 1 1 9.5 4a6.5 6.5 0 0 0 10.5 10.5z" />,
  }
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" {...common} aria-hidden>
      {paths[name]}
    </svg>
  )
}

export function Mark({ size = 28 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="-70 -70 140 140" aria-hidden>
      <circle r="58" fill="none" stroke="#22E5FF" strokeWidth="10" />
      <path d="M0,-36 L30,30 L0,14 L-30,30 Z" fill="#22E5FF" />
    </svg>
  )
}
