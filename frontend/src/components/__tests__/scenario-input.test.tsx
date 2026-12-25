import { render, screen, fireEvent } from '@testing-library/react'
import { ScenarioInput } from '../input/scenario-input'

describe('ScenarioInput', () => {
  const defaultProps = {
    value: '',
    onChange: jest.fn(),
    onSubmit: jest.fn(),
  }

  beforeEach(() => {
    jest.clearAllMocks()
  })

  it('renders textarea with default placeholder', () => {
    render(<ScenarioInput {...defaultProps} />)
    const textarea = screen.getByRole('textbox')
    expect(textarea).toBeInTheDocument()
    expect(textarea).toHaveAttribute('placeholder')
  })

  it('says that the text is sent to an outside model', () => {
    render(<ScenarioInput {...defaultProps} />)
    expect(screen.getByRole('textbox')).toHaveAccessibleDescription(
      'Your text is sent to an outside AI language model. Please leave out names and other personal details.'
    )
  })

  it('calls onChange when text is entered', () => {
    const handleChange = jest.fn()
    render(
      <ScenarioInput
        value=""
        onChange={handleChange}
        onSubmit={() => {}}
      />
    )
    fireEvent.change(screen.getByRole('textbox'), { target: { value: 'test input' } })
    expect(handleChange).toHaveBeenCalledWith('test input')
  })

  it('shows validation feedback for empty input', () => {
    render(<ScenarioInput {...defaultProps} />)
    expect(screen.getByText(/Start with: Who are the players/i)).toBeInTheDocument()
  })

  it('shows character count', () => {
    render(<ScenarioInput {...defaultProps} value="hello" />)
    expect(screen.getByText('5 chars')).toBeInTheDocument()
  })

  it('shows too-short feedback when input is very short', () => {
    render(<ScenarioInput {...defaultProps} value="abc" />)
    expect(screen.getByText(/more characters to analyze/i)).toBeInTheDocument()
  })

  it('shows complexity meter badges when showComplexityMeter is true', () => {
    const longInput = 'Alice and Bob must decide whether to cooperate or compete.'
    render(<ScenarioInput {...defaultProps} value={longInput} showComplexityMeter={true} />)

    expect(screen.getByText(/Players/)).toBeInTheDocument()
    expect(screen.getByText(/Actions/)).toBeInTheDocument()
    expect(screen.getByText(/Payoffs/)).toBeInTheDocument()
    expect(screen.getByText(/Timing/)).toBeInTheDocument()
  })

  it('detects players correctly in complexity meter', () => {
    const inputWithPlayers = 'Alice and Bob must decide whether to cooperate.'
    render(<ScenarioInput {...defaultProps} value={inputWithPlayers} showComplexityMeter={true} />)

    // The Players badge should show a checkmark
    const playersBadge = screen.getByText(/Players/)
    expect(playersBadge.parentElement).toHaveTextContent(/✓/)
  })

  it('can be disabled', () => {
    render(<ScenarioInput {...defaultProps} disabled={true} />)
    expect(screen.getByRole('textbox')).toBeDisabled()
  })

  it('accepts custom placeholder', () => {
    render(
      <ScenarioInput
        {...defaultProps}
        placeholder="Enter your scenario here"
      />
    )
    expect(screen.getByPlaceholderText('Enter your scenario here')).toBeInTheDocument()
  })
})
