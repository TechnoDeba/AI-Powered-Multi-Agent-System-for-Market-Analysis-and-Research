import { AGENTS } from '../agents'
import Icon from './icons'

// One line above an analysis: the question it answers and what it looks at.
export default function AgentIntro({ agent }) {
  const { question, looksAt } = AGENTS[agent]
  return (
    <div className="flex items-center gap-3">
      <span className="rounded-lg bg-brand-100 p-2.5 text-brand-700"><Icon name={agent} className="h-6 w-6" /></span>
      <div>
        <p className="text-lg font-semibold">{question}</p>
        <p className="text-sm text-slate-600">{looksAt}</p>
      </div>
    </div>
  )
}
