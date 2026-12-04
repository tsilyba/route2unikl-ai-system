// frontend/src/components/admin/AdminUi.jsx
//
// Small shared building blocks for the admin pages (Admin UI refinement):
//   TableScroller     wide tables scroll horizontally inside their card, never the whole page
//   TechnicalDetails  collapsible section for IDs, versions and internal references
//   ExternalLink      a meaningful link label for a URL (the destination is unchanged)
import { linkLabel } from '../../utils/adminLabels';

// `relative` makes the scroller the containing block of absolutely positioned descendants (for example the
// screen-reader-only text of row links); without it they escape the horizontal scroll area and widen the whole page.
export const TableScroller = ({ label, minWidth = '48rem', children }) => (
  <div role="region" aria-label={label} tabIndex={0}
    className="relative max-w-full overflow-x-auto focus-visible:outline-2 focus-visible:outline-blue-600">
    <div style={{ minWidth }}>{children}</div>
  </div>
);

export const TechnicalDetails = ({ summary = 'Technical information', children, className = '' }) => (
  <details className={`group rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs text-slate-600 ${className}`}>
    <summary className="cursor-pointer select-none font-semibold text-slate-700">{summary}</summary>
    <div className="mt-2 space-y-1 wrap-anywhere">{children}</div>
  </details>
);

export const ExternalLink = ({ href, children, className = '' }) => (
  <a href={href} target="_blank" rel="noreferrer" title={href}
    className={`inline-flex items-center gap-1 font-semibold text-blue-700 hover:underline ${className}`}>
    {children ?? `Open ${linkLabel(href)}`}
    <span aria-hidden="true">↗</span>
    <span className="sr-only"> (opens in a new tab)</span>
  </a>
);
