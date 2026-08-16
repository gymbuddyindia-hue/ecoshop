import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useConfirm } from '../components/Confirm'
import { api, ApiError, apiList } from '../lib/api'
import { useAuth } from '../lib/auth'
import type { CatalogueItem, Section, Unit } from '../lib/types'
import { Modal } from '../components/Modal'
import './table-page.css'
import './catalogue.css'
import { ApprovalNotice } from '../components/ApprovalNotice'
import { filedForApproval } from '../lib/approvals'

export function Catalogue() {
  const { user } = useAuth()
  const qc = useQueryClient()
  const [addingUnit, setAddingUnit] = useState(false)
  const [editingItem, setEditingItem] = useState<CatalogueItem | null>(null)
  const [sentForApproval, setSentForApproval] = useState('')
  const [problem, setProblem] = useState('')
  const [addingItem, setAddingItem] = useState(false)

  const sections = useQuery({ queryKey: ['sections'], queryFn: () => apiList<Section>('/api/catalogue/sections/') })
  const units = useQuery({ queryKey: ['units'], queryFn: () => apiList<Unit>('/api/catalogue/units/') })
  const items = useQuery({ queryKey: ['items'], queryFn: () => apiList<CatalogueItem>('/api/catalogue/items/') })

  const confirm = useConfirm()

  const refreshItems = () => qc.invalidateQueries({ queryKey: ['catalogue-items'] })

  /** Either it happened, or it went to the Primary Controller. */
  const settle = (result: unknown) => {
    setProblem('')
    setSentForApproval(filedForApproval(result) ?? '')
    refreshItems()
  }

  const removeItem = useMutation({
    mutationFn: (it: CatalogueItem) =>
      api(`/api/catalogue/items/${it.id}/`, { method: 'DELETE' }),
    onSuccess: settle,
    onError: (e) =>
      setProblem(e instanceof ApiError ? e.message : 'Could not remove that item.'),
  })
  const deleteUnit = useMutation({
    mutationFn: (u: Unit) => api(`/api/catalogue/units/${u.id}/`, { method: 'DELETE' }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['units'] }),
    onError: (err) => {
      const msg = err instanceof ApiError ? err.message : 'Could not delete unit.'
      window.alert(msg)
    },
  })

  if (sections.isLoading || units.isLoading || items.isLoading)
    return <div className="page-state">Loading catalogue…</div>

  return (
    <div className="page">
      <header className="page-head">
        <div>
          <h1>Catalogue</h1>
          <p className="muted">
            The master list of items farmers can sell, and the units they are measured in.
          </p>
        </div>
      </header>

      {sentForApproval && (
        <ApprovalNotice message={sentForApproval} onDismiss={() => setSentForApproval('')} />
      )}
      {problem && <div className="login-error">{problem}</div>}

      <div className="cat-grid">
        <section className="card cat-panel">
          <div className="cat-panel-head">
            <h2>Units</h2>
            <button className="btn btn-ghost btn-sm" onClick={() => setAddingUnit(true)}>
              + Add unit
            </button>
          </div>
          <table className="table">
            <thead>
              <tr>
                <th>Unit</th>
                <th aria-label="Actions"></th>
              </tr>
            </thead>
            <tbody>
              {(units.data ?? []).map((u) => (
                <tr key={u.id}>
                  <td data-label="Unit">
                    <strong>{u.name}</strong>
                  </td>
                  <td className="row-actions">
                    {user?.role === 'primary' && (
                      <button
                        className="btn btn-danger btn-sm"
                        onClick={() => {
                          confirm({
                            title: `Delete unit "${u.name}"?`,
                            body: <p>Listings already using it keep it. It stops being offered for new produce.</p>,
                            confirmLabel: 'Delete unit',
                            tone: 'danger',
                            onConfirm: () => deleteUnit.mutate(u),
                          })
                        }}
                      >
                        Delete
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          {user?.role !== 'primary' && (
            <p className="cat-note muted small">Only the Primary Controller can delete a unit.</p>
          )}
        </section>

        <section className="card cat-panel">
          <div className="cat-panel-head">
            <h2>Items</h2>
            <button className="btn btn-primary btn-sm" onClick={() => setAddingItem(true)}>
              + Add item
            </button>
          </div>
          <table className="table">
            <thead>
              <tr>
                <th>Item (English)</th>
                <th>Malayalam</th>
                <th>Section</th>
                <th>Unit</th>
                <th aria-label="Actions"></th>
              </tr>
            </thead>
            <tbody>
              {(items.data ?? []).map((it) => (
                <tr key={it.id}>
                  <td data-label="Item (English)">
                    <strong>{it.name_en}</strong>
                  </td>
                  <td className="ml" data-label="Malayalam">{it.name_ml}</td>
                  <td data-label="Section">{it.section_name}</td>
                  <td data-label="Unit">{unitName(units.data, it.default_unit)}</td>
                  <td className="row-actions">
                    <button className="btn btn-ghost btn-sm" onClick={() => setEditingItem(it)}>
                      Edit
                    </button>
                    <button
                      className="btn btn-danger btn-sm"
                      onClick={() =>
                        confirm({
                          title: `Remove "${it.name_en}" from the catalogue?`,
                          body: (
                            <>
                              <p>
                                Farmers will no longer be able to list it. If it has ever been
                                listed it is hidden rather than deleted, so past orders still say
                                what they were for.
                              </p>
                              <p>Only the Primary Controller can allow this.</p>
                            </>
                          ),
                          confirmLabel: 'Remove item',
                          tone: 'danger',
                          onConfirm: () => removeItem.mutate(it),
                        })
                      }
                      disabled={removeItem.isPending}
                    >
                      Remove
                    </button>
                  </td>
                </tr>
              ))}
              {(items.data ?? []).length === 0 && (
                <tr>
                  <td colSpan={5} className="empty">
                    No items yet.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </section>
      </div>

      {editingItem && (
        <EditItemModal
          item={editingItem}
          sections={sections.data ?? []}
          units={units.data ?? []}
          onClose={() => setEditingItem(null)}
          onDone={settle}
        />
      )}
      {addingUnit && (
        <AddUnitModal
          onClose={() => setAddingUnit(false)}
          onDone={() => qc.invalidateQueries({ queryKey: ['units'] })}
        />
      )}
      {addingItem && (
        <AddItemModal
          sections={sections.data ?? []}
          units={units.data ?? []}
          onClose={() => setAddingItem(false)}
          onDone={() => qc.invalidateQueries({ queryKey: ['items'] })}
        />
      )}
    </div>
  )
}

function unitName(units: Unit[] | undefined, id: number): string {
  return units?.find((u) => u.id === id)?.name ?? '-'
}

function AddUnitModal({ onClose, onDone }: { onClose: () => void; onDone: () => void }) {
  const [name, setName] = useState('')
  const mutation = useMutation({
    mutationFn: () => api('/api/catalogue/units/', { method: 'POST', body: { name } }),
    onSuccess: () => {
      onDone()
      onClose()
    },
  })
  const errorMsg = mutation.error instanceof ApiError ? mutation.error.message : ''

  return (
    <Modal title="Add unit" onClose={onClose}>
      <label className="field">
        <span>Unit name (for example Kg, Nos, Grams)</span>
        <input className="input" value={name} onChange={(e) => setName(e.target.value)} autoFocus />
      </label>
      {errorMsg && <div className="login-error">{errorMsg}</div>}
      <div className="modal-actions">
        <button className="btn btn-ghost" onClick={onClose}>
          Cancel
        </button>
        <button
          className="btn btn-primary"
          onClick={() => mutation.mutate()}
          disabled={mutation.isPending || !name.trim()}
        >
          Add unit
        </button>
      </div>
    </Modal>
  )
}

interface AddItemModalProps {
  sections: Section[]
  units: Unit[]
  onClose: () => void
  onDone: () => void
}

function AddItemModal({ sections, units, onClose, onDone }: AddItemModalProps) {
  const [nameEn, setNameEn] = useState('')
  const [nameMl, setNameMl] = useState('')
  const [section, setSection] = useState(sections[0]?.id ?? 0)
  const [unit, setUnit] = useState(units[0]?.id ?? 0)

  const mutation = useMutation({
    mutationFn: () =>
      api('/api/catalogue/items/', {
        method: 'POST',
        body: { name_en: nameEn, name_ml: nameMl, section, default_unit: unit },
      }),
    onSuccess: () => {
      onDone()
      onClose()
    },
  })
  const errorMsg = mutation.error instanceof ApiError ? mutation.error.message : ''

  return (
    <Modal title="Add catalogue item" onClose={onClose}>
      <label className="field">
        <span>Name (English)</span>
        <input className="input" value={nameEn} onChange={(e) => setNameEn(e.target.value)} autoFocus />
      </label>
      <label className="field">
        <span>Name (Malayalam)</span>
        <input className="input ml" value={nameMl} onChange={(e) => setNameMl(e.target.value)} />
      </label>
      <label className="field">
        <span>Section</span>
        <select className="input" value={section} onChange={(e) => setSection(Number(e.target.value))}>
          {sections.map((s) => (
            <option key={s.id} value={s.id}>
              {s.name_en}
            </option>
          ))}
        </select>
      </label>
      <label className="field">
        <span>Default unit</span>
        <select className="input" value={unit} onChange={(e) => setUnit(Number(e.target.value))}>
          {units.map((u) => (
            <option key={u.id} value={u.id}>
              {u.name}
            </option>
          ))}
        </select>
      </label>
      {errorMsg && <div className="login-error">{errorMsg}</div>}
      <div className="modal-actions">
        <button className="btn btn-ghost" onClick={onClose}>
          Cancel
        </button>
        <button
          className="btn btn-primary"
          onClick={() => mutation.mutate()}
          disabled={mutation.isPending || !nameEn.trim() || !section || !unit}
        >
          Add item
        </button>
      </div>
    </Modal>
  )
}


/**
 * Correcting a catalogue item.
 *
 * The catalogue is what every listing and every past order is named after, so a
 * rename rewrites what those sales appear to have been for. That is why it goes
 * through the Primary Controller rather than being a quiet edit.
 */
function EditItemModal({
  item,
  sections,
  units,
  onClose,
  onDone,
}: {
  item: CatalogueItem
  sections: Section[]
  units: Unit[]
  onClose: () => void
  onDone: (result: unknown) => void
}) {
  const [nameEn, setNameEn] = useState(item.name_en)
  const [nameMl, setNameMl] = useState(item.name_ml)
  const [section, setSection] = useState(String(item.section))
  const [unit, setUnit] = useState(String(item.default_unit))

  const save = useMutation({
    mutationFn: () =>
      api(`/api/catalogue/items/${item.id}/`, {
        method: 'PATCH',
        body: {
          name_en: nameEn.trim(),
          name_ml: nameMl.trim(),
          section: Number(section),
          default_unit: Number(unit),
        },
      }),
    onSuccess: (result) => {
      onDone(result)
      onClose()
    },
  })
  const errorMsg = save.error instanceof ApiError ? save.error.message : ''

  return (
    <Modal title={`Edit ${item.name_en}`} onClose={onClose}>
      <p className="muted">
        This name appears on every listing and on every past order of it. Renaming changes what
        those orders look like they were for.
      </p>

      <label className="field">
        <span>Item name (English)</span>
        <input
          className="input"
          value={nameEn}
          onChange={(e) => setNameEn(e.target.value)}
          autoFocus
        />
      </label>
      <label className="field">
        <span>Item name (Malayalam)</span>
        <input className="input" value={nameMl} onChange={(e) => setNameMl(e.target.value)} />
      </label>
      <label className="field">
        <span>Section</span>
        <select className="input" value={section} onChange={(e) => setSection(e.target.value)}>
          {sections.map((s) => (
            <option key={s.id} value={s.id}>
              {s.name_en}
            </option>
          ))}
        </select>
      </label>
      <label className="field">
        <span>Unit it is sold in</span>
        <select className="input" value={unit} onChange={(e) => setUnit(e.target.value)}>
          {units.map((u) => (
            <option key={u.id} value={u.id}>
              {u.name}
            </option>
          ))}
        </select>
      </label>

      <p className="muted">
        Only the Primary Controller can change a catalogue item. If you are not them, this is sent
        to them and nothing changes until they allow it.
      </p>

      {errorMsg && <div className="login-error">{errorMsg}</div>}
      <div className="modal-actions">
        <button className="btn btn-ghost" onClick={onClose}>
          Cancel
        </button>
        <button
          className="btn btn-primary"
          onClick={() => save.mutate()}
          disabled={save.isPending || !nameEn.trim()}
        >
          Save changes
        </button>
      </div>
    </Modal>
  )
}
