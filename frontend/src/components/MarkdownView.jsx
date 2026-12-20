import React from 'react'

function renderInline(text) {
  const parts = text.split(/(\*\*[^*]+\*\*|`[^`]+`|\*[^*]+\*)/g)
  return parts.map((p, i) => {
    if (p.startsWith('**') && p.endsWith('**')) {
      return (
        <strong key={i} className="font-semibold text-white">
          {p.slice(2, -2)}
        </strong>
      )
    }
    if (p.startsWith('`') && p.endsWith('`')) {
      return (
        <code key={i} className="rounded bg-slate-800 px-1.5 py-0.5 font-mono text-xs text-cyan-300">
          {p.slice(1, -1)}
        </code>
      )
    }
    if (p.startsWith('*') && p.endsWith('*') && p.length > 2) {
      return (
        <em key={i} className="italic text-slate-300">
          {p.slice(1, -1)}
        </em>
      )
    }
    return <React.Fragment key={i}>{p}</React.Fragment>
  })
}

export default function MarkdownView({ content = '' }) {
  const lines = String(content).split('\n')
  const elements = []
  let codeBlock = null

  lines.forEach((line, idx) => {
    if (line.trim().startsWith('```')) {
      if (codeBlock === null) {
        codeBlock = []
      } else {
        elements.push(
          <pre
            key={`code-${idx}`}
            className="my-2 overflow-x-auto rounded-xl border border-slate-800 bg-slate-950 p-3 font-mono text-xs text-cyan-200"
          >
            {codeBlock.join('\n')}
          </pre>
        )
        codeBlock = null
      }
      return
    }
    if (codeBlock !== null) {
      codeBlock.push(line)
      return
    }

    if (line.startsWith('#### ')) {
      elements.push(
        <h4 key={idx} className="mt-3 mb-1 text-sm font-semibold text-indigo-300">
          {renderInline(line.slice(5))}
        </h4>
      )
    } else if (line.startsWith('### ')) {
      elements.push(
        <h3 key={idx} className="mt-3 mb-1.5 text-sm font-bold text-white">
          {renderInline(line.slice(4))}
        </h3>
      )
    } else if (line.startsWith('## ')) {
      elements.push(
        <h2 key={idx} className="mt-4 mb-2 text-base font-bold text-white">
          {renderInline(line.slice(3))}
        </h2>
      )
    } else if (line.startsWith('# ')) {
      elements.push(
        <h1 key={idx} className="mt-4 mb-2 text-lg font-extrabold text-white">
          {renderInline(line.slice(2))}
        </h1>
      )
    } else if (line.startsWith('> ')) {
      elements.push(
        <blockquote
          key={idx}
          className="my-1.5 border-l-2 border-cyan-500/70 bg-cyan-500/5 py-1 pl-3 text-xs leading-relaxed text-slate-300"
        >
          {renderInline(line.slice(2))}
        </blockquote>
      )
    } else if (/^[-*]\s+/.test(line)) {
      elements.push(
        <div key={idx} className="flex gap-2 pl-2 text-sm leading-relaxed text-slate-200">
          <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-indigo-400" />
          <span>{renderInline(line.replace(/^[-*]\s+/, ''))}</span>
        </div>
      )
    } else if (/^\d+\.\s+/.test(line)) {
      const m = line.match(/^(\d+\.)\s+(.*)$/)
      elements.push(
        <div key={idx} className="flex gap-2 pl-1 text-sm leading-relaxed text-slate-200">
          <span className="shrink-0 font-semibold text-cyan-400">{m[1]}</span>
          <span>{renderInline(m[2])}</span>
        </div>
      )
    } else if (line.trim() === '---') {
      elements.push(<hr key={idx} className="my-3 border-slate-800" />)
    } else if (line.trim() === '') {
      elements.push(<div key={idx} className="h-1.5" />)
    } else {
      elements.push(
        <p key={idx} className="text-sm leading-relaxed text-slate-200">
          {renderInline(line)}
        </p>
      )
    }
  })

  return <div className="space-y-0.5">{elements}</div>
}
