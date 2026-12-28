// Line icons, drawn here so that no icon package is needed. They are decoration: the text next to them says the same.
const PATHS = {
  fundamental: 'M4 21V9l8-5 8 5v12M2 21h20M9 21v-5h6v5M9 11.5h.01M15 11.5h.01',
  technical: 'M3 3v18h18M7 15l4-5 3 3 6-7M15.500 6H20v4.500',
  news: 'M4 5h13v14H6a2 2 0 0 1-2-2zM17 9h3v8a2 2 0 0 1-2 2M7.500 9h6M7.500 12.500h6M7.500 16h4',
  risk: 'M12 3l8 3v6c0 4.500-3.200 7.800-8 9-4.800-1.200-8-4.500-8-9V6zM12 8v4.500M12 16h.01',
  report: 'M6 3h8l4 4v14H6zM14 3v4h4M9 12h6M9 16h6',
  progress: 'M5 5h5v5H5zM14 14h5v5h-5zM10 7.500h6.500V14',
}

export default function Icon({ name, className = 'h-5 w-5' }) {
  return (
    <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round" className={`shrink-0 ${className}`}>
      <path d={PATHS[name]} />
    </svg>
  )
}
