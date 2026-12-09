import { Fragment } from 'react'

function inline(value: string) {
  return value.split(/(`[^`\n]+`|\*\*[^*\n]+\*\*)/g).map((part, index) => {
    if (part.startsWith('`') && part.endsWith('`') && part.length > 2) return <code key={index}>{part.slice(1, -1)}</code>
    if (part.startsWith('**') && part.endsWith('**') && part.length > 4) return <strong key={index}>{part.slice(2, -2)}</strong>
    return <Fragment key={index}>{part}</Fragment>
  })
}

function prose(text: string) {
  return text.trim().split(/\n\s*\n/).filter(Boolean).map((block, index) => {
    const lines = block.split('\n')
    const unordered = lines.every((line) => /^[-*] /.test(line))
    const ordered = lines.every((line) => /^\d+\. /.test(line))
    if (unordered || ordered) {
      const List = ordered ? 'ol' : 'ul'
      return <List key={index}>{lines.map((line, item) => <li key={item}>{inline(line.replace(/^(?:[-*]|\d+\.) /, ''))}</li>)}</List>
    }
    return <p key={index}>{lines.map((line, item) => <Fragment key={item}>
      {item > 0 && <br />}{inline(line.replace(/^#{1,6} /, ''))}
    </Fragment>)}</p>
  })
}

export function MessageText({ text }: { text: string }) {
  // Deliberately render a small Markdown subset as React text nodes. Model links, HTML
  // and image syntax remain text. Only separate, API-validated references become links.
  const sections = text.split(/^```[^\n]*\n|^```[ \t]*$/gm)
  return <div className="recalla-message-text">{sections.map((part, index) =>
    index % 2 === 1 ? <pre key={index}><code>{part.replace(/\n$/, '')}</code></pre>
      : <Fragment key={index}>{prose(part)}</Fragment>,
  )}</div>
}
