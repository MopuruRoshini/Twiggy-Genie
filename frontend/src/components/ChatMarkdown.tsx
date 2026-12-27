import React, { useMemo } from 'react';
import ReactMarkdown, { type Components } from 'react-markdown';
import remarkGfm from 'remark-gfm';

interface ChatMarkdownProps {
  content: string;
  compact?: boolean;
  isStreaming?: boolean;
  className?: string;
}

const isTableRowLine = (line: string) => {
  const trimmed = line.trim();
  return trimmed.includes('|');
};

const isTableSeparatorLine = (line: string) => {
  const trimmed = line.trim();
  if (!trimmed.includes('|') && !trimmed.includes('-')) return false;
  return /^\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)+\|?$/.test(trimmed);
};

/**
 * Normalizes LLM-produced Markdown without altering any data, prices, or wording:
 * - Inserts blank lines around GFM table blocks glued directly to preceding/following prose
 *   (prevents raw `|` characters from rendering inline when Gemini omits a blank line).
 * - Inserts a blank line before standalone `---` / `***` horizontal rules glued to prose.
 * - During live streaming, temporarily closes an unclosed trailing `**` outside code blocks
 *   so partial bold tokens don't flash raw asterisks.
 */
function normalizeMarkdown(raw: string, isStreaming: boolean): string {
  if (!raw) return '';
  const text = raw.replace(/\r\n/g, '\n');
  const lines = text.split('\n');
  const out: string[] = [];
  let inFence = false;
  let insideTable = false;

  for (let i = 0; i < lines.length; i++) {
    const line = lines[i];
    const trimmed = line.trim();

    if (trimmed.startsWith('```')) {
      if (insideTable) {
        out.push('');
        insideTable = false;
      }
      inFence = !inFence;
      out.push(line);
      continue;
    }

    if (inFence) {
      out.push(line);
      continue;
    }

    const nextLine = i + 1 < lines.length ? lines[i + 1] : '';
    const startsTable = isTableRowLine(line) && isTableSeparatorLine(nextLine);

    if (startsTable) {
      if (out.length > 0 && out[out.length - 1].trim() !== '') {
        out.push('');
      }
      insideTable = true;
      out.push(line);
      continue;
    }

    if (insideTable) {
      if (trimmed === '' || (!isTableRowLine(line) && !isTableSeparatorLine(line))) {
        insideTable = false;
        if (trimmed !== '' && out[out.length - 1].trim() !== '') {
          out.push('');
        }
      }
      out.push(line);
      continue;
    }

    // Ensure standalone thematic breaks (`---` or `***`) aren't misparsed as Setext headings
    if (/^(-{3,}|\*{3,}|_{3,})$/.test(trimmed)) {
      if (out.length > 0 && out[out.length - 1].trim() !== '') {
        out.push('');
      }
      out.push(line);
      if (nextLine.trim() !== '') {
        out.push('');
      }
      continue;
    }

    out.push(line);
  }

  let normalized = out.join('\n');

  if (isStreaming) {
    // Only close trailing unclosed `**` when outside fenced code blocks and inline code.
    const parts = normalized.split(/(```[\s\S]*?```|`[^`\n]*`)/g);
    let doubleStarCount = 0;
    for (let i = 0; i < parts.length; i++) {
      if (i % 2 === 0) {
        const matches = parts[i].match(/\*\*/g);
        if (matches) doubleStarCount += matches.length;
      }
    }
    if (doubleStarCount % 2 === 1 && !inFence) {
      const lastIdx = normalized.lastIndexOf('**');
      if (lastIdx !== -1 && normalized.slice(lastIdx + 2).trim().length > 0) {
        normalized += '**';
      }
    }
  }

  return normalized;
}

function extractNodeText(node: React.ReactNode): string {
  if (typeof node === 'string' || typeof node === 'number') return String(node);
  if (Array.isArray(node)) return node.map(extractNodeText).join('');
  if (React.isValidElement(node)) {
    return extractNodeText((node.props as { children?: React.ReactNode }).children);
  }
  return '';
}

function isSummaryTableRow(children: React.ReactNode): boolean {
  const rows = React.Children.toArray(children);
  if (rows.length === 0) return false;
  const firstCellText = extractNodeText(rows[0]).trim().toLowerCase();
  if (!firstCellText) return false;
  return (
    firstCellText.startsWith('total') ||
    firstCellText.includes('total payable') ||
    firstCellText.includes('final total') ||
    firstCellText.includes('remaining budget') ||
    firstCellText.includes('remaining balance') ||
    firstCellText.includes('grand total')
  );
}

function safeHref(href?: string): string | undefined {
  if (!href) return undefined;
  const trimmed = href.trim();
  if (
    trimmed.startsWith('https://') ||
    trimmed.startsWith('http://') ||
    trimmed.startsWith('/') ||
    trimmed.startsWith('mailto:')
  ) {
    return trimmed;
  }
  return undefined;
}

export const ChatMarkdown: React.FC<ChatMarkdownProps> = ({
  content,
  compact = false,
  isStreaming = false,
  className = '',
}) => {
  const prepared = useMemo(
    () => normalizeMarkdown(content, isStreaming),
    [content, isStreaming]
  );

  const components = useMemo<Components>(
    () => ({
      h1: ({ children }) => (
        <h1
          className={`font-display font-extrabold text-dark-green dark:text-emerald-200 tracking-tight border-b border-forest/15 dark:border-white/10 pb-1 ${
            compact ? 'text-[14px] mt-2.5 mb-1.5' : 'text-[17px] mt-3.5 mb-2'
          } first:mt-0`}
        >
          {children}
        </h1>
      ),
      h2: ({ children }) => (
        <h2
          className={`font-display font-extrabold text-dark-green dark:text-emerald-200 tracking-tight ${
            compact ? 'text-[13px] mt-2.5 mb-1.5' : 'text-[15.5px] mt-3.5 mb-1.5'
          } first:mt-0`}
        >
          {children}
        </h2>
      ),
      h3: ({ children }) => (
        <h3
          className={`font-display font-bold text-forest dark:text-emerald-300 ${
            compact ? 'text-[12.5px] mt-2 mb-1' : 'text-[14.5px] mt-3 mb-1.5'
          } first:mt-0`}
        >
          {children}
        </h3>
      ),
      h4: ({ children }) => (
        <h4
          className={`font-display font-bold text-charcoal dark:text-white ${
            compact ? 'text-[12px] mt-2 mb-1' : 'text-[13.5px] mt-2.5 mb-1'
          } first:mt-0`}
        >
          {children}
        </h4>
      ),
      p: ({ children }) => (
        <p className={`${compact ? 'my-1.5 text-xs leading-relaxed' : 'my-2 text-sm leading-relaxed'} first:mt-0 last:mb-0`}>
          {children}
        </p>
      ),
      strong: ({ children }) => (
        <strong className="font-bold">{children}</strong>
      ),
      em: ({ children }) => (
        <em className="italic text-charcoal/90 dark:text-white/90">{children}</em>
      ),
      ul: ({ children }) => (
        <ul
          className={`list-disc pl-5 space-y-1 marker:text-brand-orange ${
            compact ? 'my-1.5 text-xs leading-relaxed' : 'my-2 text-sm leading-relaxed'
          }`}
        >
          {children}
        </ul>
      ),
      ol: ({ children }) => (
        <ol
          className={`list-decimal pl-5 space-y-1 marker:text-forest dark:marker:text-emerald-300 marker:font-bold ${
            compact ? 'my-1.5 text-xs leading-relaxed' : 'my-2 text-sm leading-relaxed'
          }`}
        >
          {children}
        </ol>
      ),
      li: ({ children }) => <li className="pl-0.5 [&>p]:my-0.5">{children}</li>,
      hr: () => <hr className="my-3 border-t border-forest/15 dark:border-white/15" />,
      blockquote: ({ children }) => (
        <blockquote className="my-2 pl-3 pr-2 py-1.5 border-l-[3px] border-brand-orange bg-cream/80 dark:bg-[#0F1713] rounded-r-xl text-charcoal/85 dark:text-white/85">
          {children}
        </blockquote>
      ),
      a: ({ href, children }) => {
        const cleanHref = safeHref(href);
        if (!cleanHref) return <span>{children}</span>;
        const isExternal = cleanHref.startsWith('http://') || cleanHref.startsWith('https://');
        return (
          <a
            href={cleanHref}
            target={isExternal ? '_blank' : undefined}
            rel={isExternal ? 'noopener noreferrer' : undefined}
            className="font-semibold text-forest dark:text-emerald-300 underline decoration-forest/35 underline-offset-2 hover:decoration-forest transition-colors break-words"
          >
            {children}
          </a>
        );
      },
      table: ({ children }) => (
        <div className="my-2.5 w-full overflow-x-auto rounded-xl border border-forest/15 dark:border-white/15 bg-white dark:bg-[#131C18] shadow-sm">
          <table className={`w-full border-collapse text-left ${compact ? 'text-[11px]' : 'text-[12.5px]'}`}>
            {children}
          </table>
        </div>
      ),
      thead: ({ children }) => (
        <thead className="bg-cream-dark/80 dark:bg-[#0F1713] border-b border-forest/15 dark:border-white/15">
          {children}
        </thead>
      ),
      tbody: ({ children }) => (
        <tbody className="divide-y divide-forest/10 dark:divide-white/10">{children}</tbody>
      ),
      tr: ({ children }) => {
        const isSummary = isSummaryTableRow(children);
        return (
          <tr
            className={
              isSummary
                ? 'bg-emerald-50/75 dark:bg-emerald-900/25 font-bold text-dark-green dark:text-emerald-200 border-t border-forest/20 dark:border-emerald-500/30'
                : 'even:bg-cream/55 dark:even:bg-white/[0.025]'
            }
          >
            {children}
          </tr>
        );
      },
      th: ({ style, children }) => (
        <th
          style={style}
          className={`font-bold text-dark-green dark:text-emerald-200 whitespace-nowrap ${
            compact ? 'px-2.5 py-1.5' : 'px-3.5 py-2'
          }`}
        >
          {children}
        </th>
      ),
      td: ({ style, children }) => (
        <td
          style={style}
          className={`tabular-nums align-top text-charcoal/90 dark:text-white/90 ${
            compact ? 'px-2.5 py-1.5' : 'px-3.5 py-2'
          }`}
        >
          {children}
        </td>
      ),
      pre: ({ children }) => (
        <pre
          className={`my-2 overflow-x-auto rounded-xl bg-[#101C17] text-emerald-50 border border-forest/25 font-mono leading-relaxed [&_code]:bg-transparent [&_code]:p-0 [&_code]:border-0 [&_code]:rounded-none [&_code]:text-inherit [&_code]:font-mono ${
            compact ? 'p-2.5 text-[11px]' : 'p-3.5 text-xs'
          }`}
        >
          {children}
        </pre>
      ),
      code: ({ className: codeClassName, children }) => (
        <code
          className={`font-mono rounded-md bg-cream-dark/90 dark:bg-white/10 border border-forest/10 dark:border-white/10 text-forest dark:text-emerald-200 px-1.5 py-0.5 ${
            compact ? 'text-[10.5px]' : 'text-[12px]'
          } ${codeClassName || ''}`}
        >
          {children}
        </code>
      ),
    }),
    [compact]
  );

  return (
    <div className={`min-w-0 break-words text-charcoal dark:text-white ${className}`}>
      <ReactMarkdown remarkPlugins={[remarkGfm]} components={components}>
        {prepared}
      </ReactMarkdown>
    </div>
  );
};
