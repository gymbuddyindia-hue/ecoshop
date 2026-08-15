import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from 'react'
import { Modal } from './Modal'

/**
 * "Are you sure?" for the actions that cannot simply be clicked again.
 *
 * The dashboard has buttons that release an order to a farmer, write money into
 * the ledger, reset somebody's password or take a pincode out of service. Those
 * sit in table rows next to harmless ones, and a mis-tap on a phone is easy.
 * Each of them now asks first.
 *
 * Three deliberate choices, all of them about not making the dialog itself the
 * hazard:
 *
 * - **Cancel takes the focus, not confirm.** Someone who mis-taps and then hits
 *   Enter or Space out of habit lands on Cancel. Focusing the confirm button
 *   would turn one stray tap into two.
 * - **Escape and the backdrop cancel.** The safe way out is the easy one.
 * - **The confirm button says what it does**, "Approve order", not "OK", so it
 *   can be read at a glance without the title.
 *
 * Deliberately NOT used for reversible things (turning a band off, marking a
 * test account) or for anything already behind a form. A prompt on every click
 * teaches people to dismiss prompts without reading them, which costs more than
 * it saves.
 */
export interface ConfirmOptions {
  title: string
  /** What will happen, and anything that cannot be undone. */
  body?: ReactNode
  /** The action itself, in the user's words: "Void order", not "OK". */
  confirmLabel: string
  cancelLabel?: string
  /** 'danger' for anything destructive or irreversible. */
  tone?: 'danger' | 'primary'
  onConfirm: () => void
}

type ConfirmFn = (options: ConfirmOptions) => void

const ConfirmContext = createContext<ConfirmFn | null>(null)

export function ConfirmProvider({ children }: { children: ReactNode }) {
  const [pending, setPending] = useState<ConfirmOptions | null>(null)
  const cancelRef = useRef<HTMLButtonElement | null>(null)

  const confirm = useCallback<ConfirmFn>((options) => setPending(options), [])
  const close = useCallback(() => setPending(null), [])

  // Escape always cancels. Bound while a dialog is open and removed after, so
  // no listener outlives the dialog it belongs to.
  useEffect(() => {
    if (!pending) return
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') close()
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [pending, close])

  // Focus lands on Cancel so a stray Enter cannot complete the action.
  useEffect(() => {
    if (pending) cancelRef.current?.focus()
  }, [pending])

  const value = useMemo(() => confirm, [confirm])

  return (
    <ConfirmContext.Provider value={value}>
      {children}
      {pending && (
        <Modal title={pending.title} onClose={close}>
          {pending.body && <div className="confirm-body">{pending.body}</div>}
          <div className="modal-actions">
            <button ref={cancelRef} className="btn btn-ghost" onClick={close}>
              {pending.cancelLabel ?? 'Cancel'}
            </button>
            <button
              className={`btn ${pending.tone === 'danger' ? 'btn-danger' : 'btn-primary'}`}
              onClick={() => {
                // Close first so a slow request cannot be confirmed twice by an
                // impatient second tap on a dialog still on screen.
                close()
                pending.onConfirm()
              }}
            >
              {pending.confirmLabel}
            </button>
          </div>
        </Modal>
      )}
    </ConfirmContext.Provider>
  )
}

export function useConfirm(): ConfirmFn {
  const ctx = useContext(ConfirmContext)
  if (!ctx) throw new Error('useConfirm must be used inside <ConfirmProvider>')
  return ctx
}
