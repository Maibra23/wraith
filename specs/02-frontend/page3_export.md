# Page 3: Export Specification

<!-- Specification for export page -->

**Route:** `/export/[sessionId]` (frontend `src/app/export/[sessionId]/page.tsx`)

**Purpose:** Export analysis result as PDF, JSON, or Markdown; copy to clipboard; share.

**Key behavior:**
- Load analysis via `GET /analyze/{sessionId}` (or cache). Show export options: PDF, JSON, Markdown.
- PDF: typically html2canvas + jsPDF or similar; live preview optional.
- JSON/Markdown: download or copy to clipboard.
- Share: copy link to results page or export payload as appropriate.
- If session not found, show error and link back to input.

**Components:** Export page content, export cards, preview. See `frontend/src/components/export/` and design_system.md.
