/**
 * useToast Hook Tests
 *
 * Tests the toast notification system reducer and hook behavior.
 */

import { renderHook, act } from '@testing-library/react'
import { useToast, toast, reducer } from '../use-toast'

describe('useToast reducer', () => {
  const initialState = { toasts: [] }

  describe('ADD_TOAST action', () => {
    it('should add a toast to empty state', () => {
      const newToast = { id: '1', title: 'Test', open: true }
      const action = { type: 'ADD_TOAST' as const, toast: newToast }

      const result = reducer(initialState, action)

      expect(result.toasts).toHaveLength(1)
      expect(result.toasts[0]).toEqual(newToast)
    })

    it('should limit toasts to TOAST_LIMIT (1)', () => {
      // TOAST_LIMIT is 1, so adding a second toast should replace the first
      const existingToast = { id: '1', title: 'First', open: true }
      const newToast = { id: '2', title: 'Second', open: true }
      const state = { toasts: [existingToast] }
      const action = { type: 'ADD_TOAST' as const, toast: newToast }

      const result = reducer(state, action)

      // With TOAST_LIMIT = 1, only the newest toast remains
      expect(result.toasts).toHaveLength(1)
      expect(result.toasts[0].id).toBe('2')
    })
  })

  describe('UPDATE_TOAST action', () => {
    it('should update an existing toast', () => {
      const existingToast = { id: '1', title: 'Original', open: true }
      const state = { toasts: [existingToast] }
      const action = {
        type: 'UPDATE_TOAST' as const,
        toast: { id: '1', title: 'Updated' },
      }

      const result = reducer(state, action)

      expect(result.toasts[0].title).toBe('Updated')
      expect(result.toasts[0].open).toBe(true) // Preserved from original
    })

    it('should not affect other toasts', () => {
      const toast1 = { id: '1', title: 'First', open: true }
      const toast2 = { id: '2', title: 'Second', open: true }
      const state = { toasts: [toast1, toast2] }
      const action = {
        type: 'UPDATE_TOAST' as const,
        toast: { id: '1', title: 'Updated' },
      }

      const result = reducer(state, action)

      expect(result.toasts[0].title).toBe('Updated')
      expect(result.toasts[1].title).toBe('Second')
    })
  })

  describe('DISMISS_TOAST action', () => {
    it('should set open to false for specific toast', () => {
      const existingToast = { id: '1', title: 'Test', open: true }
      const state = { toasts: [existingToast] }
      const action = { type: 'DISMISS_TOAST' as const, toastId: '1' }

      const result = reducer(state, action)

      expect(result.toasts[0].open).toBe(false)
    })

    it('should dismiss all toasts when no toastId provided', () => {
      const toast1 = { id: '1', title: 'First', open: true }
      const toast2 = { id: '2', title: 'Second', open: true }
      const state = { toasts: [toast1, toast2] }
      const action = { type: 'DISMISS_TOAST' as const }

      const result = reducer(state, action)

      expect(result.toasts.every((t) => t.open === false)).toBe(true)
    })
  })

  describe('REMOVE_TOAST action', () => {
    it('should remove specific toast', () => {
      const toast1 = { id: '1', title: 'First', open: true }
      const toast2 = { id: '2', title: 'Second', open: true }
      const state = { toasts: [toast1, toast2] }
      const action = { type: 'REMOVE_TOAST' as const, toastId: '1' }

      const result = reducer(state, action)

      expect(result.toasts).toHaveLength(1)
      expect(result.toasts[0].id).toBe('2')
    })

    it('should remove all toasts when no toastId provided', () => {
      const toast1 = { id: '1', title: 'First', open: true }
      const toast2 = { id: '2', title: 'Second', open: true }
      const state = { toasts: [toast1, toast2] }
      const action = { type: 'REMOVE_TOAST' as const }

      const result = reducer(state, action)

      expect(result.toasts).toHaveLength(0)
    })
  })
})

describe('useToast hook', () => {
  it('should return toasts array', () => {
    const { result } = renderHook(() => useToast())

    expect(result.current.toasts).toBeDefined()
    expect(Array.isArray(result.current.toasts)).toBe(true)
  })

  it('should return toast function', () => {
    const { result } = renderHook(() => useToast())

    expect(result.current.toast).toBeDefined()
    expect(typeof result.current.toast).toBe('function')
  })

  it('should return dismiss function', () => {
    const { result } = renderHook(() => useToast())

    expect(result.current.dismiss).toBeDefined()
    expect(typeof result.current.dismiss).toBe('function')
  })
})

describe('toast function', () => {
  it('should return object with id, dismiss, and update', () => {
    const result = toast({ title: 'Test' })

    expect(result.id).toBeDefined()
    expect(typeof result.dismiss).toBe('function')
    expect(typeof result.update).toBe('function')
  })

  it('should generate unique ids for each toast', () => {
    const result1 = toast({ title: 'Test 1' })
    const result2 = toast({ title: 'Test 2' })

    expect(result1.id).not.toBe(result2.id)
  })
})
