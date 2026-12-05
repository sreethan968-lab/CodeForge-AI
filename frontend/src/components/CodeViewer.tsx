import { useEffect, useRef, useState } from 'react'
import {
  Copy,
  Check,
  FileCode,
  LoaderCircle,
} from 'lucide-react'

import { PrismLight as SyntaxHighlighter } from 'react-syntax-highlighter'

import python from 'react-syntax-highlighter/dist/esm/languages/prism/python'
import javascript from 'react-syntax-highlighter/dist/esm/languages/prism/javascript'
import typescript from 'react-syntax-highlighter/dist/esm/languages/prism/typescript'
import jsx from 'react-syntax-highlighter/dist/esm/languages/prism/jsx'
import tsx from 'react-syntax-highlighter/dist/esm/languages/prism/tsx'
import csharp from 'react-syntax-highlighter/dist/esm/languages/prism/csharp'
import cpp from 'react-syntax-highlighter/dist/esm/languages/prism/cpp'
import c from 'react-syntax-highlighter/dist/esm/languages/prism/c'
import java from 'react-syntax-highlighter/dist/esm/languages/prism/java'
import markup from 'react-syntax-highlighter/dist/esm/languages/prism/markup'
import css from 'react-syntax-highlighter/dist/esm/languages/prism/css'
import scss from 'react-syntax-highlighter/dist/esm/languages/prism/scss'
import json from 'react-syntax-highlighter/dist/esm/languages/prism/json'
import markdown from 'react-syntax-highlighter/dist/esm/languages/prism/markdown'
import sql from 'react-syntax-highlighter/dist/esm/languages/prism/sql'
import bash from 'react-syntax-highlighter/dist/esm/languages/prism/bash'
import powershell from 'react-syntax-highlighter/dist/esm/languages/prism/powershell'
import go from 'react-syntax-highlighter/dist/esm/languages/prism/go'
import rust from 'react-syntax-highlighter/dist/esm/languages/prism/rust'
import ruby from 'react-syntax-highlighter/dist/esm/languages/prism/ruby'
import php from 'react-syntax-highlighter/dist/esm/languages/prism/php'
import swift from 'react-syntax-highlighter/dist/esm/languages/prism/swift'
import kotlin from 'react-syntax-highlighter/dist/esm/languages/prism/kotlin'
import lua from 'react-syntax-highlighter/dist/esm/languages/prism/lua'
import dart from 'react-syntax-highlighter/dist/esm/languages/prism/dart'
import yaml from 'react-syntax-highlighter/dist/esm/languages/prism/yaml'
import toml from 'react-syntax-highlighter/dist/esm/languages/prism/toml'
import { vscDarkPlus } from 'react-syntax-highlighter/dist/esm/styles/prism'

import type {
  RepositoryFile,
  FileContent,
} from '../services/repositoryApi.ts'

const supportedLanguages = {
  python,
  javascript,
  typescript,
  jsx,
  tsx,
  csharp,
  cpp,
  c,
  java,
  markup,
  css,
  scss,
  json,
  markdown,
  sql,
  bash,
  powershell,
  go,
  rust,
  ruby,
  php,
  swift,
  kotlin,
  lua,
  dart,
  yaml,
  toml,
}
Object.entries(supportedLanguages).forEach(
  ([name, grammar]) => {
    SyntaxHighlighter.registerLanguage(name, grammar)
  }
)

interface CodeViewerProps {
  file: RepositoryFile | null
  content: FileContent | null
  loading: boolean
  error: string
  focusRequest: { line: number; nonce: number } | null
}

const languageMap: Record<string, string> = {
  Python: 'python',
  JavaScript: 'javascript',
  TypeScript: 'typescript',
  'C#': 'csharp',
  'C++': 'cpp',
  C: 'c',
  Java: 'java',
  HTML: 'markup',
  CSS: 'css',
  SCSS: 'scss',
  JSON: 'json',
  Markdown: 'markdown',
  SQL: 'sql',
  Bash: 'bash',
  PowerShell: 'powershell',
  Go: 'go',
  Rust: 'rust',
  Ruby: 'ruby',
  PHP: 'php',
  Swift: 'swift',
  Kotlin: 'kotlin',
  Lua: 'lua',
  Dart: 'dart',
  YAML: 'yaml',
}

function resolveLanguage(file: RepositoryFile): string {
  const extensionMap: Record<string, string> = {
    '.tsx': 'tsx',
    '.jsx': 'jsx',
    '.json': 'json',
    '.md': 'markdown',
    '.yaml': 'yaml',
    '.yml': 'yaml',
    '.xml': 'markup',
    '.toml': 'toml',
    '.sh': 'bash',
    '.ps1': 'powershell',
  }

  return (
    extensionMap[file.extension] ||
    languageMap[file.language] ||
    'text'
  )
}

function formatSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`
  return `${(bytes / 1024).toFixed(1)} KB`
}

export function CodeViewer({
  file,
  content,
  loading,
  error,
  focusRequest,
}: CodeViewerProps) {
  const [copiedPath, setCopiedPath] = useState('')
  const [copyError, setCopyError] = useState('')
  const sourceBodyRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (!focusRequest) return

    sourceBodyRef.current
      ?.querySelector(`#source-line-${focusRequest.line}`)
      ?.scrollIntoView({ behavior: 'smooth', block: 'center' })
  }, [focusRequest, content])

  async function copyCode() {
    if (!content) return

    try {
      await navigator.clipboard.writeText(content.content)
      setCopiedPath(content.path)
      setCopyError('')
    } catch {
      setCopyError('Unable to copy source code.')
    }
  }

  if (!file) {
    return (
      <div className="viewer-empty">
        <FileCode size={32} />
        <h3>No file selected</h3>
        <p>Select a file from the explorer to view its source.</p>
      </div>
    )
  }

  return (
    <section className="code-viewer">
      <div className="viewer-tab">
        <FileCode size={15} />
        <span>{file.name}</span>
        <small>Read-only</small>
      </div>

      <div className="viewer-toolbar">
        <span className="viewer-path mono">
          {file.path}
        </span>

        <button
          type="button"
          className="viewer-copy"
          disabled={!content || loading || !!error}
          onClick={copyCode}
        >
          {copiedPath === file.path
            ? <Check size={14} />
            : <Copy size={14} />}

          {copiedPath === file.path
            ? 'Copied'
            : 'Copy code'}
        </button>
      </div>

      {copyError && (
        <div className="repo-error" role="alert">
          {copyError}
        </div>
      )}

      <div className="viewer-body" ref={sourceBodyRef}>
        {loading ? (
          <div className="viewer-empty">
            <LoaderCircle
              size={25}
              className="repo-spinner"
            />
            <p>Loading source code...</p>
          </div>
        ) : error ? (
          <div className="viewer-empty" role="alert">
            <h3>Preview unavailable</h3>
            <p>{error}</p>
          </div>
        ) : !file.is_readable ? (
          <div className="viewer-empty">
            <h3>Preview unavailable</h3>
            <p>
              Binary or oversized files cannot be previewed.
            </p>
          </div>
        ) : content ? (
          content.size_bytes > 200 * 1024 ? (
            <pre className="viewer-plain">
              {content.content.split('\n').map((line, index, lines) => (
                <span
                  key={index}
                  id={`source-line-${index + 1}`}
                >
                  {line}{index < lines.length - 1 ? '\n' : ''}
                </span>
              ))}
            </pre>
          ) : (
            <SyntaxHighlighter
              language={resolveLanguage(file)}
              style={vscDarkPlus}
              showLineNumbers
              wrapLongLines={false}
              wrapLines
              lineProps={lineNumber => ({
                id: `source-line-${lineNumber}`,
              })}
              customStyle={{
                margin: 0,
                padding: '16px 12px',
                background: '#09090b',
                fontSize: '12px',
                lineHeight: '1.7',
                minHeight: '100%',
              }}
              codeTagProps={{
                style: {
                  fontFamily: '"Geist Mono Variable", monospace',
                },
              }}
              lineNumberStyle={{
                color: '#52525b',
                minWidth: '3em',
                paddingRight: '1.5em',
              }}
            >
              {content.content}
            </SyntaxHighlighter>
          )
        ) : (
          <div className="viewer-empty">
            <p>No source content available.</p>
          </div>
        )}
      </div>

      <div className="viewer-statusbar">
        <span>{file.language}</span>
        <span>{formatSize(file.size_bytes)}</span>

        {content && (
          <>
            <span>{content.line_count} lines</span>
            <span>{content.encoding.toUpperCase()}</span>
          </>
        )}

        <span className="viewer-readonly">
          Read-only
        </span>
      </div>
    </section>
  )
}

