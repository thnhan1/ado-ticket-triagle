import { useCallback, useEffect, useState } from 'react'
import { apiClient } from './api.js'
import { messages } from './i18n.js'
import AppHeader from './components/AppHeader.jsx'
import CategoriesPanel from './components/CategoriesPanel.jsx'
import ClassifyPanel from './components/ClassifyPanel.jsx'
import DocsPanel from './components/DocsPanel.jsx'
import SearchPanel from './components/SearchPanel.jsx'
import Sidebar from './components/Sidebar.jsx'
import TicketDialog from './components/TicketDialog.jsx'
import { Alert, Button, Icon } from './components/ui.jsx'

const presets = {
  cache: {
    title: 'Stale HTML served on public site after page activation',
    description:
      'Authors activated /content/brand/us/en/home and verified Publish 4503 updated, but external visitors still see yesterday banner on public domain.',
  },
  oak: {
    title: 'Search API latency jumps to 14s with traversed more than 100000 nodes',
    description:
      'Site-wide article search slows down under peak load; error.log floods with TraversingCursor traversed 100000 nodes on cq:Page.',
  },
  saml: {
    title: 'Corporate users stuck in ERR_TOO_MANY_REDIRECTS loop on Okta SSO',
    description:
      'After authenticating on Okta, browser POSTs to /saml_login and redirects infinitely back and forth.',
  },
  ood: {
    title: '3rd floor office espresso machine leaking water under tray',
    description:
      'Facilities request: kitchen coffee grinder makes loud buzzing noise and puddles on counter.',
  },
}

function getStoredValue(key, fallback) {
  try {
    return window.localStorage.getItem(key) || fallback
  } catch {
    return fallback
  }
}

function getInitialTheme() {
  const stored = getStoredValue('ams_theme', '')
  if (stored === 'dark' || stored === 'light') return stored
  try {
    return window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'
  } catch {
    return 'light'
  }
}

export default function App() {
  const [lang, setLang] = useState(() => getStoredValue('ams_lang', 'en'))
  const [theme, setTheme] = useState(getInitialTheme)
  const t = messages[lang] || messages.en
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false)

  useEffect(() => {
    document.documentElement.classList.toggle('dark', theme === 'dark')
    try {
      window.localStorage.setItem('ams_theme', theme)
    } catch {
      // ignore storage errors
    }
  }, [theme])
  const [apiUrlInput, setApiUrlInput] = useState(() => getStoredValue('ams_api_url', ''))
  const [activeBaseUrl, setActiveBaseUrl] = useState(() => getStoredValue('ams_api_url', ''))
  const [connectionAttempt, setConnectionAttempt] = useState(0)
  const [healthState, setHealthState] = useState({
    status: 'checking',
    ticket_count: 0,
    embedding_model: '',
    version: '',
  })
  const [categories, setCategories] = useState([])
  const [selectedCategoryDetail, setSelectedCategoryDetail] = useState(null)
  const [categoryError, setCategoryError] = useState('')
  const [activeTab, setActiveTab] = useState('classify')

  const [title, setTitle] = useState(presets.cache.title)
  const [description, setDescription] = useState(presets.cache.description)
  const [classifyLoading, setClassifyLoading] = useState(false)
  const [classifyError, setClassifyError] = useState('')
  const [classifyResult, setClassifyResult] = useState(null)

  const [query, setQuery] = useState(
    'visitors still see old banner after page publish\ndispatcher statfileslevel invalidate html',
  )
  const [searchCategory, setSearchCategory] = useState('')
  const [searchLimit, setSearchLimit] = useState(10)
  const [searchLoading, setSearchLoading] = useState(false)
  const [searchError, setSearchError] = useState('')
  const [searchResults, setSearchResults] = useState([])
  const [hasSearched, setHasSearched] = useState(false)

  const [modalTicket, setModalTicket] = useState(null)
  const [appError, setAppError] = useState('')

  useEffect(() => {
    let cancelled = false
    setHealthState({ status: 'checking', ticket_count: 0, embedding_model: '', version: '' })
    setSelectedCategoryDetail(null)
    setCategoryError('')

    async function loadInitialData() {
      try {
        const [health, categoryList] = await Promise.all([
          apiClient.health(activeBaseUrl),
          apiClient.categories(activeBaseUrl),
        ])
        if (cancelled) return

        setHealthState({ ...health, status: 'ok' })
        setCategories(categoryList)
        if (categoryList.length > 0) {
          try {
            const detail = await apiClient.categoryDetail(activeBaseUrl, categoryList[0].id)
            if (!cancelled) setSelectedCategoryDetail(detail)
          } catch (error) {
            if (!cancelled) setCategoryError(error instanceof Error ? error.message : String(error))
          }
        }
      } catch {
        if (cancelled) return
        setHealthState({ status: 'error', ticket_count: 0, embedding_model: '', version: '' })
        setCategories([])
      }
    }

    loadInitialData()
    return () => {
      cancelled = true
    }
  }, [activeBaseUrl, connectionAttempt])

  function changeLanguage(next) {
    setLang(next)
    try {
      window.localStorage.setItem('ams_lang', next)
    } catch (error) {
      setAppError(error instanceof Error ? error.message : String(error))
    }
  }

  function applyApiUrl() {
    const nextUrl = apiUrlInput.trim()
    setApiUrlInput(nextUrl)
    setActiveBaseUrl(nextUrl)
    setConnectionAttempt((attempt) => attempt + 1)
    try {
      window.localStorage.setItem('ams_api_url', nextUrl)
    } catch (error) {
      setAppError(error instanceof Error ? error.message : String(error))
    }
  }

  function applyPreset(kind) {
    const preset = presets[kind]
    if (!preset) return
    setTitle(preset.title)
    setDescription(preset.description)
    setClassifyResult(null)
    setClassifyError('')
  }

  async function runClassify() {
    setClassifyLoading(true)
    setClassifyError('')
    try {
      const result = await apiClient.classify(activeBaseUrl, { title, description })
      setClassifyResult(result)
    } catch (error) {
      setClassifyError(error instanceof Error ? error.message : String(error))
    } finally {
      setClassifyLoading(false)
    }
  }

  async function runSearch() {
    const queries = query
      .split(/\r?\n/)
      .map((line) => line.trim())
      .filter(Boolean)

    if (queries.length === 0) return
    setSearchLoading(true)
    setSearchError('')
    setHasSearched(true)

    try {
      if (queries.length === 1) {
        const response = await apiClient.search(activeBaseUrl, {
          q: queries[0],
          limit: searchLimit,
          category: searchCategory,
        })
        setSearchResults(response.results)
      } else {
        const responses = await Promise.all(
          queries.map((searchQuery) =>
            apiClient.search(activeBaseUrl, {
              q: searchQuery,
              limit: searchLimit,
              category: searchCategory,
            }),
          ),
        )
        const byId = new Map()
        responses.forEach((response, queryIndex) => {
          for (const item of response.results || []) {
            if (!byId.has(item.ticket_id)) {
              byId.set(item.ticket_id, {
                ...item,
                hitCount: 1,
                aggScore: item.score,
                matchedQueries: [queries[queryIndex]],
              })
            } else {
              const current = byId.get(item.ticket_id)
              current.hitCount += 1
              current.aggScore = Number((current.aggScore + item.score).toFixed(6))
              current.matchedQueries.push(queries[queryIndex])
            }
          }
        })
        setSearchResults(
          Array.from(byId.values())
            .sort((a, b) => b.hitCount - a.hitCount || b.aggScore - a.aggScore)
            .slice(0, searchLimit)
            .map((item) => ({ ...item, score: item.aggScore })),
        )
      }
    } catch (error) {
      setSearchError(error instanceof Error ? error.message : String(error))
      setSearchResults([])
    } finally {
      setSearchLoading(false)
    }
  }

  const inspectTicket = useCallback(
    async (ticketId) => {
      try {
        const ticket = await apiClient.ticketDetail(activeBaseUrl, ticketId)
        setModalTicket(ticket)
      } catch (error) {
        setAppError(error instanceof Error ? error.message : String(error))
      }
    },
    [activeBaseUrl],
  )

  async function inspectCategory(categoryId) {
    setCategoryError('')
    try {
      const detail = await apiClient.categoryDetail(activeBaseUrl, categoryId)
      setSelectedCategoryDetail(detail)
    } catch (error) {
      setCategoryError(error instanceof Error ? error.message : String(error))
    }
  }

  function searchInCategory(categoryId) {
    setSearchCategory(categoryId)
    setActiveTab('search')
  }

  return (
    <div className="flex min-h-screen bg-zinc-50/60 text-zinc-950 dark:bg-zinc-950 dark:text-zinc-50">
      <a className="skip-link" href="#main-content">
        Skip to content
      </a>

      <Sidebar
        activeTab={activeTab}
        collapsed={sidebarCollapsed}
        onChange={setActiveTab}
        t={t}
      />

      <div className="flex min-w-0 flex-1 flex-col">
        <AppHeader
          activeTab={activeTab}
          apiUrlInput={apiUrlInput}
          healthState={healthState}
          lang={lang}
          onApiUrlChange={setApiUrlInput}
          onApplyApiUrl={applyApiUrl}
          onLangChange={changeLanguage}
          onToggleSidebar={() => setSidebarCollapsed((prev) => !prev)}
          onToggleTheme={() => setTheme((prev) => (prev === 'dark' ? 'light' : 'dark'))}
          sidebarCollapsed={sidebarCollapsed}
          theme={theme}
          t={t}
        />
        <Sidebar activeTab={activeTab} compact onChange={setActiveTab} t={t} />

        <main id="main-content" className="mx-auto w-full max-w-6xl flex-1 p-4 sm:p-6 lg:p-8">
          {appError && (
            <Alert
              action={
                <Button aria-label="Dismiss error" onClick={() => setAppError('')} size="sm" variant="ghost">
                  <Icon name="close" />
                </Button>
              }
              className="mb-6"
              tone="red"
            >
              {appError}
            </Alert>
          )}

          {activeTab === 'classify' && (
            <ClassifyPanel
              description={description}
              error={classifyError}
              loading={classifyLoading}
              onDescriptionChange={setDescription}
              onInspectTicket={inspectTicket}
              onPreset={applyPreset}
              onSubmit={runClassify}
              onTitleChange={setTitle}
              result={classifyResult}
              t={t}
              title={title}
            />
          )}
          {activeTab === 'search' && (
            <SearchPanel
              categories={categories}
              error={searchError}
              hasSearched={hasSearched}
              loading={searchLoading}
              onCategoryChange={setSearchCategory}
              onInspectTicket={inspectTicket}
              onLimitChange={(value) => setSearchLimit(Math.min(50, Math.max(1, value || 1)))}
              onQueryChange={setQuery}
              onSubmit={runSearch}
              query={query}
              results={searchResults}
              searchCategory={searchCategory}
              searchLimit={searchLimit}
              t={t}
            />
          )}
          {activeTab === 'categories' && (
            <CategoriesPanel
              categories={categories}
              categoryError={categoryError}
              onInspectCategory={inspectCategory}
              onSearchInCategory={searchInCategory}
              selectedCategoryDetail={selectedCategoryDetail}
              t={t}
            />
          )}
          {activeTab === 'docs' && <DocsPanel lang={lang} t={t} />}
        </main>
      </div>

      <TicketDialog
        onClose={() => setModalTicket(null)}
        onInspectTicket={inspectTicket}
        ticket={modalTicket}
        t={t}
      />
    </div>
  )
}
