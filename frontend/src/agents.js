// The four analyses in everyday words. Shown wherever an agent appears, so a first-time
// visitor meets the same four questions on every page.
export const AGENTS = {
  fundamental: {
    question: 'Is the business healthy?',
    looksAt: 'Growth, profit, debt and value, taken from the yearly accounts.',
  },
  technical: {
    question: 'Which way is the price moving?',
    looksAt: 'The price history and the usual signals: averages, momentum and trend.',
  },
  news: {
    question: 'What is in the news?',
    looksAt: 'Recent stories that name the company, and whether they are good or bad for it.',
  },
  risk: {
    question: 'How risky is it?',
    looksAt: 'Price swings, past falls, debt and disagreements between the other three.',
  },
}

export const AGENT_KEYS = Object.keys(AGENTS)

const IN_WORDS = {
  fundamental: {
    strong: 'the business looks healthy', mixed: 'the business has strong and weak points', weak: 'the business looks weak',
  },
  technical: {
    upward: 'the price signals point up', mixed: 'the price has no clear direction', downward: 'the price signals point down',
  },
  news: {
    positive: 'recent news is mostly good', neutral: 'recent news is balanced', negative: 'recent news is mostly bad',
  },
  risk: { low: 'the risk is low', moderate: 'the risk is moderate', high: 'the risk is high' },
}

// The verdict as an answer to the question, so "mixed" does not leave the reader guessing.
const ANSWERS = {
  fundamental: { strong: 'Yes, strong', mixed: 'Partly', weak: 'No, weak' },
  technical: { upward: 'Up', mixed: 'No clear direction', downward: 'Down' },
  news: { positive: 'Mostly good', neutral: 'Balanced', negative: 'Mostly bad' },
  risk: { low: 'Low risk', moderate: 'Moderate risk', high: 'High risk' },
}

export function answerOf(verdicts, agent) {
  const value = verdictOf(verdicts, agent)
  if (value === null) return 'Not available'
  return ANSWERS[agent][value] ?? 'Not enough data'
}

export const verdictOf = (verdicts, agent) => (agent === 'risk' ? verdicts.risk_level : verdicts[agent]) ?? null

// "The business looks healthy, the price signals disagree and the risk is low."
export function inShort(verdicts) {
  const parts = AGENT_KEYS.map((agent) => IN_WORDS[agent][verdictOf(verdicts, agent)]).filter(Boolean)
  if (!parts.length) return ''
  const text = parts.length === 1 ? parts[0] : `${parts.slice(0, -1).join(', ')} and ${parts.at(-1)}`
  return `${text[0].toUpperCase()}${text.slice(1)}.`
}
