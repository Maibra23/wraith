import { render, screen } from '@testing-library/react'
import { PayoffMatrix } from '../visualization/payoff-matrix'

describe('PayoffMatrix', () => {
  const pd = {
    rows: ['Help', 'Skip'],
    cols: ['Help', 'Skip'],
    cells: [
      [{ p1: 200, p2: 200 }, { p1: -100, p2: 300 }],
      [{ p1: 300, p2: -100 }, { p1: -50, p2: -50 }],
    ],
    player1Label: 'Alex',
    player2Label: 'Sam',
  }

  it('labels the equilibrium as an equilibrium, never as the best outcome', () => {
    render(<PayoffMatrix {...pd} marks={[{ row: 1, col: 1, label: 'Equilibrium' }]} />)
    expect(screen.getByText('Equilibrium')).toBeInTheDocument()
    expect(screen.queryByText(/Best outcome/)).not.toBeInTheDocument()
  })

  it('marks every equilibrium it is given', () => {
    render(
      <PayoffMatrix
        {...pd}
        marks={[
          { row: 0, col: 0, label: 'Sustained by repetition' },
          { row: 1, col: 1, label: 'One-round equilibrium' },
        ]}
      />
    )
    expect(screen.getByText('Sustained by repetition')).toBeInTheDocument()
    expect(screen.getByText('One-round equilibrium')).toBeInTheDocument()
  })
})
