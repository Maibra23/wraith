import { render, screen, fireEvent } from '@testing-library/react'
import { ValidationDialog, validateScenario } from '../input/validation-dialog'

describe('ValidationDialog', () => {
  const defaultValidation = {
    playersDetected: true,
    actionsDetected: true,
    payoffsDetected: true,
    timingDetected: true,
    hasNumbers: true,
    length: 250,
  }

  const partialValidation = {
    playersDetected: true,
    actionsDetected: false,
    payoffsDetected: true,
    timingDetected: false,
    hasNumbers: true,
    length: 150,
  }

  const defaultProps = {
    open: true,
    onOpenChange: jest.fn(),
    validation: defaultValidation,
    onContinue: jest.fn(),
    onEdit: jest.fn(),
  }

  beforeEach(() => {
    jest.clearAllMocks()
  })

  it('does not render when open is false', () => {
    render(<ValidationDialog {...defaultProps} open={false} />)
    expect(screen.queryByText('Add what each outcome is worth')).not.toBeInTheDocument()
  })

  it('renders validation dialog when open', () => {
    render(<ValidationDialog {...defaultProps} />)
    expect(screen.getByText('Add what each outcome is worth')).toBeInTheDocument()
  })

  it('shows all validation items', () => {
    render(<ValidationDialog {...defaultProps} />)
    expect(screen.getByText('Who is deciding')).toBeInTheDocument()
    expect(screen.getByText('The choices')).toBeInTheDocument()
    expect(screen.getByText('What each outcome is worth')).toBeInTheDocument()
    // Timing is optional and no longer listed
    expect(screen.queryByText(/Timing/)).not.toBeInTheDocument()
  })

  it('shows success message when all validation passes', () => {
    render(<ValidationDialog {...defaultProps} />)
    expect(screen.getByText(/Your scenario looks complete/i)).toBeInTheDocument()
  })

  it('shows warning message when some validations fail', () => {
    render(
      <ValidationDialog
        {...defaultProps}
        validation={partialValidation}
      />
    )
    expect(screen.getByText(/The answer is computed from numbers/i)).toBeInTheDocument()
  })

  it('calls onContinue and onOpenChange when Continue button is clicked', () => {
    const onContinue = jest.fn()
    const onOpenChange = jest.fn()
    render(
      <ValidationDialog
        {...defaultProps}
        onContinue={onContinue}
        onOpenChange={onOpenChange}
      />
    )

    fireEvent.click(screen.getByText('Continue anyway'))
    expect(onContinue).toHaveBeenCalled()
    expect(onOpenChange).toHaveBeenCalledWith(false)
  })

  it('calls onEdit and onOpenChange when Edit button is clicked', () => {
    const onEdit = jest.fn()
    const onOpenChange = jest.fn()
    render(
      <ValidationDialog
        {...defaultProps}
        onEdit={onEdit}
        onOpenChange={onOpenChange}
      />
    )

    fireEvent.click(screen.getByText('Edit scenario'))
    expect(onEdit).toHaveBeenCalled()
    expect(onOpenChange).toHaveBeenCalledWith(false)
  })

  it('shows length indicator', () => {
    render(<ValidationDialog {...defaultProps} />)
    expect(screen.getByText(/250 characters/i)).toBeInTheDocument()
  })
})

describe('validateScenario', () => {
  it('detects players in scenario text', () => {
    const result = validateScenario('Alice and Bob are playing a game')
    expect(result.playersDetected).toBe(true)
  })

  it('detects actions in scenario text', () => {
    const result = validateScenario('They can choose to cooperate or defect')
    expect(result.actionsDetected).toBe(true)
  })

  it('detects payoffs with numbers', () => {
    const result = validateScenario('Player 1 earns $50 if they cooperate')
    expect(result.payoffsDetected).toBe(true)
    expect(result.hasNumbers).toBe(true)
  })

  it('detects timing indicators', () => {
    // The regex matches "simultaneous" (not "simultaneously" - partial match)
    const result = validateScenario('Players make a simultaneous decision')
    expect(result.timingDetected).toBe(true)
  })

  it('returns correct length', () => {
    const result = validateScenario('  hello world  ')
    expect(result.length).toBe(11) // trimmed length
  })
})
