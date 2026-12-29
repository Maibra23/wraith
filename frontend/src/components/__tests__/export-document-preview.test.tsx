import { render, screen } from '@testing-library/react'
import { ExportDocumentPreview } from '../export/export-document-preview'
import type { AnalysisResult } from '@/types/analysis'
import examples from '@/data/solved-examples.json'

const dinner = examples.find((e) => e.id === 'dinner-plans')!.result as unknown as AnalysisResult
const sections = { classification: true, recommendation: true, visualizations: false, explanation: true, metadata: true }
const NOTE = /written for the numbers before your correction/

describe('ExportDocumentPreview', () => {
  it('prints the assumptions, the other stable outcomes and the real address', () => {
    render(<ExportDocumentPreview data={dinner} sections={sections} printMode />)
    expect(dinner.explanation.assumptions.length).toBeGreaterThan(0)
    for (const assumption of dinner.explanation.assumptions) {
      expect(screen.getByText(assumption)).toBeInTheDocument()
    }
    expect(screen.getByText('Other stable outcomes')).toBeInTheDocument()
    expect(screen.getByText(/wraith-strategies\.vercel\.app/)).toBeInTheDocument()
    expect(screen.getByText('Risk consideration')).toBeInTheDocument()
    expect(screen.queryByText(NOTE)).not.toBeInTheDocument()
  })

  it('says that the explanation is older than a correction and leaves out its risk note', () => {
    const corrected = { ...dinner, metadata: { ...dinner.metadata, explanation_stale: true } }
    render(<ExportDocumentPreview data={corrected} sections={sections} printMode />)
    expect(screen.getByText(NOTE)).toBeInTheDocument()
    expect(screen.queryByText('Risk consideration')).not.toBeInTheDocument()
  })
})
