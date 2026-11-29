import { Icon } from './ui.jsx'

const navItems = [
  { id: 'classify', icon: 'triage' },
  { id: 'search', icon: 'search' },
  { id: 'categories', icon: 'categories' },
  { id: 'docs', icon: 'docs' },
]

export default function Sidebar({ activeTab, collapsed = false, onChange, t, compact = false }) {
  if (compact) {
    return (
      <div className="overflow-x-auto border-b border-zinc-200 bg-white px-4 py-2 dark:border-zinc-800 dark:bg-zinc-950 md:hidden">
        <nav aria-label={t.brandTitle} className="flex min-w-max gap-1">
          {navItems.map(({ id, icon }) => {
            const active = activeTab === id
            return (
              <button
                key={id}
                aria-current={active ? 'page' : undefined}
                className={`inline-flex shrink-0 whitespace-nowrap items-center gap-2 rounded-md px-3 py-1.5 text-sm font-medium transition-colors cursor-pointer ${
                  active
                    ? 'bg-zinc-900 text-zinc-50 dark:bg-zinc-100 dark:text-zinc-900'
                    : 'text-zinc-600 hover:bg-zinc-100 hover:text-zinc-900 dark:text-zinc-400 dark:hover:bg-zinc-800 dark:hover:text-zinc-100'
                }`}
                onClick={() => onChange(id)}
                type="button"
              >
                <Icon name={icon} />
                <span>{t.tabs[id]}</span>
              </button>
            )
          })}
        </nav>
      </div>
    )
  }

  return (
    <aside
      className={`sticky top-0 hidden h-screen shrink-0 flex-col border-r border-zinc-200 bg-white py-4 transition-[width] duration-200 dark:border-zinc-800 dark:bg-zinc-950 md:flex ${
        collapsed ? 'w-14 px-2' : 'w-60 px-3'
      }`}
    >
      <a
        className={`mb-6 flex items-center py-1 text-zinc-950 no-underline dark:text-zinc-50 ${
          collapsed ? 'justify-center px-0' : 'gap-2.5 px-2.5'
        }`}
        href="#main-content"
        title={t.brandTitle}
      >
        <span className="grid h-7 w-7 shrink-0 place-items-center rounded-md bg-zinc-900 text-xs font-bold text-zinc-50 dark:bg-zinc-100 dark:text-zinc-900">
          T
        </span>
        {!collapsed && (
          <div className="min-w-0">
            <div className="truncate text-sm font-semibold leading-tight">{t.brandTitle}</div>
            <div className="truncate text-xs text-zinc-500 dark:text-zinc-400">{t.brandSubtitle}</div>
          </div>
        )}
      </a>

      <nav aria-label={t.brandTitle} className="grid gap-1">
        {navItems.map(({ id, icon }) => {
          const active = activeTab === id
          return (
            <button
              key={id}
              aria-current={active ? 'page' : undefined}
              className={`flex items-center rounded-md py-2 text-left text-sm font-medium transition-colors cursor-pointer ${
                collapsed ? 'justify-center px-0' : 'gap-2.5 px-2.5'
              } ${
                active
                  ? 'bg-zinc-100 text-zinc-950 dark:bg-zinc-800 dark:text-zinc-50'
                  : 'text-zinc-600 hover:bg-zinc-100/70 hover:text-zinc-900 dark:text-zinc-400 dark:hover:bg-zinc-900 dark:hover:text-zinc-100'
              }`}
              onClick={() => onChange(id)}
              title={collapsed ? t.tabs[id] : undefined}
              type="button"
            >
              <Icon className="h-4 w-4 shrink-0" name={icon} />
              {!collapsed && <span className="truncate">{t.tabs[id]}</span>}
            </button>
          )
        })}
      </nav>
    </aside>
  )
}
