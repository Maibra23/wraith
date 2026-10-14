/**
 * API Integration Tests
 *
 * Tests API functions: analyzeScenario, getAnalysis, refineAnalysis,
 * and cache helpers.
 */

import {
  analyzeScenario,
  getAnalysis,
  refineAnalysis,
  cacheAnalysis,
  getCachedAnalysis,
  invalidateCache,
  isUneditedExample,
  ApiError,
} from '../api'
import { SCENARIO_EXAMPLES } from '../scenario-examples'

// Mock fetch globally
const mockFetch = jest.fn()
global.fetch = mockFetch

// Mock sessionStorage
const mockSessionStorage = {
  getItem: jest.fn(),
  setItem: jest.fn(),
  removeItem: jest.fn(),
  clear: jest.fn(),
  length: 0,
  key: jest.fn(),
}
Object.defineProperty(window, 'sessionStorage', { value: mockSessionStorage })

describe('API Functions', () => {
  beforeEach(() => {
    jest.clearAllMocks()
    mockFetch.mockReset()
  })

  describe('analyzeScenario', () => {
    const validScenario =
      'Alice and Bob must decide whether to cooperate or compete. If both cooperate, each earns $50.'

    const mockResponse = {
      analysis_id: 'test-123',
      classification: {
        primary_classification: 'prisoners_dilemma',
        confidence: 0.85,
        reasoning: 'Test',
      },
      solution: {
        recommended_strategy: 'defect',
        expected_outcome: 'Both defect',
        equilibrium: {},
      },
      explanation: {
        summary: 'Test summary',
        action: 'Test action',
        assumptions: [],
      },
      visualization: [],
      metadata: {
        processing_time_ms: 1000,
        model_used: 'test-model',
        verification_passed: true,
      },
    }

    it('should call POST /analyze/ with correct body', async () => {
      mockFetch.mockResolvedValueOnce({
        ok: true,
        json: async () => mockResponse,
      })

      await analyzeScenario(validScenario)

      expect(mockFetch).toHaveBeenCalledWith(
        expect.stringContaining('/analyze/'),
        expect.objectContaining({
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ scenario: validScenario, example: false }),
        })
      )
    })

    it('marks an unedited site example so the backend can reuse its result', async () => {
      mockFetch.mockResolvedValueOnce({ ok: true, json: async () => mockResponse })
      const text = SCENARIO_EXAMPLES[0].scenario

      await analyzeScenario(`  ${text}
`)

      const body = JSON.parse(mockFetch.mock.calls[0][1].body)
      expect(body).toEqual({ scenario: text.trim(), example: true })
    })

    it("treats an edited example as the user's own scenario", () => {
      const text = SCENARIO_EXAMPLES[0].scenario
      expect(isUneditedExample(text.replace(/\s+/g, '  '))).toBe(true)
      expect(isUneditedExample(text + ' They also have a third option.')).toBe(false)
    })

    it('should return analysis result on success', async () => {
      mockFetch.mockResolvedValueOnce({
        ok: true,
        json: async () => mockResponse,
      })

      const result = await analyzeScenario(validScenario)

      expect(result.analysis_id).toBe('test-123')
      expect(result.classification.primary_classification).toBe('prisoners_dilemma')
    })

    it('should cache the result after successful analysis', async () => {
      mockFetch.mockResolvedValueOnce({
        ok: true,
        json: async () => mockResponse,
      })

      await analyzeScenario(validScenario)

      expect(mockSessionStorage.setItem).toHaveBeenCalledWith(
        'wraith:analysis:test-123',
        expect.any(String)
      )
    })

    it('should throw ApiError on 400 response', async () => {
      mockFetch.mockResolvedValueOnce({
        ok: false,
        status: 400,
        statusText: 'Bad Request',
        json: async () => ({ error: { message: 'Invalid scenario' } }),
      })

      await expect(analyzeScenario('short')).rejects.toThrow(ApiError)
    })

    it('should include error message from response body', async () => {
      mockFetch.mockResolvedValueOnce({
        ok: false,
        status: 400,
        statusText: 'Bad Request',
        json: async () => ({ error: { message: 'Scenario too short' } }),
      })

      try {
        await analyzeScenario('x')
      } catch (err) {
        expect((err as ApiError).message).toBe('Scenario too short')
        expect((err as ApiError).status).toBe(400)
      }
    })

    it('should mark 5xx errors as retryable', async () => {
      // Both retries fail with 503
      mockFetch
        .mockResolvedValueOnce({
          ok: false,
          status: 503,
          statusText: 'Service Unavailable',
          json: async () => ({}),
        })
        .mockResolvedValueOnce({
          ok: false,
          status: 503,
          statusText: 'Service Unavailable',
          json: async () => ({}),
        })

      await expect(analyzeScenario(validScenario)).rejects.toMatchObject({
        retryable: true,
      })
    })

    it('should retry on 5xx errors', async () => {
      // First call fails with 500, second succeeds
      mockFetch
        .mockResolvedValueOnce({
          ok: false,
          status: 500,
          statusText: 'Internal Server Error',
          json: async () => ({}),
        })
        .mockResolvedValueOnce({
          ok: true,
          json: async () => mockResponse,
        })

      const result = await analyzeScenario(validScenario)

      expect(mockFetch).toHaveBeenCalledTimes(2)
      expect(result.analysis_id).toBe('test-123')
    })
  })

  describe('getAnalysis', () => {
    const sessionId = 'test-session-123'
    const mockResponse = {
      analysis_id: sessionId,
      classification: { primary_classification: 'game_of_chicken' },
    }

    it('should call GET /analyze/{sessionId}', async () => {
      mockFetch.mockResolvedValueOnce({
        ok: true,
        json: async () => mockResponse,
      })

      await getAnalysis(sessionId)

      expect(mockFetch).toHaveBeenCalledWith(
        expect.stringContaining(`/analyze/${sessionId}`),
        expect.any(Object)
      )
    })

    it('should return analysis on success', async () => {
      mockFetch.mockResolvedValueOnce({
        ok: true,
        json: async () => mockResponse,
      })

      const result = await getAnalysis(sessionId)

      expect(result.analysis_id).toBe(sessionId)
    })

    it('should throw ApiError on 404', async () => {
      mockFetch.mockResolvedValueOnce({
        ok: false,
        status: 404,
        statusText: 'Not Found',
        json: async () => ({ error: { message: 'Session not found' } }),
      })

      await expect(getAnalysis('invalid-id')).rejects.toThrow(ApiError)
    })
  })

  describe('refineAnalysis', () => {
    const sessionId = 'test-session-456'
    const params = { payoff_scale: 1.5 }
    const mockResponse = {
      analysis_id: sessionId,
      solution: { recommended_strategy: 'cooperate' },
    }

    it('should call POST /analyze/{sessionId}/refine', async () => {
      mockFetch.mockResolvedValueOnce({
        ok: true,
        json: async () => mockResponse,
      })

      await refineAnalysis(sessionId, params)

      expect(mockFetch).toHaveBeenCalledWith(
        expect.stringContaining(`/analyze/${sessionId}/refine`),
        expect.objectContaining({
          method: 'POST',
          body: JSON.stringify({
            analysis_id: sessionId,
            param_adjustments: params,
          }),
        })
      )
    })

    it('should return refined analysis', async () => {
      mockFetch.mockResolvedValueOnce({
        ok: true,
        json: async () => mockResponse,
      })

      const result = await refineAnalysis(sessionId, params)

      expect(result.solution.recommended_strategy).toBe('cooperate')
    })

    it('should throw ApiError on 404 (session not found)', async () => {
      mockFetch.mockResolvedValueOnce({
        ok: false,
        status: 404,
        statusText: 'Not Found',
        json: async () => ({ error: { message: 'Session not found' } }),
      })

      await expect(refineAnalysis('invalid-id', params)).rejects.toThrow(ApiError)
    })
  })

  describe('Cache Functions', () => {
    const mockData = {
      analysis_id: 'cache-test-123',
      classification: { primary_classification: 'test' },
    }

    it('cacheAnalysis should store data in sessionStorage', () => {
      cacheAnalysis(mockData as any)

      expect(mockSessionStorage.setItem).toHaveBeenCalledWith(
        'wraith:analysis:cache-test-123',
        JSON.stringify(mockData)
      )
    })

    it('getCachedAnalysis should retrieve data from sessionStorage', () => {
      mockSessionStorage.getItem.mockReturnValueOnce(JSON.stringify(mockData))

      const result = getCachedAnalysis('cache-test-123')

      expect(result).toEqual(mockData)
      expect(mockSessionStorage.getItem).toHaveBeenCalledWith(
        'wraith:analysis:cache-test-123'
      )
    })

    it('getCachedAnalysis should return null for missing key', () => {
      mockSessionStorage.getItem.mockReturnValueOnce(null)

      const result = getCachedAnalysis('nonexistent')

      expect(result).toBeNull()
    })

    it('getCachedAnalysis should return null for invalid JSON', () => {
      mockSessionStorage.getItem.mockReturnValueOnce('not valid json{')

      const result = getCachedAnalysis('bad-data')

      expect(result).toBeNull()
    })

    it('invalidateCache should remove data from sessionStorage', () => {
      invalidateCache('cache-test-123')

      expect(mockSessionStorage.removeItem).toHaveBeenCalledWith(
        'wraith:analysis:cache-test-123'
      )
    })
  })

  describe('ApiError', () => {
    it('should have correct name', () => {
      const error = new ApiError(400, 'Test error')
      expect(error.name).toBe('ApiError')
    })

    it('should have correct status', () => {
      const error = new ApiError(500, 'Server error')
      expect(error.status).toBe(500)
    })

    it('should have correct message', () => {
      const error = new ApiError(404, 'Not found')
      expect(error.message).toBe('Not found')
    })

    it('should default retryable to false', () => {
      const error = new ApiError(400, 'Bad request')
      expect(error.retryable).toBe(false)
    })

    it('should accept retryable parameter', () => {
      const error = new ApiError(500, 'Server error', true)
      expect(error.retryable).toBe(true)
    })
  })
})
