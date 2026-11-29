import { Button, Icon, inputStyles } from './ui.jsx'

export default function AppHeader({
  apiUrlInput,
  activeTab,
  healthState,
  lang,
  onApiUrlChange,
  onApplyApiUrl,
  onLangChange,
  onToggleSidebar,
  onToggleTheme,
  sidebarCollapsed,
  theme,
  t,
}) {
  return (
    <header className="sticky top-0 z-20 border-b border-zinc-200 bg-white/95 px-4 py-2.5 backdrop-blur-sm dark:border-zinc-800 dark:bg-zinc-950/95 sm:px-6 lg:px-8">
      <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2 text-sm">
          <button
            aria-expanded={!sidebarCollapsed}
            aria-label="Toggle sidebar"
            className="hidden h-8 w-8 items-center justify-center rounded-md text-zinc-600 transition-colors hover:bg-zinc-100 hover:text-zinc-950 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-zinc-950 dark:text-zinc-400 dark:hover:bg-zinc-800 dark:hover:text-zinc-50 dark:focus-visible:ring-zinc-300 md:inline-flex cursor-pointer"
            onClick={onToggleSidebar}
            type="button"
          >
            <Icon className="h-4 w-4" name="sidebar" />
          </button>
          <span className="hidden h-4 w-px bg-zinc-200 dark:bg-zinc-800 md:inline-block" />
          <span className="font-semibold text-zinc-900 dark:text-zinc-100 md:hidden">{t.brandTitle}</span>
          <span className="hidden text-zinc-500 dark:text-zinc-400 md:inline">
            {t.brandTitle} <span className="mx-1.5 text-zinc-300 dark:text-zinc-700">/</span>
            <span className="font-medium text-zinc-900 dark:text-zinc-100">{t.tabs[activeTab]}</span>
          </span>
        </div>

        <div className="flex w-full items-center gap-2 sm:w-auto">
          <form
            className="flex min-w-0 flex-1 items-center gap-1.5 sm:flex-none"
            onSubmit={(event) => {
              event.preventDefault()
              onApplyApiUrl()
            }}
          >
            <label className="sr-only" htmlFor="api-url">
              {t.apiUrlLabel}
            </label>
            <input
              id="api-url"
              type="text"
              className={`${inputStyles} h-8 min-w-0 flex-1 py-1 font-mono text-xs sm:w-56 sm:flex-none`}
              onChange={(event) => onApiUrlChange(event.target.value)}
              placeholder="Proxy (/api) or http://127.0.0.1:8000"
              value={apiUrlInput}
            />
            <Button size="sm" type="submit">
              <Icon className="h-3.5 w-3.5" name="check" />
              <span className="hidden sm:inline">{t.applyUrl}</span>
            </Button>
          </form>

          <Button
            aria-label={theme === 'dark' ? 'Switch to light mode' : 'Switch to dark mode'}
            className="h-8 w-8 px-0"
            onClick={onToggleTheme}
            size="sm"
            title={theme === 'dark' ? 'Light mode' : 'Dark mode'}
          >
            <Icon className="h-3.5 w-3.5" name={theme === 'dark' ? 'sun' : 'moon'} />
          </Button>

          <div
            aria-label="Language"
            className="inline-flex shrink-0 rounded-md border border-zinc-200 bg-zinc-50 p-0.5 dark:border-zinc-800 dark:bg-zinc-900"
            role="group"
          >
            {['en', 'vi'].map((value) => (
              <button
                key={value}
                aria-pressed={lang === value}
                className={`rounded-sm px-2.5 py-1 text-xs font-medium transition-colors cursor-pointer ${
                  lang === value
                    ? 'bg-white text-zinc-950 shadow-xs dark:bg-zinc-800 dark:text-zinc-50'
                    : 'text-zinc-500 hover:text-zinc-900 dark:text-zinc-400 dark:hover:text-zinc-100'
                }`}
                onClick={() => onLangChange(value)}
                type="button"
              >
                {value.toUpperCase()}
              </button>
            ))}
          </div>
        </div>
      </div>

      <div className="sr-only" aria-live="polite" role="status">
        {healthState.status === 'ok'
          ? `${t.statusOnline}, ${healthState.ticket_count} ${t.ticketsIndexed}`
          : healthState.status === 'error'
            ? t.statusOffline
            : t.statusChecking}
      </div>
    </header>
  )
}
