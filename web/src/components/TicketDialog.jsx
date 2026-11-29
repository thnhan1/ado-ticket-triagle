import { useEffect, useRef } from 'react'
import { Alert, Badge, Button, Icon } from './ui.jsx'

export default function TicketDialog({ onClose, onInspectTicket, ticket, t }) {
  const dialogRef = useRef(null)

  useEffect(() => {
    const dlg = dialogRef.current
    if (!dlg) return
    if (ticket && !dlg.open) {
      dlg.showModal()
    } else if (!ticket && dlg.open) {
      dlg.close()
    }
  }, [ticket])

  return (
    <dialog
      ref={dialogRef}
      aria-labelledby="ticket-dialog-title"
      closedby="any"
      className="m-auto w-[calc(100%-2rem)] max-w-2xl rounded-lg border border-zinc-200 bg-white p-0 text-zinc-950 shadow-lg dark:border-zinc-800 dark:bg-zinc-900 dark:text-zinc-50"
      onClose={() => {
        if (dialogRef.current) dialogRef.current.returnValue = ''
        onClose()
      }}
    >
      {ticket && (
        <div>
          <div className="flex items-start justify-between gap-4 border-b border-zinc-200 px-6 py-4 dark:border-zinc-800">
            <div className="min-w-0 space-y-2">
              <div className="flex flex-wrap gap-1.5">
                <Badge tone="blue">{ticket.ticket_id}</Badge>
                <Badge>{ticket.category}</Badge>
                {ticket.subcategory && <Badge>{ticket.subcategory}</Badge>}
              </div>
              <h1 id="ticket-dialog-title" className="text-base font-semibold text-zinc-950 dark:text-zinc-50">
                {ticket.title}
              </h1>
            </div>
            <Button aria-label={t.modal.close} autoFocus onClick={() => dialogRef.current?.close()} size="sm">
              <Icon name="close" />
            </Button>
          </div>

          <div className="space-y-4 px-6 py-5 text-sm">
            {ticket.ticket_links?.length > 0 && (
              <section>
                <div className="text-xs font-medium text-zinc-500 dark:text-zinc-400">{t.modal.ticketLinks}</div>
                <ul className="mt-1 space-y-1">
                  {ticket.ticket_links.map((url) => (
                    <li key={url}>
                      <a
                        className="inline-flex items-center gap-1 font-mono text-xs text-zinc-700 underline decoration-zinc-300 underline-offset-2 hover:text-zinc-950 dark:text-zinc-300 dark:decoration-zinc-700 dark:hover:text-zinc-50"
                        href={url}
                        rel="noreferrer"
                        target="_blank"
                      >
                        {url}
                      </a>
                    </li>
                  ))}
                </ul>
              </section>
            )}

            <section>
              <div className="text-xs font-medium text-zinc-500 dark:text-zinc-400">{t.modal.symptomDesc}</div>
              <p className="mt-1 whitespace-pre-wrap text-zinc-800 dark:text-zinc-200">{ticket.description || '—'}</p>
            </section>

            <section>
              <div className="text-xs font-medium text-zinc-500 dark:text-zinc-400">{t.modal.rootCause}</div>
              <p className="mt-1 whitespace-pre-wrap text-zinc-800 dark:text-zinc-200">{ticket.root_cause || '—'}</p>
            </section>

            <section>
              <div className="text-xs font-medium text-zinc-500 dark:text-zinc-400">{t.modal.workaround}</div>
              <p className="mt-1 whitespace-pre-wrap text-zinc-800 dark:text-zinc-200">{ticket.workaround || '—'}</p>
            </section>

            <section>
              <div className="text-xs font-medium text-zinc-500 dark:text-zinc-400">{t.modal.resolution}</div>
              <p className="mt-1 whitespace-pre-wrap text-zinc-800 dark:text-zinc-200">
                {ticket.completed_solution || ticket.resolution || '—'}
              </p>
            </section>

            {ticket.related_tickets?.length > 0 && (
              <section className="border-t border-zinc-200 pt-3 dark:border-zinc-800">
                <div className="text-xs font-medium text-zinc-500 dark:text-zinc-400">{t.modal.relatedTickets}</div>
                <div className="mt-2 flex flex-wrap gap-1.5">
                  {ticket.related_tickets.map((relId) => (
                    <Button
                      key={relId}
                      onClick={() => onInspectTicket?.(relId)}
                      size="sm"
                      variant="outline"
                    >
                      <span className="font-mono">{relId}</span>
                      <Icon className="h-3 w-3" name="arrow" />
                    </Button>
                  ))}
                </div>
              </section>
            )}

            <Alert tone="amber">{t.modal.disclaimer}</Alert>
          </div>
        </div>
      )}
    </dialog>
  )
}
