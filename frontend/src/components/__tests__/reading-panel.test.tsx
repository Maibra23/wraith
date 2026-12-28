import { render, screen, fireEvent } from '@testing-library/react'
import { ReadingPanel, parseDraftNumber, readingSummary } from '../results/reading-panel'
import { summarizeOutcome } from '../results/recommendation-card'
import type { Reading } from '@/types/analysis'

const reading: Reading = {
  entries: [
    { id: 'P0', group: 'Payoffs', label: 'Driver when: Pay, Check', value: -6, source: 'text' },
    { id: 'P1', group: 'Payoffs', label: 'City when: Pay, Check', value: 6, source: 'text' },
    { id: 'P2', group: 'Payoffs', label: 'Driver when: Evade, Check', value: -40, source: 'text' },
    { id: 'P3', group: 'Payoffs', label: 'City when: Evade, Check', value: 30, source: 'text' },
    { id: 'O:player_1', group: 'Fallback if there is no deal', label: 'Driver', value: 0, source: 'text' },
  ],
  matrix: {
    row_player: 'Driver',
    col_player: 'City',
    rows: ['Pay', 'Evade'],
    cols: ['Check'],
    cells: [[{ p1: 'P0', p2: 'P1' }], [{ p1: 'P2', p2: 'P3' }]],
  },
}

function openPanel(onCorrect = jest.fn()) {
  render(<ReadingPanel reading={reading} onCorrect={onCorrect} isCorrecting={false} />)
  fireEvent.click(screen.getByText('Check our reading'))
  return onCorrect
}

describe('ReadingPanel', () => {
  it('never says an inferred number came from the text', () => {
    const inferred = reading.entries.map((e) => ({ ...e, source: 'inferred' as const }))
    expect(readingSummary(inferred)).toBe('5 numbers inferred from your description')
    expect(readingSummary([...inferred.slice(0, 2), ...reading.entries.slice(2)])).toBe('3 numbers taken from your text, 2 inferred')
  })

  it('makes no claim about numbers whose source was never recorded', () => {
    const old = reading.entries.map((e) => ({ ...e, source: undefined }))
    expect(readingSummary(old)).toBe('5 numbers used for the answer')
    expect(readingSummary([...reading.entries.slice(1), { ...old[0], source: null }])).toBe('5 numbers used for the answer')
  })

  it('counts one number in the singular and names the ones the user changed', () => {
    const [first, second, third] = reading.entries
    expect(readingSummary([first])).toBe('1 number taken from your text')
    expect(readingSummary([first, { ...second, source: 'inferred' }, { ...third, source: 'changed' }])).toBe(
      '1 number taken from your text, 1 inferred, 1 changed by you'
    )
  })

  it('marks inferred and changed numbers with words, in the table and in the list', () => {
    const entries = reading.entries.map((e) => ({
      ...e,
      source: e.id === 'P1' ? ('inferred' as const) : e.id === 'O:player_1' ? ('changed' as const) : e.source,
    }))
    render(<ReadingPanel reading={{ ...reading, entries }} onCorrect={jest.fn()} isCorrecting={false} />)
    fireEvent.click(screen.getByText('Check our reading'))
    expect(screen.getByLabelText("City's payoff for Pay and Check")).toHaveAccessibleDescription('inferred')
    expect(screen.getByLabelText('Driver')).toHaveAccessibleDescription('changed by you')
    expect(screen.getByLabelText("Driver's payoff for Pay and Check")).not.toHaveAccessibleDescription()
  })

  it('is collapsed until opened and says how many numbers were read', () => {
    render(<ReadingPanel reading={reading} onCorrect={jest.fn()} isCorrecting={false} />)
    expect(screen.getByText('5 numbers taken from your text')).toBeInTheDocument()
    expect(screen.queryByLabelText(/City's payoff for Pay and Check/)).not.toBeInTheDocument()
  })

  it('shows two-player payoffs as an editable table and other numbers as a list', () => {
    openPanel()
    expect(screen.getByLabelText("City's payoff for Pay and Check")).toHaveValue('6')
    expect(screen.getByText('Fallback if there is no deal')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Re-solve' })).toBeDisabled()
  })

  it('sends only the changed numbers', () => {
    const onCorrect = openPanel()
    fireEvent.change(screen.getByLabelText("City's payoff for Pay and Check"), { target: { value: '-4' } })
    const button = screen.getByRole('button', { name: 'Re-solve with 1 change' })
    fireEvent.click(button)
    expect(onCorrect).toHaveBeenCalledWith({ P1: -4 })
  })

  it('blocks re-solving while a box is not a number, and can undo', () => {
    openPanel()
    const box = screen.getByLabelText("Driver's payoff for Evade and Check")
    fireEvent.change(box, { target: { value: 'abc' } })
    expect(screen.getByText('Enter a number in every box.')).toBeInTheDocument()
    fireEvent.change(box, { target: { value: '-50' } })
    fireEvent.click(screen.getByText(/Undo changes/))
    expect(box).toHaveValue('-40')
  })

  it('gives every outcome a row, also for a result saved with only the matrix', () => {
    openPanel()
    expect(screen.getAllByRole('row')).toHaveLength(2 + 2)
    expect(screen.getByRole('rowheader', { name: 'Evade Check' })).toBeInTheDocument()
  })

  describe('with three players', () => {
    const players = ['You', "Bella's", 'Nord']
    const choices = ['Open', 'Stay closed']
    const rows = choices.flatMap((a) => choices.flatMap((b) => choices.map((c) => [a, b, c]))).map((row, r) => ({
      choices: row,
      entries: players.map((_, i) => `P${3 * r + i}`),
    }))
    const cafes: Reading = {
      entries: rows.flatMap((row) =>
        row.entries.map((id, i) => ({
          id,
          group: 'Payoffs',
          label: `${players[i]} when: ${row.choices.join(', ')}`,
          value: row.choices[i] === 'Open' ? 100 : 0,
          source: 'inferred' as const,
        }))
      ),
      table: { players, rows },
    }

    it('shows one table with a column per player and no list below it', () => {
      render(<ReadingPanel reading={cafes} onCorrect={jest.fn()} />)
      fireEvent.click(screen.getByText('Check our reading'))
      expect(screen.getAllByRole('columnheader').slice(-3).map((h) => h.textContent)).toEqual(players)
      expect(screen.getAllByRole('row')).toHaveLength(2 + 8)
      expect(screen.getAllByRole('textbox')).toHaveLength(24)
      expect(screen.queryByRole('listitem')).not.toBeInTheDocument()
    })

    it('says whose choice is whose, and sends the number that was changed', () => {
      const onCorrect = jest.fn()
      render(<ReadingPanel reading={cafes} onCorrect={onCorrect} />)
      fireEvent.click(screen.getByText('Check our reading'))
      const box = screen.getByLabelText("Nord's payoff for You: Open, Bella's: Stay closed, Nord: Open")
      fireEvent.change(box, { target: { value: '250' } })
      fireEvent.click(screen.getByRole('button', { name: 'Re-solve with 1 change' }))
      expect(onCorrect).toHaveBeenCalledWith({ P8: 250 })
    })

    it('says once that all numbers are inferred, and still describes each box', () => {
      render(<ReadingPanel reading={cafes} onCorrect={jest.fn()} />)
      fireEvent.click(screen.getByText('Check our reading'))
      expect(screen.getByText(/None of them is written in your text/)).toBeInTheDocument()
      expect(screen.getAllByText('inferred')[0]).toHaveClass('sr-only')
      expect(screen.getAllByRole('textbox')[0]).toHaveAccessibleDescription('inferred')
    })
  })

  describe('with a number the text leaves out', () => {
    const gap: Reading = {
      ...reading,
      entries: reading.entries.map((e) => (e.id === 'P3' ? { ...e, id: 'M3', value: null, source: 'missing' } : e)),
      matrix: { ...reading.matrix!, cells: [[{ p1: 'P0', p2: 'P1' }], [{ p1: 'P2', p2: 'M3' }]] },
    }
    const missingBox = () => screen.getByLabelText("City's payoff for Evade and Check")

    it('counts it in the summary', () => {
      expect(readingSummary(gap.entries)).toBe('4 numbers taken from your text, 1 missing')
      expect(readingSummary(gap.entries.filter((e) => e.source === 'missing'))).toBe('1 number missing')
    })

    it('opens by itself and shows an empty box, never a zero', () => {
      render(<ReadingPanel reading={gap} onCorrect={jest.fn()} isCorrecting={false} />)
      expect(missingBox()).toHaveValue('')
      expect(missingBox()).toHaveAccessibleDescription('missing')
      expect(missingBox()).toHaveAttribute('aria-invalid', 'false')
      expect(screen.getByText(/does not give one number needed for an exact answer, so the answer above is an AI estimate/)).toBeInTheDocument()
      expect(screen.getByText('Fill in the missing numbers to re-solve.')).toBeInTheDocument()
    })

    it('sends the filled number, a zero included', () => {
      const onCorrect = jest.fn()
      render(<ReadingPanel reading={gap} onCorrect={onCorrect} isCorrecting={false} />)
      fireEvent.change(missingBox(), { target: { value: '0' } })
      fireEvent.click(screen.getByRole('button', { name: 'Re-solve with 1 change' }))
      expect(onCorrect).toHaveBeenCalledWith({ M3: 0 })
    })

    it('still refuses text and an emptied box that had a number', () => {
      render(<ReadingPanel reading={gap} onCorrect={jest.fn()} isCorrecting={false} />)
      fireEvent.change(missingBox(), { target: { value: 'abc' } })
      expect(screen.getByText('Enter a number in every box.')).toBeInTheDocument()
      fireEvent.change(missingBox(), { target: { value: '' } })
      expect(screen.queryByText('Enter a number in every box.')).not.toBeInTheDocument()
      fireEvent.change(screen.getByLabelText("City's payoff for Pay and Check"), { target: { value: '' } })
      expect(screen.getByText('Enter a number in every box.')).toBeInTheDocument()
    })
  })
})

describe('parseDraftNumber', () => {
  it('accepts everyday number formats', () => {
    expect(parseDraftNumber('1,200')).toBe(1200)
    expect(parseDraftNumber('$40')).toBe(40)
    expect(parseDraftNumber('-4')).toBe(-4)
    expect(parseDraftNumber('')).toBeNull()
    expect(parseDraftNumber('x')).toBeNull()
  })
})

describe('summarizeOutcome', () => {
  it('summarizes group outcomes by head count and two-player ones by name', () => {
    const group = { type: 'nash', payoffs: {}, strategies: { a: 'Go', b: 'Go', c: 'Stay', d: 'Go', e: 'Stay' } }
    expect(summarizeOutcome(group)).toBe("3 choose 'Go', 2 choose 'Stay'")
    const pair = { type: 'nash', payoffs: {}, strategies: { player_1: 'Pay', player_2: 'Check' } }
    expect(summarizeOutcome(pair, { player_1: 'Driver', player_2: 'City' })).toBe('Driver: Pay · City: Check')
  })
})
