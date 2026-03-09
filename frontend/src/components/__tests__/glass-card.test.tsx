import { render, screen } from '@testing-library/react'
import { GlassCard } from '../ui/glass-card'

describe('GlassCard', () => {
  it('renders children correctly', () => {
    render(
      <GlassCard>
        <p>Test content</p>
      </GlassCard>
    )
    expect(screen.getByText('Test content')).toBeInTheDocument()
  })

  it('applies custom className', () => {
    render(
      <GlassCard className="custom-class">
        <p>Content</p>
      </GlassCard>
    )
    const content = screen.getByText('Content')
    expect(content.parentElement).toHaveClass('custom-class')
  })

  it('has glass styling classes', () => {
    render(
      <GlassCard data-testid="glass-card">
        <p>Content</p>
      </GlassCard>
    )
    const content = screen.getByText('Content')
    // The parent div should have glass card styling
    expect(content.parentElement).toHaveClass('bg-zinc-900/80')
    expect(content.parentElement).toHaveClass('backdrop-blur-xl')
    expect(content.parentElement).toHaveClass('rounded-2xl')
  })

  it('supports ref forwarding', () => {
    const ref = { current: null }
    render(
      <GlassCard ref={ref}>
        <p>Content</p>
      </GlassCard>
    )
    expect(ref.current).not.toBeNull()
  })
})
