import { render, screen } from '@testing-library/react'
import { RecommendationCard } from '../results/recommendation-card'

// Mock document.getElementById for the scroll behavior
const mockScrollIntoView = jest.fn()
const mockClassList = {
  add: jest.fn(),
  remove: jest.fn(),
}

beforeEach(() => {
  jest.clearAllMocks()
  jest.spyOn(document, 'getElementById').mockReturnValue({
    scrollIntoView: mockScrollIntoView,
    classList: mockClassList,
  } as unknown as HTMLElement)
})

afterEach(() => {
  jest.restoreAllMocks()
})

describe('RecommendationCard', () => {
  const defaultProps = {
    recommendation: 'Cooperate with your opponent. This is the optimal strategy based on the Nash equilibrium.',
    outcome: "Expected payoffs: {'p1': 4.0, 'p2': 4.0}",
    confidence: 0.85,
    isVerified: true,
  }

  it('renders recommendation text', () => {
    render(<RecommendationCard {...defaultProps} />)
    expect(screen.getByText(/Cooperate with your opponent/)).toBeInTheDocument()
  })

  it('displays confidence level', () => {
    render(<RecommendationCard {...defaultProps} />)
    expect(screen.getByText('High confidence')).toBeInTheDocument()
  })

  it('shows moderate confidence for 60-79%', () => {
    render(<RecommendationCard {...defaultProps} confidence={0.65} />)
    expect(screen.getByText('Moderate confidence')).toBeInTheDocument()
  })

  it('labels AI-estimated answers instead of showing a verified badge', () => {
    render(
      <RecommendationCard
        {...defaultProps}
        verificationStatus="verified"
        solverType="llm_fallback"
        solverNote="Signaling payoffs incomplete"
      />
    )
    expect(screen.getByText('AI estimate, not verified')).toBeInTheDocument()
    expect(screen.queryByText('Maths checked')).not.toBeInTheDocument()
  })

  it('shows low confidence for < 60%', () => {
    render(<RecommendationCard {...defaultProps} confidence={0.45} />)
    expect(screen.getByText('Low confidence')).toBeInTheDocument()
  })

  it('renders the maths-checked badge when verified', () => {
    render(<RecommendationCard {...defaultProps} verificationStatus="verified" />)
    expect(screen.getByText('Maths checked')).toBeInTheDocument()
  })

  it('renders Review needed badge when verification failed', () => {
    render(
      <RecommendationCard
        {...defaultProps}
        isVerified={false}
        verificationStatus="failed"
      />
    )
    expect(screen.getByText('Review needed')).toBeInTheDocument()
  })

  it('renders no verification badge when skipped', () => {
    render(
      <RecommendationCard
        {...defaultProps}
        isVerified={false}
        verificationStatus="skipped"
      />
    )
    expect(screen.queryByText('Maths checked')).not.toBeInTheDocument()
    expect(screen.queryByText('Review needed')).not.toBeInTheDocument()
  })

  it('extracts strategy name from recommendation', () => {
    render(<RecommendationCard {...defaultProps} />)
    // First sentence becomes the strategy header
    expect(screen.getByText('Cooperate with your opponent')).toBeInTheDocument()
  })

  it('displays expected outcome section', () => {
    render(<RecommendationCard {...defaultProps} />)
    expect(screen.getByText('Expected outcome')).toBeInTheDocument()
  })

  it('parses and displays player payoffs correctly', () => {
    render(<RecommendationCard {...defaultProps} />)
    // The component should parse the payoffs and display player names
    expect(screen.getByText('Player 1')).toBeInTheDocument()
    expect(screen.getByText('Player 2')).toBeInTheDocument()
  })

  it('displays equilibrium when provided', () => {
    const equilibrium = {
      strategies: { p1: 'Cooperate', p2: 'Cooperate' },
      payoffs: { p1: 4, p2: 4 },
      type: 'nash_equilibrium',
    }
    render(<RecommendationCard {...defaultProps} equilibrium={equilibrium} />)
    expect(screen.getByText('Equilibrium')).toBeInTheDocument()
    expect(screen.getByText('Cooperate')).toBeInTheDocument()
  })

  it('displays risk note when caveats are provided', () => {
    render(
      <RecommendationCard
        {...defaultProps}
        caveats="This assumes both players are rational actors.\nOther considerations apply."
      />
    )
    expect(screen.getByText('Risk consideration')).toBeInTheDocument()
    expect(screen.getByText(/This assumes both players are rational actors/)).toBeInTheDocument()
  })

  it('shows See in chart button by default', () => {
    render(<RecommendationCard {...defaultProps} />)
    expect(screen.getByText('See in chart')).toBeInTheDocument()
  })

  it('hides See in chart button when showVizLink is false', () => {
    render(<RecommendationCard {...defaultProps} showVizLink={false} />)
    expect(screen.queryByText('See in chart')).not.toBeInTheDocument()
  })
})
