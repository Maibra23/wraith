Frontend Specification
1. Tech Stack

Next.js 14 (App Router)
TypeScript
Tailwind CSS (dark theme)
shadcn/ui components
Framer Motion animations
Recharts for visualizations
html2canvas + jsPDF for export

2. Color Palette (Dark Theme)
background: #0a0a0a
card: #111111
elevated: #1a1a1a
foreground: #fafafa
muted: #a1a1aa
primary: #3b82f6
success: #22c55e
warning: #f59e0b
border: #27272a
3. Pages
Page 1: Input (/)

Hero with animated logo
Large textarea for scenario
Example template cards
Analyze button with loading

Page 2: Results (/results/[sessionId])

Recommendation card (glass style)
Game type badge with confidence
Payoff visualization (matrix/chart/tree tabs)
Markdown explanation panel
Assumption sliders for refinement

Page 3: Export (/export/[sessionId])

Export cards: PDF, JSON, Markdown, Share
Live preview
Copy to clipboard

4. Key Components
GlassCard
tsx<div className="bg-zinc-900/80 backdrop-blur-xl border border-zinc-800/50 rounded-2xl shadow-2xl">
  {children}
</div>
Animation Presets
typescriptfadeIn: { opacity: 0 } → { opacity: 1 }
slideUp: { opacity: 0, y: 20 } → { opacity: 1, y: 0 }
scale: { opacity: 0, scale: 0.95 } → { opacity: 1, scale: 1 }
5. API Integration
typescriptconst API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

// POST /analyze
// GET /analyze/{sessionId}
// POST /analyze/{sessionId}/refine
