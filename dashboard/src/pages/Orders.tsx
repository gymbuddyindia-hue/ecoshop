import { useMemo, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useConfirm } from '../components/Confirm'
import { api, ApiError, apiList } from '../lib/api'
import { ApprovalNotice } from '../components/ApprovalNotice'
import { filedForApproval } from '../lib/approvals'
import { Modal } from '../components/Modal'
import type { ControllerOrder, OrderFulfilment } from '../lib/types'
import './orders.css'

/**
 * Every order placed by a customer, for the office to monitor.
 *
 * Two jobs live here. First, approval: an order is invisible to its sellers
 * until a controller releases it, so nothing reaches a farmer unchecked and
 * that queue is the one that holds up deliveries.
 *
 * Second, money is the reason this page has actions and not just a list: all customer
 * money reaches the department first, so a controller confirming payment here is
 * what writes the ledger rows the Reports page and the farmer payout sheet are
 * built from. Nothing else in the product writes them.
 */

type Filter =
  | 'all'
  | 'to_approve'
  | 'to_collect'
  | 'to_confirm'
  | 'undelivered'
  | 'settled'
  | 'written_off'

const FILTERS: { value: Filter; label: string }[] = [
  { value: 'all', label: 'All' },
  { value: 'to_approve', label: 'Waiting for approval' },
  { value: 'to_collect', label: 'Cash to collect' },
  { value: 'to_confirm', label: 'Money to confirm' },
  { value: 'undelivered', label: 'Not delivered yet' },
  { value: 'settled', label: 'Settled' },
  { value: 'written_off', label: 'Written off' },
]

const PAYMENT_LABELS: Record<string, string> = {
  prepaid: 'Paid online',
  cod_upi: 'UPI at delivery',
  cod_cash: 'Cash at delivery',
}

const DELIVERY_LABELS: Record<string, string> = {
  awaiting_approval: 'waiting for approval',
}

const PAYMENT_STATUS_LABELS: Record<string, string> = {
  pending: 'Not paid yet',
  captured: 'Paid',
  awaiting_deposit: 'Cash held, not deposited',
  reconciled: 'Cash deposited',
  failed: 'Failed',
  refunded: 'Refunded',
}

/** Reuse the listing pill colours: green settled, amber waiting, red trouble. */
function paymentPill(status: string): string {
  if (status === 'captured' || status === 'reconciled') return 'pill-live'
  if (status === 'failed' || status === 'refunded') return 'pill-rejected'
  return 'pill-pending'
}

function deliveryPill(status: string): string {
  if (status === 'delivered') return 'pill-live'
  if (status === 'cancelled') return 'pill-rejected'
  return 'pill-pending'
}

function deliveryLabel(status: string): string {
  return DELIVERY_LABELS[status] ?? status.replace(/_/g, ' ')
}

function label(map: Record<string, string>, key: string): string {
  return map[key] ?? key.replace(/_/g, ' ')
}

function formatDate(iso: string): string {
  return new Date(iso).toLocaleString('en-IN', {
    day: 'numeric',
    month: 'short',
    hour: 'numeric',
    minute: '2-digit',
  })
}

function isDelivered(order: ControllerOrder): boolean {
  return order.fulfilments.every((f) => f.delivery_status === 'delivered')
}

/** Cash taken at the door but not yet handed in at the office. */
function needsCashCollection(order: ControllerOrder): boolean {
  if (order.is_void) return false
  return order.payment_mode === 'cod_cash' && order.payment_status === 'pending'
}

/** Money in hand and ready to be booked into the ledger. */
function needsConfirmation(order: ControllerOrder): boolean {
  if (order.is_void) return false
  if (order.payment_status === 'awaiting_deposit') return true
  return order.payment_mode !== 'cod_cash' && order.payment_status === 'pending'
}

/**
 * Whether writing this order off is still possible.
 *
 * Any order that is not already written off. That includes one already
 * delivered and paid: a delivery is sometimes recorded that never happened, and
 * the office has to be able to correct it. The ledger rows stay where they are,
 * because the ledger is append-only, and simply stop counting.
 *
 * Only the Primary Controller can complete it. Another controller pressing the
 * button sends it to them.
 */
function canBeVoided(order: ControllerOrder): boolean {
  return !order.is_void
}

/** Money already banked against an order, so writing it off means paying it back. */
function moneyIsIn(order: ControllerOrder): boolean {
  return ['captured', 'reconciled', 'awaiting_deposit'].includes(order.payment_status)
}

function isSettled(order: ControllerOrder): boolean {
  return order.payment_status === 'captured' || order.payment_status === 'reconciled'
}

export function Orders() {
  const qc = useQueryClient()
  const [filter, setFilter] = useState<Filter>('all')
  const [confirming, setConfirming] = useState<ControllerOrder | null>(null)
  const [sentForApproval, setSentForApproval] = useState('')
  const [undoing, setUndoing] = useState<{
    order: ControllerOrder
    fulfilment: OrderFulfilment
  } | null>(null)

  const { data, isLoading, error } = useQuery({
    queryKey: ['orders'],
    queryFn: () => apiList<ControllerOrder>('/api/orders/'),
  })

  const refresh = () => {
    qc.invalidateQueries({ queryKey: ['orders'] })
    // Confirming payment writes ledger rows, so the money pages are now stale.
    qc.invalidateQueries({ queryKey: ['ledger'] })
    qc.invalidateQueries({ queryKey: ['payouts'] })
  }

  /** After a guarded action: either it happened, or it went to the Primary
   *  Controller and the page has to say so. */
  const settle = (result: unknown) => {
    const filed = filedForApproval(result)
    setSentForApproval(filed ?? '')
    refresh()
  }

  const confirm = useConfirm()
  const collectCash = useMutation({
    mutationFn: (order: ControllerOrder) =>
      api(`/api/orders/${order.id}/collect_cash/`, { method: 'POST' }),
    onSuccess: refresh,
  })

  // Produce the customer is coming to fetch needs somebody to say it is
  // actually there. For office collections that somebody is the office, so the
  // step lives here as well as on the farmer's phone.
  const setFulfilmentStatus = useMutation({
    mutationFn: ({ id, status }: { id: number; status: string }) =>
      api(`/api/orders/fulfilments/${id}/`, {
        method: 'PATCH',
        body: { delivery_status: status },
      }),
    onSuccess: refresh,
  })

  const approve = useMutation({
    mutationFn: (order: ControllerOrder) =>
      api(`/api/orders/${order.id}/approve/`, { method: 'POST' }),
    onSuccess: refresh,
  })

  const [voiding, setVoiding] = useState<ControllerOrder | null>(null)

  const rows = useMemo(() => {
    const orders = data ?? []
    if (filter === 'all') return orders
    if (filter === 'to_approve') return orders.filter((o) => o.needs_approval)
    if (filter === 'to_collect') return orders.filter(needsCashCollection)
    if (filter === 'to_confirm') return orders.filter(needsConfirmation)
    if (filter === 'undelivered') return orders.filter((o) => !o.is_void && !isDelivered(o))
    if (filter === 'written_off') return orders.filter((o) => o.is_void)
    return orders.filter(isSettled)
  }, [data, filter])

  if (isLoading) return <div className="page-state">Loading orders…</div>
  if (error) return <div className="page-state error">Could not load orders.</div>

  const waiting = (data ?? []).filter((o) => needsCashCollection(o) || needsConfirmation(o)).length
  const unapproved = (data ?? []).filter((o) => o.needs_approval && !o.is_void).length

  return (
    <div className="page">
      <header className="page-head">
        <div>
          <h1>Orders</h1>
          <p className="muted">
            Every order customers have placed. Approve an order to send it to its sellers, follow
            the delivery, and confirm the money once it reaches the department.
          </p>
        </div>
        <div className="head-chips">
          {unapproved > 0 && (
            <span className="waiting-chip is-urgent">
              {unapproved} order{unapproved === 1 ? '' : 's'} waiting for approval
            </span>
          )}
          {waiting > 0 && (
            <span className="waiting-chip">
              {waiting} order{waiting === 1 ? '' : 's'} need money action
            </span>
          )}
        </div>
      </header>

      {sentForApproval && (
        <ApprovalNotice message={sentForApproval} onDismiss={() => setSentForApproval('')} />
      )}

      <div className="filter-row">
        {FILTERS.map((f) => (
          <button
            key={f.value}
            className={`chip${filter === f.value ? ' is-active' : ''}`}
            onClick={() => setFilter(f.value)}
          >
            {f.label}
          </button>
        ))}
      </div>

      <div className="card">
        <table className="table">
          <thead>
            <tr>
              <th>Order</th>
              <th>Customer</th>
              <th>Items</th>
              <th>Total</th>
              <th>Payment</th>
              <th>Delivery</th>
              <th aria-label="Actions"></th>
            </tr>
          </thead>
          <tbody>
            {rows.map((o) => (
              <tr key={o.id}>
                <td data-label="Order">
                  <strong>#{o.id}</strong>
                  {o.is_void && <span className="tag-void">Written off</span>}
                  {o.is_test && <span className="tag-test">Test</span>}
                  {o.fulfilment_method === 'pickup' && (
                    <span className="tag-pickup">Collecting</span>
                  )}
                  <div className="muted small">{formatDate(o.created_at)}</div>
                  {o.is_void && o.void_reason && (
                    <div className="muted small order-address" title={o.void_reason}>
                      {o.void_reason}
                    </div>
                  )}
                </td>
                <td data-label="Customer">
                  {o.customer_name || `#${o.customer}`}
                  <div className="muted small">{o.customer_phone}</div>
                  {o.address_detail && (
                    <div className="muted small order-address">
                      {o.address_detail.line}, {o.address_detail.pincode}
                    </div>
                  )}
                </td>
                <td data-label="Items">
                  {o.fulfilments.map((f) => (
                    <SellerLines key={f.id} fulfilment={f} />
                  ))}
                </td>
                <td data-label="Total">
                  <strong>₹{o.total}</strong>
                  {Number(o.delivery_charge) > 0 && (
                    <div className="muted small">incl. ₹{o.delivery_charge} delivery</div>
                  )}
                </td>
                <td data-label="Payment">
                  <div>{label(PAYMENT_LABELS, o.payment_mode)}</div>
                  <span className={`pill ${paymentPill(o.payment_status)}`}>
                    {label(PAYMENT_STATUS_LABELS, o.payment_status)}
                  </span>
                </td>
                <td data-label="Delivery">
                  {o.fulfilments.map((f) => (
                    <div key={f.id} className="delivery-line">
                      <span className={`pill ${deliveryPill(f.delivery_status)}`}>
                        {deliveryLabel(f.delivery_status)}
                      </span>
                      <span className="muted small">
                        {f.seller_name} · {f.method_display}
                      </span>
                      {f.method === 'pickup_office' &&
                        f.delivery_status === 'pending' &&
                        !o.is_void && (
                          <button
                            className="btn-link"
                            onClick={() =>
                              setFulfilmentStatus.mutate({
                                id: f.id,
                                status: 'ready_to_collect',
                              })
                            }
                            disabled={setFulfilmentStatus.isPending}
                            title="The produce is on the counter and the customer can come for it"
                          >
                            Ready to collect
                          </button>
                        )}
                      {f.is_collection &&
                        f.delivery_status === 'ready_to_collect' &&
                        !o.is_void && (
                          <button
                            className="btn-link"
                            onClick={() =>
                              setFulfilmentStatus.mutate({ id: f.id, status: 'delivered' })
                            }
                            disabled={setFulfilmentStatus.isPending}
                            title="The customer has taken it"
                          >
                            Handed over
                          </button>
                        )}
                      {f.delivery_status === 'delivered' && !o.is_void && (
                        <button
                          className="btn-link-danger"
                          onClick={() => setUndoing({ order: o, fulfilment: f })}
                          title="This was marked delivered but was not actually delivered"
                        >
                          Undo delivery
                        </button>
                      )}
                    </div>
                  ))}
                  {o.approved_by_name && (
                    <div className="muted small">approved by {o.approved_by_name}</div>
                  )}
                </td>
                <td className="row-actions">
                  {o.needs_approval && (
                    <button
                      className="btn btn-primary btn-sm"
                      onClick={() =>
                        confirm({
                          title: `Approve order #${o.id}?`,
                          body: (
                            <>
                              <p>
                                This sends the order to its sellers. They are notified straight
                                away and can start delivering.
                              </p>
                              <p>
                                Approving cannot be undone. Ring the seller first and check the
                                produce is really there. If the order is not genuine, use Void
                                instead.
                              </p>
                            </>
                          ),
                          confirmLabel: 'Approve order',
                          onConfirm: () => approve.mutate(o),
                        })
                      }
                      disabled={approve.isPending}
                      title="Send this order to its sellers so they can deliver it"
                    >
                      Approve order
                    </button>
                  )}
                  {needsCashCollection(o) && (
                    <button
                      className="btn btn-ghost btn-sm"
                      onClick={() =>
                        confirm({
                          title: `Record cash collected for order #${o.id}?`,
                          body: (
                            <p>
                              Only do this once the money is actually in hand. This is a money
                              record and the Reports page counts it.
                            </p>
                          ),
                          confirmLabel: 'Cash collected',
                          onConfirm: () => collectCash.mutate(o),
                        })
                      }
                      disabled={collectCash.isPending}
                      title="The deliverer has taken the cash from the customer"
                    >
                      Cash collected
                    </button>
                  )}
                  {needsConfirmation(o) && (
                    <button className="btn btn-primary btn-sm" onClick={() => setConfirming(o)}>
                      Confirm money
                    </button>
                  )}
                  {canBeVoided(o) && (
                    <button
                      className="btn btn-danger btn-sm"
                      onClick={() => setVoiding(o)}
                      title="Write this order off as not a real purchase"
                    >
                      Not a real order
                    </button>
                  )}
                </td>
              </tr>
            ))}
            {rows.length === 0 && (
              <tr>
                <td colSpan={7} className="empty">
                  {filter === 'all'
                    ? 'No orders yet. Orders appear here the moment a customer checks out.'
                    : 'No orders in this view.'}
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      {confirming && (
        <ConfirmPaymentModal
          order={confirming}
          onClose={() => setConfirming(null)}
          onDone={refresh}
        />
      )}
      {voiding && (
        <VoidOrderModal order={voiding} onClose={() => setVoiding(null)} onDone={settle} />
      )}
      {undoing && (
        <UndoDeliveryModal
          order={undoing.order}
          fulfilment={undoing.fulfilment}
          onClose={() => setUndoing(null)}
          onDone={settle}
        />
      )}
    </div>
  )
}

function SellerLines({ fulfilment }: { fulfilment: OrderFulfilment }) {
  return (
    <div className="seller-lines">
      <div className="muted small">{fulfilment.seller_name}</div>
      {fulfilment.items.map((it) => (
        <div key={it.id}>
          {it.qty} {it.unit_name} {it.item_name}
        </div>
      ))}
    </div>
  )
}

function ConfirmPaymentModal({
  order,
  onClose,
  onDone,
}: {
  order: ControllerOrder
  onClose: () => void
  onDone: () => void
}) {
  const [ref, setRef] = useState('')

  const mutation = useMutation({
    mutationFn: () =>
      api(`/api/orders/${order.id}/confirm_payment/`, {
        method: 'POST',
        body: { payment_ref: ref.trim() },
      }),
    onSuccess: () => {
      onDone()
      onClose()
    },
  })
  const errorMsg = mutation.error instanceof ApiError ? mutation.error.message : ''
  const isCash = order.payment_mode === 'cod_cash'

  return (
    <Modal title={`Confirm money for order #${order.id}`} onClose={onClose}>
      <p className="muted">
        {isCash
          ? `Confirm that ₹${order.total} in cash has been deposited at the department.`
          : `Confirm that ₹${order.total} has reached the department's UPI.`}{' '}
        This writes the sale into the ledger and adds the farmer's share to their payout. It cannot
        be undone.
      </p>
      <label className="field">
        <span>Reference (optional)</span>
        <input
          className="input"
          placeholder={isCash ? 'e.g. deposit slip number' : 'e.g. UPI transaction reference'}
          value={ref}
          onChange={(e) => setRef(e.target.value)}
          autoFocus
        />
      </label>
      {errorMsg && <div className="login-error">{errorMsg}</div>}
      <div className="modal-actions">
        <button className="btn btn-ghost" onClick={onClose}>
          Cancel
        </button>
        <button
          className="btn btn-primary"
          onClick={() => mutation.mutate()}
          disabled={mutation.isPending}
        >
          Confirm money received
        </button>
      </div>
    </Modal>
  )
}

/**
 * Writing an order off, behind a deliberate warning.
 *
 * This is the button for a prank, a duplicate, a scam, or a delivery that was
 * recorded but never happened. It keeps such orders out of the ledger and the
 * payout sheet, which is exactly why it must not be easy to press by accident
 * on a real customer's produce, and why only the Primary Controller can finish
 * it.
 */
function VoidOrderModal({
  order,
  onClose,
  onDone,
}: {
  order: ControllerOrder
  onClose: () => void
  onDone: (result: unknown) => void
}) {
  const [reason, setReason] = useState('')

  const mutation = useMutation({
    mutationFn: () =>
      api(`/api/orders/${order.id}/void/`, {
        method: 'POST',
        body: { reason: reason.trim() },
      }),
    onSuccess: (result) => {
      onDone(result)
      onClose()
    },
  })
  const errorMsg = mutation.error instanceof ApiError ? mutation.error.message : ''

  return (
    <Modal title={`Is order #${order.id} not a real purchase?`} onClose={onClose}>
      <p className="void-warning">
        Only do this for an order that should never have been placed: a prank, a duplicate,
        someone who has no intention of paying, or a delivery that was recorded but never
        happened.
      </p>

      <p className="muted">
        {order.customer_name || 'This customer'} ordered ₹{order.total}
        {order.customer_phone ? ` on ${order.customer_phone}` : ''}. Writing it off cancels the
        delivery, puts undelivered produce back on sale, and keeps the order out of the reports
        and the farmers' payout sheet. The order itself is kept on record with your name against
        it.
      </p>

      {moneyIsIn(order) && (
        <p className="void-warning">
          ₹{order.total} has already been recorded as paid on this order. Writing it off marks
          that money as refunded, which means the department owes it back to the customer. Hand it
          over separately. Nothing here moves money on its own.
        </p>
      )}

      <p className="muted">
        Only the Primary Controller can write an order off. If you are not them, this is sent to
        them and nothing changes until they allow it.
      </p>

      <label className="field">
        <span>Why is this not a real order?</span>
        <input
          className="input"
          placeholder="e.g. Customer says they never placed it"
          value={reason}
          onChange={(e) => setReason(e.target.value)}
          autoFocus
        />
      </label>

      {errorMsg && <div className="login-error">{errorMsg}</div>}

      <div className="modal-actions">
        <button className="btn btn-ghost" onClick={onClose}>
          Keep the order
        </button>
        <button
          className="btn btn-danger"
          onClick={() => mutation.mutate()}
          disabled={mutation.isPending || reason.trim().length === 0}
        >
          Yes, write it off
        </button>
      </div>
    </Modal>
  )
}

/**
 * Taking back a delivery that was marked done but never happened.
 *
 * Usually a communication gap: someone ticked the wrong row, or a phone call
 * about one order was recorded against another. The delivery goes back to
 * pending, so it is on the seller's list again as work still to do.
 */
function UndoDeliveryModal({
  order,
  fulfilment,
  onClose,
  onDone,
}: {
  order: ControllerOrder
  fulfilment: OrderFulfilment
  onClose: () => void
  onDone: (result: unknown) => void
}) {
  const [reason, setReason] = useState('')

  const mutation = useMutation({
    mutationFn: () =>
      api(`/api/orders/fulfilments/${fulfilment.id}/undo-delivery/`, {
        method: 'POST',
        body: { reason: reason.trim() },
      }),
    onSuccess: (result) => {
      onDone(result)
      onClose()
    },
  })
  const errorMsg = mutation.error instanceof ApiError ? mutation.error.message : ''

  return (
    <Modal title={`Undo the delivery on order #${order.id}?`} onClose={onClose}>
      <p className="muted">
        {fulfilment.seller_name}'s part of this order is marked delivered. Undoing that puts it
        back to pending, so it shows on their list again as still to deliver.
      </p>

      <p className="muted">
        Use this when it was never actually delivered. The produce count is left alone: it is
        still set aside for this order.
      </p>

      <p className="muted">
        Only the Primary Controller can undo a delivery. If you are not them, this is sent to them
        and nothing changes until they allow it.
      </p>

      <label className="field">
        <span>Why is this being undone?</span>
        <input
          className="input"
          placeholder="e.g. Marked delivered by mistake, customer did not receive it"
          value={reason}
          onChange={(e) => setReason(e.target.value)}
          autoFocus
        />
      </label>

      {errorMsg && <div className="login-error">{errorMsg}</div>}

      <div className="modal-actions">
        <button className="btn btn-ghost" onClick={onClose}>
          Leave it as delivered
        </button>
        <button
          className="btn btn-danger"
          onClick={() => mutation.mutate()}
          disabled={mutation.isPending || reason.trim().length === 0}
        >
          Undo the delivery
        </button>
      </div>
    </Modal>
  )
}
