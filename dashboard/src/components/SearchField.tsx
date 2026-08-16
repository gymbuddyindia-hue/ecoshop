import './search-field.css'

/**
 * One search box, used everywhere anything is listed.
 *
 * It filters as the letters are typed. Nothing is submitted and there is no
 * Enter to press: on a phone that would mean opening the keyboard, typing,
 * finding the Go key, and only then seeing whether the thing is there. Showing
 * the answer while they type means somebody looking for tomatoes can stop as
 * soon as they see them.
 *
 * The count is shown while a search is running so an empty result reads as
 * "none of the 40 match" rather than as a page that failed to load.
 */
export function SearchField({
  value,
  onChange,
  placeholder,
  label,
  showing,
  total,
}: {
  value: string
  onChange: (next: string) => void
  placeholder: string
  /** For screen readers, and for anyone whose placeholder has scrolled away. */
  label: string
  /** How many rows match now, and how many there are altogether. */
  showing?: number
  total?: number
}) {
  const searching = value.trim().length > 0

  return (
    <div className="search-field">
      <span className="search-field-icon" aria-hidden>
        🔍
      </span>
      <input
        className="input"
        type="search"
        inputMode="search"
        placeholder={placeholder}
        aria-label={label}
        value={value}
        onChange={(e) => onChange(e.target.value)}
      />
      {searching && showing !== undefined && total !== undefined && (
        <span className="search-field-count muted" role="status">
          {showing} of {total}
        </span>
      )}
      {searching && (
        <button
          type="button"
          className="search-field-clear"
          onClick={() => onChange('')}
          aria-label="Clear the search"
        >
          ✕
        </button>
      )}
    </div>
  )
}

/**
 * Whether a row matches what has been typed.
 *
 * Every word has to appear somewhere in the row, in any order and in any field,
 * so "ravi tomato" finds Ravi's tomatoes without anyone having to know which
 * column holds which. Blank and null parts are skipped rather than matched, or
 * an empty field would quietly match everything.
 */
export function matchesSearch(parts: (string | null | undefined)[], query: string): boolean {
  const words = query.trim().toLowerCase().split(/\s+/).filter(Boolean)
  if (words.length === 0) return true
  const haystack = parts.filter(Boolean).join(' ').toLowerCase()
  return words.every((word) => haystack.includes(word))
}
