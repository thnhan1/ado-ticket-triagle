import { Alert, Badge, Button, Card, Icon, PageTitle } from './ui.jsx'

export default function CategoriesPanel({
  categories,
  categoryError,
  onInspectCategory,
  onSearchInCategory,
  selectedCategoryDetail,
  t,
}) {
  return (
    <div className="space-y-6">
      <PageTitle description={t.categories.subheading} title={t.categories.heading} />

      {categoryError && <Alert tone="red">{categoryError}</Alert>}

      <div className="grid items-start gap-5 xl:grid-cols-[minmax(0,1.1fr)_minmax(320px,0.9fr)]">
        <div className="grid gap-3 sm:grid-cols-2">
          {categories.map((category) => {
            const selected = selectedCategoryDetail?.id === category.id
            return (
              <button
                key={category.id}
                aria-pressed={selected}
                className={`rounded-lg border p-4 text-left transition-colors cursor-pointer ${
                  selected
                    ? 'border-zinc-900 bg-white ring-1 ring-zinc-900 dark:border-zinc-200 dark:bg-zinc-900 dark:ring-zinc-200'
                    : 'border-zinc-200 bg-white shadow-xs hover:border-zinc-300 dark:border-zinc-800 dark:bg-zinc-900 dark:hover:border-zinc-700'
                }`}
                onClick={() => onInspectCategory(category.id)}
                type="button"
              >
                <div className="flex items-center justify-between gap-2">
                  <span
                    className={`grid h-8 w-8 place-items-center rounded-md text-xs font-semibold ${
                      selected
                        ? 'bg-zinc-900 text-zinc-50 dark:bg-zinc-100 dark:text-zinc-900'
                        : 'bg-zinc-100 text-zinc-700 dark:bg-zinc-800 dark:text-zinc-300'
                    }`}
                  >
                    {category.name.slice(0, 1).toUpperCase()}
                  </span>
                  <Badge>{category.ticket_count}</Badge>
                </div>
                <h2 className="mt-3 text-sm font-semibold text-zinc-950 dark:text-zinc-50">{category.name}</h2>
                <p className="mt-1 line-clamp-2 text-xs leading-5 text-zinc-500 dark:text-zinc-400">
                  {category.description}
                </p>
              </button>
            )
          })}

          {categories.length === 0 && (
            <Card className="p-5 sm:col-span-2">
              <p className="text-sm text-zinc-500 dark:text-zinc-400">{t.statusOffline}</p>
            </Card>
          )}
        </div>

        <Card className="overflow-hidden">
          {!selectedCategoryDetail ? (
            <div className="grid min-h-[260px] content-center justify-items-center p-8 text-center">
              <span className="mb-3 grid h-10 w-10 place-items-center rounded-md border border-zinc-200 bg-zinc-50 text-zinc-500 dark:border-zinc-800 dark:bg-zinc-950 dark:text-zinc-400">
                <Icon className="h-5 w-5" name="categories" />
              </span>
              <p className="text-sm text-zinc-500 dark:text-zinc-400">{t.categories.subheading}</p>
            </div>
          ) : (
            <div>
              <div className="border-b border-zinc-200 bg-zinc-50/70 p-5 dark:border-zinc-800 dark:bg-zinc-950/60">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <h2 className="text-base font-semibold text-zinc-950 dark:text-zinc-50">
                      {selectedCategoryDetail.name}
                    </h2>
                    <code className="text-xs text-zinc-500 dark:text-zinc-400">{selectedCategoryDetail.id}</code>
                  </div>
                  <Button
                    onClick={() => onSearchInCategory(selectedCategoryDetail.id)}
                    size="sm"
                    variant="primary"
                  >
                    <Icon className="h-3.5 w-3.5" name="search" />
                    {t.categories.searchThisCat}
                  </Button>
                </div>
                <p className="mt-2 text-sm text-zinc-600 dark:text-zinc-400">{selectedCategoryDetail.description}</p>
              </div>

              <div className="space-y-4 p-5">
                <div>
                  <div className="text-xs font-medium text-zinc-500 dark:text-zinc-400">
                    {t.categories.suggestedSkill}
                  </div>
                  <code className="mt-1 inline-block rounded-md border border-zinc-200 bg-zinc-50 px-2 py-1 text-xs text-zinc-900 dark:border-zinc-800 dark:bg-zinc-950 dark:text-zinc-100">
                    {selectedCategoryDetail.suggested_skill || '—'}
                  </code>
                </div>

                <div className="border-t border-zinc-200 pt-4 dark:border-zinc-800">
                  <div className="text-xs font-medium text-zinc-500 dark:text-zinc-400">
                    {t.categories.subcategories}
                  </div>
                  <div className="mt-2 flex flex-wrap gap-1.5">
                    {(selectedCategoryDetail.subcategories || []).map((sub) => (
                      <Badge key={sub}>{sub}</Badge>
                    ))}
                  </div>
                </div>

                <div className="border-t border-zinc-200 pt-4 dark:border-zinc-800">
                  <div className="text-xs font-medium text-zinc-500 dark:text-zinc-400">{t.categories.keywords}</div>
                  <div className="mt-2 flex flex-wrap gap-1.5">
                    {(selectedCategoryDetail.keywords || []).map((kw) => (
                      <Badge key={kw} className="font-mono">
                        {kw}
                      </Badge>
                    ))}
                  </div>
                </div>
              </div>
            </div>
          )}
        </Card>
      </div>
    </div>
  )
}
