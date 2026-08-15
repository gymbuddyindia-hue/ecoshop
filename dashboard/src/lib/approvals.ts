/**
 * The Primary Controller's say-so, on the dashboard side.
 *
 * A few things cannot be taken back: writing an order off, undoing a delivery,
 * removing a farmer or a pincode, and changing what delivery costs. Any
 * controller may still press the button. If they are not the Primary
 * Controller, the server files a request instead of doing it and answers 202
 * with the request attached. The page's job is then to say so plainly, so
 * nobody walks away thinking the change went through.
 */

export type ApprovalAction =
  | 'order_void'
  | 'order_undo_delivery'
  | 'farmer_deactivate'
  | 'area_delete'
  | 'area_charges'
  | 'band_create'
  | 'band_update'
  | 'band_delete'

export type ApprovalStatus = 'pending' | 'approved' | 'rejected' | 'withdrawn'

export interface ApprovalRequest {
  id: number
  action: ApprovalAction
  action_display: string
  target_id: number | null
  target_label: string
  summary: string
  reason: string
  requested_by: number
  requested_by_name: string
  requested_at: string
  status: ApprovalStatus
  status_display: string
  decided_by: number | null
  decided_by_name: string
  decided_at: string | null
  decision_note: string
  apply_error: string
}

/** What a guarded endpoint answers with when it files a request instead. */
export interface MaybeFiled {
  detail?: string
  approval_request?: ApprovalRequest
}

/**
 * The sentence to show the controller, or null if the change simply happened.
 *
 * Written for the person at the desk: they pressed a button and need to know
 * whether anything moved.
 */
export function filedForApproval(result: unknown): string | null {
  if (!result || typeof result !== 'object') return null
  const body = result as MaybeFiled
  if (!body.approval_request) return null
  return (
    body.detail ??
    'Sent to the Primary Controller. Nothing has changed until they allow it.'
  )
}
