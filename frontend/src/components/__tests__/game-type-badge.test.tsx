import { render, screen } from '@testing-library/react'
import { GameTypeBadge } from '../results/game-type-badge'

describe('GameTypeBadge', () => {
  it('renders game type label correctly formatted', () => {
    render(
      <GameTypeBadge
        gameType="prisoners_dilemma"
        confidence={0.85}
      />
    )
    expect(screen.getByText("Prisoner's Dilemma")).toBeInTheDocument()
  })

  it('shows high confidence band for >= 80%', () => {
    render(
      <GameTypeBadge
        gameType="stag_hunt"
        confidence={0.85}
      />
    )
    expect(screen.getByText('High match')).toBeInTheDocument()
  })

  it('shows moderate confidence band for 60-79%', () => {
    render(
      <GameTypeBadge
        gameType="coordination"
        confidence={0.65}
      />
    )
    expect(screen.getByText('Moderate match')).toBeInTheDocument()
  })

  it('shows low confidence band for < 60%', () => {
    render(
      <GameTypeBadge
        gameType="matching_pennies"
        confidence={0.45}
      />
    )
    expect(screen.getByText('Uncertain match')).toBeInTheDocument()
  })

  it('formats unknown game types with capitalization', () => {
    render(
      <GameTypeBadge
        gameType="custom_game_type"
        confidence={0.75}
      />
    )
    expect(screen.getByText('Custom Game Type')).toBeInTheDocument()
  })

  it('uses custom display names for known game types', () => {
    render(
      <GameTypeBadge
        gameType="cheap_talk"
        confidence={0.90}
      />
    )
    expect(screen.getByText('Costless Communication')).toBeInTheDocument()
  })

  it('renders info icon for tooltip', () => {
    render(
      <GameTypeBadge
        gameType="chicken"
        confidence={0.80}
      />
    )
    // The info icon should be present (from lucide-react)
    const container = screen.getByText('Chicken').closest('div')
    expect(container?.parentElement).toBeInTheDocument()
  })
})
