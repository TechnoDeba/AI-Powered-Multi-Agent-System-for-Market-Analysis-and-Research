const WIDTHS = ['w-full', 'w-11/12', 'w-4/5', 'w-2/3']

// Says what is being loaded and keeps the space, so the page does not jump when the data arrives.
export default function Loading({ children = 'Loading…', lines = 3 }) {
  return (
    <div aria-busy="true">
      <p className="text-sm text-slate-500">{children}</p>
      <div aria-hidden="true" className="mt-3 animate-pulse space-y-2.5">
        {Array.from({ length: lines }, (_, i) => (
          <div key={i} className={`h-3.5 rounded bg-slate-200 ${WIDTHS[i % WIDTHS.length]}`} />
        ))}
      </div>
    </div>
  )
}
