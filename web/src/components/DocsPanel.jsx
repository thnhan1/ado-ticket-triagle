import { useEffect, useState } from 'react'
import { Alert, Badge, Button, Card, Icon, PageTitle } from './ui.jsx'

const opsCommands = `# 1. Ingest tickets.jsonl into SQLite FTS5 + ONNX embeddings
.venv\\Scripts\\python.exe -m ingestion.ingest

# 2. Run FastAPI REST Server (Swagger at /docs)
.venv\\Scripts\\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000

# 3. Run Search & Classify Benchmark
.venv\\Scripts\\python.exe -m eval.eval`

const cliExamples = `# Health check
.venv\\Scripts\\python.exe scripts/ams_client.py health

# Multi-query search
.venv\\Scripts\\python.exe scripts/ams_client.py search \\
  -q "visitors see old banner after publish" \\
  -q "dispatcher statfileslevel invalidate" --limit 5

# Classify ticket
.venv\\Scripts\\python.exe scripts/ams_client.py classify \\
  --title "Stale HTML on publish" \\
  --description "Published page updated on 4503 but CDN serves old HTML"`

const endpoints = [
  { method: 'GET', path: '/api/v1/search?q=&limit=10&category=', en: 'Hybrid BM25 + vector search', vi: 'Tìm kiếm kết hợp BM25 + vector' },
  { method: 'GET', path: '/api/v1/tickets/{id}', en: 'Ticket detail by ID', vi: 'Chi tiết ticket theo ID' },
  { method: 'GET', path: '/api/v1/categories', en: 'List categories with ticket counts', vi: 'Danh sách danh mục kèm số lượng ticket' },
  { method: 'GET', path: '/api/v1/categories/{id}', en: 'Category keywords and subcategories', vi: 'Từ khóa và danh mục con' },
  { method: 'POST', path: '/api/v1/classify', en: 'Classify {title, description}', vi: 'Phân loại {title, description}' },
  { method: 'GET', path: '/api/v1/health', en: 'Service version, ticket count & model', vi: 'Phiên bản, số ticket và model' },
]

export default function DocsPanel({ lang, t }) {
  const [copied, setCopied] = useState('')
  const [copyError, setCopyError] = useState('')

  useEffect(() => {
    if (!copied) return undefined
    const timer = window.setTimeout(() => setCopied(''), 1800)
    return () => window.clearTimeout(timer)
  }, [copied])

  async function copySnippet(key, text) {
    setCopyError('')
    try {
      await navigator.clipboard.writeText(text)
      setCopied(key)
    } catch (error) {
      setCopyError(error instanceof Error ? error.message : String(error))
    }
  }

  const local = lang === 'vi'

  return (
    <div className="space-y-6">
      <PageTitle description={t.docs.subtitle} title={t.docs.title} />

      {copyError && <Alert tone="red">{copyError}</Alert>}

      <Card className="p-5 sm:p-6">
        <h2 className="mb-3 text-base font-semibold text-zinc-950 dark:text-zinc-50">
          {t.docs.sections.restTitle}
        </h2>
        <div className="overflow-x-auto rounded-md border border-zinc-200 dark:border-zinc-800">
          <table className="w-full min-w-[560px] border-collapse text-left text-sm">
            <thead className="border-b border-zinc-200 bg-zinc-50 text-xs font-medium text-zinc-500 dark:border-zinc-800 dark:bg-zinc-950 dark:text-zinc-400">
              <tr>
                <th className="px-4 py-2.5">{local ? 'Phương thức' : 'Method'}</th>
                <th className="px-4 py-2.5">Endpoint</th>
                <th className="px-4 py-2.5">{local ? 'Mô tả' : 'Description'}</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-zinc-200 dark:divide-zinc-800">
              {endpoints.map((endpoint) => (
                <tr key={endpoint.path} className="hover:bg-zinc-50/60 dark:hover:bg-zinc-800/40">
                  <td className="px-4 py-2.5">
                    <Badge>{endpoint.method}</Badge>
                  </td>
                  <td className="px-4 py-2.5 font-mono text-xs text-zinc-900 dark:text-zinc-100">{endpoint.path}</td>
                  <td className="px-4 py-2.5 text-xs text-zinc-600 dark:text-zinc-400">
                    {local ? endpoint.vi : endpoint.en}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>

      <Card className="p-5 sm:p-6">
        <h2 className="text-base font-semibold text-zinc-950 dark:text-zinc-50">{t.docs.sections.cliTitle}</h2>
        <CodeSnippet copied={copied === 'cli'} onCopy={() => copySnippet('cli', cliExamples)} t={t}>
          {cliExamples}
        </CodeSnippet>
      </Card>

      <Card className="p-5 sm:p-6">
        <h2 className="text-base font-semibold text-zinc-950 dark:text-zinc-50">{t.docs.sections.commandsTitle}</h2>
        <CodeSnippet copied={copied === 'ops'} onCopy={() => copySnippet('ops', opsCommands)} t={t}>
          {opsCommands}
        </CodeSnippet>
      </Card>

      <Card className="p-5 sm:p-6">
        <h2 className="text-base font-semibold text-zinc-950 dark:text-zinc-50">{t.docs.sections.devNotesTitle}</h2>
        <ul className="mt-3 list-disc space-y-2 pl-5 text-sm text-zinc-600 dark:text-zinc-400">
          {(t.docs.devNotes || []).map((note) => (
            <li key={note}>{note}</li>
          ))}
        </ul>
      </Card>
    </div>
  )
}

function CodeSnippet({ children, copied, onCopy, t }) {
  return (
    <div className="relative mt-3">
      <Button
        className="absolute right-2.5 top-2.5 border-zinc-700 bg-zinc-800 text-zinc-100 hover:bg-zinc-700 dark:border-zinc-700 dark:bg-zinc-800 dark:text-zinc-100"
        onClick={onCopy}
        size="sm"
      >
        <Icon className="h-3.5 w-3.5" name={copied ? 'check' : 'copy'} />
        {copied ? t.docs.copied : t.docs.copy}
      </Button>
      <pre className="overflow-x-auto rounded-md border border-zinc-800 bg-zinc-950 p-4 pr-24 text-xs leading-6 text-zinc-100">
        {children}
      </pre>
    </div>
  )
}
