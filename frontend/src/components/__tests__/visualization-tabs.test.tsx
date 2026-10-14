/**
 * VisualizationTabs Tests
 *
 * Tests the visualization utility functions and component behavior.
 */

import { render, screen } from '@testing-library/react'
import { VisualizationTabs, normaliseViz } from '../visualization/visualization-tabs'

describe('normaliseViz utility', () => {
  describe('null/empty handling', () => {
    it('should return empty array for null input', () => {
      const result = normaliseViz(null)
      expect(result).toEqual([])
    })

    it('should return empty array for empty array input', () => {
      const result = normaliseViz([])
      expect(result).toEqual([])
    })
  })

  describe('single object normalization', () => {
    it('should convert single object to array', () => {
      const single = {
        type: 'matrix' as const,
        title: 'Test Matrix',
        description: 'Test',
        data: {},
        priority: 'primary' as const,
      }

      const result = normaliseViz(single)

      expect(Array.isArray(result)).toBe(true)
      expect(result).toHaveLength(1)
      expect(result[0].title).toBe('Test Matrix')
    })
  })

  describe('array normalization', () => {
    it('should preserve array input', () => {
      const arr = [
        {
          type: 'matrix' as const,
          title: 'Matrix',
          description: 'Test',
          data: {},
          priority: 'primary' as const,
        },
        {
          type: 'bar' as const,
          title: 'Bar',
          description: 'Test',
          data: {},
          priority: 'secondary' as const,
        },
      ]

      const result = normaliseViz(arr)

      expect(result).toHaveLength(2)
    })
  })

  describe('none type filtering', () => {
    it('should filter out none type visualizations', () => {
      const arr = [
        {
          type: 'matrix' as const,
          title: 'Matrix',
          description: 'Test',
          data: {},
          priority: 'primary' as const,
        },
        {
          type: 'none' as const,
          title: 'None',
          description: 'Empty',
          data: {},
          priority: 'secondary' as const,
        },
      ]

      const result = normaliseViz(arr)

      expect(result).toHaveLength(1)
      expect(result[0].type).toBe('matrix')
    })
  })

  describe('priority assignment', () => {
    it('should assign primary to first item if no priority set', () => {
      const arr = [
        {
          type: 'matrix' as const,
          title: 'First',
          description: 'Test',
          data: {},
        },
        {
          type: 'bar' as const,
          title: 'Second',
          description: 'Test',
          data: {},
        },
      ]

      const result = normaliseViz(arr as any)

      expect(result[0].priority).toBe('primary')
      expect(result[1].priority).toBe('secondary')
    })

    it('should preserve existing priorities', () => {
      const arr = [
        {
          type: 'bar' as const,
          title: 'Bar',
          description: 'Test',
          data: {},
          priority: 'secondary' as const,
        },
        {
          type: 'matrix' as const,
          title: 'Matrix',
          description: 'Test',
          data: {},
          priority: 'primary' as const,
        },
      ]

      const result = normaliseViz(arr)

      // Should sort by priority: primary first
      expect(result[0].priority).toBe('primary')
      expect(result[1].priority).toBe('secondary')
    })
  })

  describe('priority sorting', () => {
    it('should sort visualizations by priority order', () => {
      const arr = [
        {
          type: 'bar' as const,
          title: 'Advanced',
          description: 'Test',
          data: {},
          priority: 'advanced' as const,
        },
        {
          type: 'matrix' as const,
          title: 'Primary',
          description: 'Test',
          data: {},
          priority: 'primary' as const,
        },
        {
          type: 'game_tree' as const,
          title: 'Secondary',
          description: 'Test',
          data: {},
          priority: 'secondary' as const,
        },
      ]

      const result = normaliseViz(arr)

      expect(result[0].priority).toBe('primary')
      expect(result[1].priority).toBe('secondary')
      expect(result[2].priority).toBe('advanced')
    })
  })

  describe('equilibrium bar chart injection', () => {
    // The backend chooses the charts per game type (repeated games deliberately omit the
    // payoff bar); the old client-side injection labelled bars with raw ids like "player_1".
    it('does not inject a payoff bar chart on the client', () => {
      const arr = [
        {
          type: 'matrix' as const,
          title: 'Matrix',
          description: 'Test',
          data: {},
          priority: 'primary' as const,
        },
      ]

      const equilibrium = {
        type: 'pure_nash',
        strategies: { player_1: 'A', player_2: 'B' },
        payoffs: { player_1: 10, player_2: 20 },
      }

      const result = normaliseViz(arr, equilibrium)

      expect(result.some((v) => v.type === 'bar')).toBe(false)
    })

    it('should not add bar chart if already present', () => {
      const arr = [
        {
          type: 'bar' as const,
          title: 'Existing Bar',
          description: 'Test',
          data: {},
          priority: 'primary' as const,
        },
      ]

      const equilibrium = {
        type: 'pure_nash',
        strategies: { player_1: 'A', player_2: 'B' },
        payoffs: { player_1: 10, player_2: 20 },
      }

      const result = normaliseViz(arr, equilibrium)

      // Should only have one bar chart
      const barCharts = result.filter((v) => v.type === 'bar')
      expect(barCharts).toHaveLength(1)
    })
  })
})

describe('VisualizationTabs component', () => {
  describe('empty state', () => {
    it('should show empty state message for null data', () => {
      render(<VisualizationTabs data={null} />)
      expect(screen.getByText(/No visualizations available/i)).toBeInTheDocument()
    })

    it('should show empty state for empty array', () => {
      render(<VisualizationTabs data={[]} />)
      expect(screen.getByText(/No visualizations available/i)).toBeInTheDocument()
    })

    it('should show empty state for none-only visualizations', () => {
      const data = [
        {
          type: 'none' as const,
          title: 'None',
          description: 'Empty',
          data: {},
          priority: 'primary' as const,
        },
      ]

      render(<VisualizationTabs data={data} />)
      expect(screen.getByText(/No visualizations available/i)).toBeInTheDocument()
    })
  })

  describe('rendering', () => {
    it('should render without crashing with valid matrix data', () => {
      const data = {
        type: 'matrix' as const,
        title: 'Payoff Matrix',
        description: 'Shows payoffs',
        data: {
          rows: ['Cooperate', 'Defect'],
          cols: ['Cooperate', 'Defect'],
          cells: [
            [{ p1: 3, p2: 3 }, { p1: 0, p2: 5 }],
            [{ p1: 5, p2: 0 }, { p1: 1, p2: 1 }],
          ],
        },
        priority: 'primary' as const,
      }

      // Should render without throwing
      expect(() => render(<VisualizationTabs data={data} />)).not.toThrow()
    })

    it('should call onCountChange with counts', () => {
      const onCountChange = jest.fn()
      const data = [
        {
          type: 'matrix' as const,
          title: 'Matrix',
          description: 'Test',
          data: {
            rows: ['A'],
            cols: ['B'],
            cells: [[{ p1: 1 }]],
          },
          priority: 'primary' as const,
        },
      ]

      render(<VisualizationTabs data={data} onCountChange={onCountChange} />)

      expect(onCountChange).toHaveBeenCalled()
    })
  })
})
