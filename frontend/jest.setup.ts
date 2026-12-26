import '@testing-library/jest-dom'
import React from 'react'

// Mock framer-motion to avoid animation issues in tests
jest.mock('framer-motion', () => {
  const createMotionComponent = (tag: string) => {
    return React.forwardRef<HTMLElement, any>(function MotionComponent(
      { children, initial, animate, exit, variants, transition, whileHover, whileTap, ...props },
      ref
    ) {
      return React.createElement(tag, { ref, ...props }, children)
    })
  }

  return {
    motion: {
      div: createMotionComponent('div'),
      span: createMotionComponent('span'),
      p: createMotionComponent('p'),
      button: createMotionComponent('button'),
    },
    AnimatePresence: ({ children }: { children: React.ReactNode }) => children,
    useInView: () => true,
    useReducedMotion: () => true,
    useScroll: () => ({ scrollY: 0 }),
    useMotionValueEvent: () => {},
  }
})

// Mock IntersectionObserver and ResizeObserver, which are not available in jsdom
global.IntersectionObserver = class IntersectionObserver {
  observe() {}
  unobserve() {}
  disconnect() {}
} as unknown as typeof globalThis.IntersectionObserver

global.ResizeObserver = class ResizeObserver {
  observe() {}
  unobserve() {}
  disconnect() {}
}
