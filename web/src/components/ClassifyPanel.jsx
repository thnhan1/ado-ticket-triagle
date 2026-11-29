import { Alert, Badge, Button, Card, Field, Icon, PageTitle, inputStyles } from './ui.jsx'

export default function ClassifyPanel({
  error,
  loading,
  onInspectTicket,
  onPreset,
  onSubmit,
  result,
  t,
  title,
  description,
  onTitleChange,
  onDescriptionChange,
}) {
  const presets = [
    ['cache', t.classify.presetCache],
    ['oak', t.classify.presetOak],
    ['saml', t.classify.presetSaml],
    ['ood', t.classify.presetOod],
  ]

  return (
    <div className="space-y-6">
      <PageTitle description={t.classify.subheading} title={t.classify.heading} />

      <div className="grid items-start gap-5 xl:grid-cols-[minmax(0,1.05fr)_minmax(340px,0.95fr)]">
        <Card className="overflow-hidden">
          <div className="border-b border-zinc-200 bg-zinc-50/70 px-5 py-3.5 dark:border-zinc-800 dark:bg-zinc-950/60 sm:px-6">
            <p className="text-xs font-medium text-zinc-500 dark:text-zinc-400">{t.classify.presetsLabel}</p>
            <div className="mt-2 flex flex-wrap gap-1.5">
              {presets.map(([kind, label]) => (
                <button
                  key={kind}
                  className="inline-flex items-center rounded-md border border-zinc-200 bg-white px-2.5 py-1 text-xs font-medium text-zinc-700 shadow-xs transition-colors hover:bg-zinc-100 hover:text-zinc-950 dark:border-zinc-800 dark:bg-zinc-900 dark:text-zinc-300 dark:hover:bg-zinc-800 dark:hover:text-zinc-50 cursor-pointer"
                  onClick={() => onPreset(kind)}
                  type="button"
                >
                  {label}
                </button>
              ))}
            </div>
          </div>

          <form
            className="space-y-4 p-5 sm:p-6"
            onSubmit={(event) => {
              event.preventDefault()
              onSubmit()
            }}
          >
            <Field htmlFor="ticket-title" label={t.classify.titleLabel}>
              <input
                id="ticket-title"
                className={inputStyles}
                onChange={(event) => onTitleChange(event.target.value)}
                required
                value={title}
              />
            </Field>

            <Field htmlFor="ticket-description" label={t.classify.descLabel}>
              <textarea
                id="ticket-description"
                className={`${inputStyles} min-h-32 resize-y leading-6`}
                onChange={(event) => onDescriptionChange(event.target.value)}
                required
                rows={5}
                value={description}
              />
            </Field>

            {error && <Alert tone="red">{error}</Alert>}

            <Button disabled={loading} type="submit" variant="primary">
              <Icon name="triage" />
              {loading ? t.classify.runningBtn : t.classify.submitBtn}
            </Button>
          </form>
        </Card>

        <Card className="min-h-[360px] overflow-hidden">
          <div className="flex items-center justify-between gap-3 border-b border-zinc-200 px-5 py-4 dark:border-zinc-800 sm:px-6">
            <h2 className="text-base font-semibold text-zinc-950 dark:text-zinc-50">{t.classify.resultTitle}</h2>
            {result && (
              <Badge tone={result.requires_human_review ? 'amber' : 'green'}>
                {result.requires_human_review ? t.classify.reviewAlert : t.classify.autoRoutable}
              </Badge>
            )}
          </div>

          {!result ? (
            <div className="grid min-h-[280px] content-center justify-items-center p-8 text-center">
              <span className="mb-3 grid h-10 w-10 place-items-center rounded-md border border-zinc-200 bg-zinc-50 text-zinc-500 dark:border-zinc-800 dark:bg-zinc-950 dark:text-zinc-400">
                <Icon className="h-5 w-5" name="triage" />
              </span>
              <p className="max-w-xs text-sm text-zinc-500 dark:text-zinc-400">{t.classify.subheading}</p>
            </div>
          ) : (
            <div className="space-y-5 p-5 sm:p-6">
              {result.potential_duplicate && (
                <Alert
                  action={
                    <Button onClick={() => onInspectTicket(result.duplicate_ticket_id)} size="sm">
                      {t.classify.inspectBtn}
                    </Button>
                  }
                  tone="amber"
                >
                  <div className="font-medium">{t.classify.duplicateAlert}</div>
                  <code className="mt-0.5 block text-xs">{result.duplicate_ticket_id}</code>
                </Alert>
              )}

              {result.requires_human_review && (
                <Alert tone="amber">
                  <span className="font-medium">{t.classify.reviewAlert}: </span>
                  <span className="text-xs">{result.review_reasons?.join(', ')}</span>
                </Alert>
              )}

              <div className="grid gap-3 sm:grid-cols-2">
                <div className="rounded-md border border-zinc-200 bg-zinc-50/60 p-3.5 dark:border-zinc-800 dark:bg-zinc-950/60">
                  <div className="text-xs font-medium text-zinc-500 dark:text-zinc-400">{t.classify.primaryCat}</div>
                  <div className="mt-1 text-base font-semibold text-zinc-950 dark:text-zinc-50">{result.category}</div>
                  {result.subcategory && (
                    <div className="mt-1 text-xs text-zinc-500 dark:text-zinc-400">
                      {t.classify.subcategory}: <code>{result.subcategory}</code>
                    </div>
                  )}
                  {result.is_multi_label && result.predicted_categories?.length > 1 && (
                    <div className="mt-2 flex flex-wrap gap-1">
                      {result.predicted_categories.map((cat) => (
                        <Badge key={cat} tone="blue">
                          {cat}
                        </Badge>
                      ))}
                    </div>
                  )}
                </div>

                <div className="rounded-md border border-zinc-200 bg-zinc-50/60 p-3.5 dark:border-zinc-800 dark:bg-zinc-950/60">
                  <div className="text-xs font-medium text-zinc-500 dark:text-zinc-400">{t.classify.suggestedSkill}</div>
                  <div className="mt-1 font-mono text-sm font-medium text-zinc-950 dark:text-zinc-100 break-words">
                    {result.suggested_skill || '—'}
                  </div>
                </div>
              </div>

              <div>
                <div className="mb-1.5 flex items-center justify-between text-sm">
                  <span className="text-zinc-500 dark:text-zinc-400">{t.classify.confidence}</span>
                  <span className="font-semibold text-zinc-950 dark:text-zinc-50">
                    {(result.confidence * 100).toFixed(1)}%
                  </span>
                </div>
                <div className="h-2 w-full overflow-hidden rounded-full bg-zinc-100 dark:bg-zinc-800">
                  <div
                    className="h-full rounded-full bg-zinc-900 transition-all duration-300 dark:bg-zinc-100"
                    style={{ width: `${Math.min(100, result.confidence * 100)}%` }}
                  />
                </div>
              </div>

              {result.alternatives?.length > 0 && (
                <div>
                  <div className="mb-2 text-xs font-medium text-zinc-500 dark:text-zinc-400">
                    {t.classify.alternatives}
                  </div>
                  <div className="flex flex-wrap gap-1.5">
                    {result.alternatives.map((alternative) => (
                      <Badge key={alternative.category}>
                        {alternative.category} · {(alternative.confidence * 100).toFixed(1)}%
                      </Badge>
                    ))}
                  </div>
                </div>
              )}

              {result.evidence?.length > 0 && (
                <div className="border-t border-zinc-200 pt-4 dark:border-zinc-800">
                  <h3 className="mb-2.5 text-sm font-semibold text-zinc-900 dark:text-zinc-100">
                    {t.classify.evidenceTitle}
                  </h3>
                  <div className="space-y-2">
                    {result.evidence.map((ticket) => {
                      const primaryLink = ticket.ticket_url || ticket.ticket_links?.[0]
                      return (
                        <div
                          key={ticket.ticket_id}
                          className="flex items-center justify-between gap-3 rounded-md border border-zinc-200 px-3 py-2.5 dark:border-zinc-800"
                        >
                          <div className="min-w-0">
                            <div className="truncate text-sm font-medium text-zinc-900 dark:text-zinc-100">
                              {ticket.title}
                            </div>
                            <div className="flex flex-wrap items-center gap-x-2 gap-y-0.5 text-xs text-zinc-500 dark:text-zinc-400">
                              <span>
                                {ticket.ticket_id} · {ticket.category} · {(ticket.similarity * 100).toFixed(1)}%
                              </span>
                              {primaryLink && (
                                <a
                                  className="inline-flex items-center gap-1 font-mono text-zinc-700 underline decoration-zinc-300 underline-offset-2 hover:text-zinc-950 dark:text-zinc-300 dark:decoration-zinc-700 dark:hover:text-zinc-50"
                                  href={primaryLink}
                                  rel="noreferrer"
                                  target="_blank"
                                >
                                  <span>{primaryLink}</span>
                                  <Icon className="h-3 w-3 shrink-0" name="external" />
                                </a>
                              )}
                            </div>
                          </div>
                          <Button onClick={() => onInspectTicket(ticket.ticket_id)} size="sm">
                            {t.classify.inspectBtn}
                          </Button>
                        </div>
                      )
                    })}
                  </div>
                </div>
              )}
            </div>
          )}
        </Card>
      </div>
    </div>
  )
}
