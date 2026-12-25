import { render, screen } from '@testing-library/react'
import { RecommendationDetails, Verdict } from '../results/recommendation-card'
import { VisualizationTabs, renderVisualization } from '../visualization/visualization-tabs'
import { equilibriumMarks } from '../visualization/payoff-matrix'

const labels = { player_1: 'You', player_2: 'Sam' }
const verdict = {
  recommendation: 'Not help',
  outcome: "Expected payoffs: {'player_1': 4.0, 'player_2': 4.0}",
  confidence: 0.85,
  isVerified: true,
  gameType: 'prisoners_dilemma',
  playerLabels: labels,
}
const sevenPlayers = `Expected payoffs: {${[1, 2, 3, 4, 5, 6, 7].map((n) => `'player_${n}': ${n * 11}`).join(', ')}}`

describe('Verdict', () => {
  it('puts the recommended move in the page heading', () => {
    render(<Verdict {...verdict} />)
    expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent('Recommended move Not help')
    expect(screen.getByText('Expected payoffs')).toBeInTheDocument()
    expect(screen.getByText('Maths checked')).toBeInTheDocument()
  })

  it('calls the parts of a shared cost by their name', () => {
    render(<Verdict {...verdict} outcome="Cost shares: {'player_1': 10.0, 'player_2': 14.999999999999998}" />)
    expect(screen.getByText('Cost shares')).toBeInTheDocument()
    expect(screen.getByText('15')).toBeInTheDocument()
  })

  it('makes a long move smaller than a short one', () => {
    const long = 'Offer to split the rent by room size and keep the shared bills equal for the year'
    const { rerender } = render(<Verdict {...verdict} />)
    expect(screen.getByText('Not help')).toHaveClass('text-[40px]')
    rerender(<Verdict {...verdict} recommendation={long} />)
    expect(screen.getByText(long)).toHaveClass('text-[21px]')
  })

  it('shows a large bid exactly and leaves years and decimals alone', () => {
    render(<Verdict {...verdict} recommendation="bid 16250000.00" outcome="You win at 16250000.00 in 2026 with chance 0.12345" />)
    expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent('Bid 16,250,000')
    expect(screen.getByText('You win at 16,250,000 in 2026 with chance 0.12345')).toBeInTheDocument()
  })

  it('drops empty decimals', () => {
    render(<Verdict {...verdict} recommendation="bid 400.00" outcome="Average 33,333.33, at most 100,000.00." />)
    expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent('Bid 400')
    expect(screen.getByText('Average 33,333.33, at most 100,000.')).toBeInTheDocument()
  })

  it('says when the AI estimated the answer', () => {
    render(<Verdict {...verdict} verificationStatus="verified" solverType="llm_fallback" />)
    expect(screen.getByText('AI estimate, not verified')).toBeInTheDocument()
    expect(screen.queryByText('Maths checked')).not.toBeInTheDocument()
  })

  it('leaves the payoffs of more than six players to the details panel', () => {
    const { unmount } = render(<Verdict {...verdict} outcome={sevenPlayers} />)
    expect(screen.queryByText('Expected payoffs')).not.toBeInTheDocument()
    unmount()
    render(<RecommendationDetails outcome={sevenPlayers} confidence={0.85} />)
    expect(screen.getByText('Expected payoffs')).toBeInTheDocument()
    expect(screen.getByText('77')).toBeInTheDocument()
  })
})

describe('RecommendationDetails', () => {
  it('shows the risk note and how well the situation fits', () => {
    render(<RecommendationDetails outcome={verdict.outcome} confidence={0.65} caveats="- Check the numbers first." />)
    expect(screen.getByRole('heading', { name: 'Behind the recommendation' })).toBeInTheDocument()
    expect(screen.getByText('Check the numbers first.')).toBeInTheDocument()
    expect(screen.getByText(/\(65%\)/)).toBeInTheDocument()
    // Payoffs of two players are already in the verdict
    expect(screen.queryByText('Expected payoffs')).not.toBeInTheDocument()
  })
})

describe('payoff matrix on the results page', () => {
  const equilibrium = {
    type: 'pure_nash',
    strategies: { player_1: 'Skip', player_2: 'Skip' },
    payoffs: { player_1: 4, player_2: 4 },
  }
  const data = {
    type: 'matrix' as const,
    title: 'Payoff Matrix',
    description: 'Shows payoffs',
    data: {
      rows: ['Help', 'Skip'],
      cols: ['Help', 'Skip'],
      cells: [
        [{ p1: 7, p2: 7 }, { p1: 0, p2: 10 }],
        [{ p1: 10, p2: 0 }, { p1: 4, p2: 4 }],
      ],
      player1_id: 'player_1',
      player2_id: 'player_2',
      player1_label: 'You',
      player2_label: 'Sam',
    },
    priority: 'primary' as const,
  }

  it('finds the equilibrium cell in older results that did not list it', () => {
    expect(equilibriumMarks(equilibrium, ['Help', 'Skip'], ['Help', 'Skip'], 'player_1', 'player_2')).toEqual([
      { row: 1, col: 1, label: 'Equilibrium' },
    ])
    expect(equilibriumMarks(null, ['Help'], ['Help'])).toEqual([])
  })

  it('uses the board on screen and the old matrix in print', () => {
    const { unmount } = render(<VisualizationTabs data={data} equilibrium={equilibrium} />)
    expect(screen.getAllByTestId('move-arrow')).toHaveLength(4)
    expect(screen.getByRole('rowheader', { name: 'You: Skip' })).toBeInTheDocument()
    unmount()
    render(<>{renderVisualization(data, equilibrium, undefined, true)}</>)
    expect(screen.getByText('Equilibrium')).toBeInTheDocument()
    expect(screen.queryAllByTestId('move-arrow')).toHaveLength(0)
  })
})
