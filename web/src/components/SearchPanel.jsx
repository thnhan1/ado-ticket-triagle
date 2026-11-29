import { Alert, Badge, Button, Card, Field, Icon, PageTitle, inputStyles } from './ui.jsx'

export default function SearchPanel({
  categories,
  error,
  hasSearched,
  loading,
  onCategoryChange,
  onInspectTicket,
  onLimitChange,
  onQueryChange,
  onSubmit,
  query,
  results,
  searchCategory,
  searchLimit,
  t,
}) {
  return (
    <div className="space-y-6">
      <PageTitle description={t.search.subheading} title={t.search.heading} />

      <Card className="p-5 sm:p-6">
        <form
          className="grid items-start gap-4 lg:grid-cols-[minmax(0,1fr)_260px]"
          onSubmit={(event) => {
            event.preventDefault()
            onSubmit()
          }}
        >
          <Field hint={t.search.multiQueryHint} htmlFor="search-query" label={t.search.queryLabel}>
            <textarea
              id="search-query"
              className={`${inputStyles} min-h-24 resize-y font-mono text-xs leading-6`}
              onChange={(event) => onQueryChange(event.target.value)}
              placeholder={t.search.queryPlaceholder}
              required
              rows={3}
              value={query}
            />
          </Field>

          <div className="space-y-3">
            <Field htmlFor="search-category" label={t.search.categoryFilter}>
              <select
                id="search-category"
                className={inputStyles}
                onChange={(event) => onCategoryChange(event.target.value)}
                value={searchCategory}
              >
                <option value="">{t.search.allCategories}</option>
                {categories.map((category) => (
                  <option key={category.id} value={category.id}>
                    {category.name} ({category.ticket_count})
                  </option>
                ))}
              </select>
            </Field>

            <div className="flex items-end gap-2">
              <div className="flex-1">
                <Field htmlFor="search-limit" label={t.search.limitLabel}>
                  <input
                    id="search-limit"
                    className={inputStyles}
                    max={50}
                    min={1}
                    onChange={(event) => onLimitChange(Number(event.target.value))}
                    type="number"
                    value={searchLimit}
                  />
                </Field>
              </div>
              <Button disabled={loading} type="submit" variant="primary">
                <Icon name="search" />
                {loading ? t.search.searchingBtn : t.search.searchBtn}
              </Button>
            </div>
          </div>
        </form>

        {error && (
          <Alert className="mt-4" tone="red">
            {error}
          </Alert>
        )}
      </Card>

      <div className="flex items-center justify-between">
        <h2 className="text-sm font-semibold text-zinc-900 dark:text-zinc-100">
          {hasSearched ? `${results.length} results` : t.search.heading}
        </h2>
        {results.length > 0 && <Badge tone="blue">{results.length} matches</Badge>}
      </div>

      {results.length === 0 ? (
        <Card className="grid min-h-[200px] place-items-center p-8 text-center">
          <div>
            <span className="mx-auto mb-3 grid h-10 w-10 place-items-center rounded-md border border-zinc-200 bg-zinc-50 text-zinc-500 dark:border-zinc-800 dark:bg-zinc-950 dark:text-zinc-400">
              <Icon className="h-5 w-5" name="search" />
            </span>
            <p className="text-sm font-medium text-zinc-900 dark:text-zinc-100">
              {hasSearched ? t.search.noResults : t.search.queryPlaceholder}
            </p>
            {!hasSearched && <p className="mt-1 text-xs text-zinc-500 dark:text-zinc-400">{t.search.multiQueryHint}</p>}
          </div>
        </Card>
      ) : (
        <div className="space-y-2.5">
          {results.map((ticket, index) => {
            const primaryLink = ticket.ticket_url || ticket.ticket_links?.[0]
            return (
              <Card key={ticket.ticket_id} className="p-4 transition-colors hover:border-zinc-300 dark:hover:border-zinc-700 sm:p-5">
                <div className="flex flex-col gap-3 sm:flex-row sm:items-start">
                  <span className="grid h-7 w-7 shrink-0 place-items-center rounded-md bg-zinc-100 text-xs font-semibold text-zinc-600 dark:bg-zinc-800 dark:text-zinc-300">
                    {String(index + 1).padStart(2, '0')}
                  </span>
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <code className="text-xs font-semibold text-zinc-950 dark:text-zinc-50">{ticket.ticket_id}</code>
                      <Badge>{ticket.category}</Badge>
                      <Badge tone="blue">{ticket.score.toFixed(4)}</Badge>
                      {primaryLink && (
                        <a
                          className="inline-flex items-center gap-1 font-mono text-xs text-zinc-600 underline decoration-zinc-300 underline-offset-2 hover:text-zinc-950 dark:text-zinc-400 dark:decoration-zinc-700 dark:hover:text-zinc-100"
                          href={primaryLink}
                          rel="noreferrer"
                          target="_blank"
                        >
                          <span>{primaryLink}</span>
                          <Icon className="h-3 w-3 shrink-0" name="external" />
                        </a>
                      )}
                    </div>
                    <h3 className="mt-1.5 text-sm font-semibold text-zinc-950 dark:text-zinc-50">{ticket.title}</h3>
                    <p className="mt-1 text-sm text-zinc-600 dark:text-zinc-400">{ticket.root_cause}</p>
                    {ticket.related_tickets?.length > 0 && (
                      <div className="mt-2 flex flex-wrap items-center gap-1.5 text-xs text-zinc-500 dark:text-zinc-400">
                        <span>{t.modal.relatedTickets}:</span>
                        {ticket.related_tickets.map((relId) => (
                          <button
                            key={relId}
                            className="inline-flex items-center rounded border border-zinc-200 bg-zinc-50 px-1.5 py-0.5 font-mono text-[11px] text-zinc-700 hover:bg-zinc-100 dark:border-zinc-800 dark:bg-zinc-900 dark:text-zinc-300 dark:hover:bg-zinc-800 cursor-pointer"
                            onClick={() => onInspectTicket(relId)}
                            type="button"
                          >
                            {relId}
                          </button>
                        ))}
                      </div>
                    )}
                  </div>
                  <Button onClick={() => onInspectTicket(ticket.ticket_id)} size="sm">
                    {t.classify.inspectBtn}
                    <Icon className="h-3.5 w-3.5" name="arrow" />
                  </Button>
                </div>
              </Card>
            )
          })}
        </div>
      )}
    </div>
  )
}
