import type { CSSProperties } from 'react';

export type IconName = 'scope' | 'grid' | 'rows' | 'cloud' | 'database' | 'wallet' | 'shield' | 'network' | 'arrow' | 'download' | 'refresh' | 'search' | 'chevron' | 'close' | 'info' | 'filter' | 'calendar' | 'check' | 'globe' | 'sun';
const paths: Record<IconName, string[]> = {
  scope: ['M12 3v5m0 8v5M3 12h5m8 0h5', 'M19 12a7 7 0 1 1-14 0 7 7 0 0 1 14 0Z'],
  grid: ['M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z'],
  rows: ['M8 6h13M8 12h13M8 18h13M3 6h.01M3 12h.01M3 18h.01'],
  cloud: ['M7 18a5 5 0 1 1 1-9.9A7 7 0 0 1 21 12a3 3 0 0 1-1 6Z'],
  database: ['M20 6c0 2-4 3-8 3S4 8 4 6s4-3 8-3 8 1 8 3ZM4 6v12c0 2 4 3 8 3s8-1 8-3V6M4 12c0 2 4 3 8 3s8-1 8-3'],
  wallet: ['M20 8V5H5a2 2 0 0 0 0 4h16v11H5a2 2 0 0 1-2-2V7M17 13h4v4h-4z'],
  shield: ['m12 3 8 3v6c0 5-8 9-8 9s-8-4-8-9V6z', 'm8 12 3 3 5-6'],
  network: ['M9 3h6v6H9zM2 16h6v6H2zM16 16h6v6h-6zM12 9v4M5 16v-3h14v3'],
  arrow: ['M7 17 17 7M7 7h10v10'], download: ['M12 3v12m-5-5 5 5 5-5M4 16v5h16v-5'],
  refresh: ['M20 8a8 8 0 0 0-14-3L3 8m0-5v5h5M4 16a8 8 0 0 0 14 3l3-3m0 5v-5h-5'],
  search: ['M16 10a6 6 0 1 1-12 0 6 6 0 0 1 12 0Zm-1 5 6 6'],
  chevron: ['m9 5 7 7-7 7'], close: ['m6 6 12 12M6 18 18 6'],
  info: ['M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0ZM12 11v6M12 7h.01'],
  filter: ['M4 6h16M7 12h10M10 18h4'], calendar: ['M4 5h16v16H4zM8 2v6M16 2v6M4 10h16'],
  check: ['m5 12 4 4L19 6'], globe: ['M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0ZM2 12h20M12 2c5 6 5 14 0 20-5-6-5-14 0-20Z'],
  sun: ['M16 12a4 4 0 1 1-8 0 4 4 0 0 1 8 0ZM12 2v2m0 16v2M2 12h2m16 0h2M5 5l2 2m10 10 2 2M5 19l2-2M17 7l2-2'],
};
export function Icon({ name, size = 19, style }: { name: IconName; size?: number; style?: CSSProperties }) {
  return <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.65" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" style={style}>
    {paths[name].map((d, i) => <path d={d} key={i} />)}
  </svg>;
}
