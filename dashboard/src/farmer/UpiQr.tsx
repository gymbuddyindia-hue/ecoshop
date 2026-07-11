import { useEffect, useState } from 'react'
import QRCode from 'qrcode'
import type { DepartmentUpi } from '../lib/types'

/** Standard UPI deep link. The payee is ALWAYS the department (all money goes to
 *  the department first; the farmer's share is settled from the ledger). */
function upiUri(upi: DepartmentUpi, amount: string, orderId: number): string {
  const name = upi.payee_name || 'Eco-Shop Makkaraparamba'
  const p = new URLSearchParams({
    pa: upi.vpa,
    pn: name,
    am: amount,
    cu: 'INR',
    tn: `Eco-Shop order #${orderId}`,
  })
  return `upi://pay?${p.toString()}`
}

export function UpiQr({
  upi,
  amount,
  orderId,
  onClose,
}: {
  upi: DepartmentUpi
  amount: string
  orderId: number
  onClose: () => void
}) {
  const [dataUrl, setDataUrl] = useState('')

  useEffect(() => {
    QRCode.toDataURL(upiUri(upi, amount, orderId), { width: 320, margin: 1 })
      .then(setDataUrl)
      .catch(() => setDataUrl(''))
  }, [upi, amount, orderId])

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal-sheet" onClick={(e) => e.stopPropagation()}>
        <h3 style={{ textAlign: 'center' }}>Department UPI · ₹{amount}</h3>
        {dataUrl ? (
          <img src={dataUrl} alt="UPI QR" style={{ width: 240, height: 240, margin: '0.5rem auto', display: 'block' }} />
        ) : (
          <p className="empty-state">Generating QR…</p>
        )}
        <p style={{ textAlign: 'center', fontWeight: 600 }}>{upi.vpa}</p>
        <p className="muted" style={{ textAlign: 'center', fontSize: 'var(--text-sm)' }}>
          Ask the customer to scan and pay ₹{amount} for order #{orderId}. The money goes to the
          department; your share is settled by the office.
        </p>
        <button className="btn btn-primary" style={{ width: '100%', justifyContent: 'center' }} onClick={onClose}>
          Done
        </button>
      </div>
    </div>
  )
}
