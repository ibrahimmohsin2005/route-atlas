import {ArrowLeftRight, Search, X} from 'lucide-react'
import {useEffect, useId, useMemo, useRef, useState} from 'react'
import type {KeyboardEvent} from 'react'
import type {Airport} from './types'

export type AirportField = 'origin' | 'destination'

function searchText(value: string) {
  return value.normalize('NFD').replace(/\p{Diacritic}/gu, '').toLocaleLowerCase()
}

export function AirportSearch({options, field, current, onSelect}: {
  options: Airport[]; field: AirportField; current?: Airport; onSelect: (airport: Airport) => void
}) {
  const input = useRef<HTMLInputElement>(null)
  const listId = useId()
  const [query, setQuery] = useState('')
  const [active, setActive] = useState(-1)
  const searchIndex = useMemo(() => options.map(airport => ({
    airport, code: searchText(airport.code), city: searchText(airport.city),
    text: searchText(`${airport.code} ${airport.city} ${airport.name} ${airport.country}`),
  })), [options])
  const normalizedQuery = searchText(query.trim())
  const terms = normalizedQuery.split(/\s+/)
  const matches = searchIndex.filter(entry => terms.every(term => entry.text.includes(term)))
  if (normalizedQuery) {
    function rank({code, city}: (typeof matches)[number]) {
      if (code === normalizedQuery) return 0
      if (city === normalizedQuery) return 1
      if (code.startsWith(normalizedQuery)) return 2
      if (city.startsWith(normalizedQuery)) return 3
      return 4
    }
    matches.sort((a, b) => rank(a) - rank(b))
  }
  const results = matches.slice(0, 60).map(({airport}) => airport)

  useEffect(() => {
    if (!window.matchMedia('(pointer: coarse)').matches) input.current?.focus({preventScroll: true})
  }, [field])

  useEffect(() => {
    setQuery('')
    setActive(-1)
  }, [field])

  useEffect(() => {
    if (active < 0) return
    document.getElementById(`${listId}-${active}`)?.scrollIntoView({block: 'nearest'})
  }, [active, listId])

  function onInputKey(event: KeyboardEvent<HTMLInputElement>) {
    if (event.key === 'ArrowDown') {
      event.preventDefault()
      setActive(index => Math.min(index + 1, results.length - 1))
    }
    if (event.key === 'ArrowUp') {
      event.preventDefault()
      setActive(index => index > 0 ? index - 1 : results.length - 1)
    }
    if (event.key === 'Enter' && results.length) {
      event.preventDefault()
      onSelect(results[Math.max(active, 0)])
    }
  }

  return (
    <>
      <label className="airport-search">
        <Search size={17} aria-hidden />
        <input ref={input} type="search" value={query} placeholder="Search by city, code or name"
          aria-label={`Search ${field === 'origin' ? 'first' : 'second'} airport`}
          role="combobox" aria-expanded={true} aria-autocomplete="list" aria-controls={listId}
          aria-activedescendant={active >= 0 ? `${listId}-${active}` : undefined}
          onKeyDown={onInputKey} onChange={event => { setQuery(event.target.value); setActive(-1) }} />
      </label>
      <ul id={listId} className="airport-list" role="listbox" aria-label="Eligible airports">
        {results.map((airport, index) => (
          <li key={airport.id} id={`${listId}-${index}`} role="option" aria-selected={airport.id === current?.id}
            className={active === index ? 'active' : ''} onMouseDown={event => event.preventDefault()}
            onClick={() => onSelect(airport)}>
            <span className="airport-option-code">{airport.code}</span>
            <span><strong>{airport.city || airport.name}</strong><small>{airport.name} · {airport.country}</small></span>
            {airport.id === current?.id && <span className="airport-current">Selected</span>}
          </li>
        ))}
      </ul>
      {!matches.length && <p className="airport-empty" role="status">No eligible airports match your search.</p>}
    </>
  )
}

export default function AirportPicker({
  origin, destination, field, setField, options, onSelect, onClose,
}: {
  origin: Airport; destination: Airport; field: AirportField; setField: (field: AirportField) => void
  options: Airport[]; onSelect: (airport: Airport) => void; onClose: () => void
}) {
  return (
    <section className="airport-picker glass" role="dialog" aria-label="Choose airports" onKeyDown={event => {
      if (event.key === 'Escape') {
        event.stopPropagation()
        onClose()
      }
    }}>
      <div className="picker-heading">
        <h2>Choose airports</h2>
        <button className="icon-button" onClick={onClose} aria-label="Close airport picker"><X size={18} /></button>
      </div>
      <div className="airport-fields" aria-label="Airport to change">
        {(['origin', 'destination'] as const).map((side, index) => {
          const selected = side === 'origin' ? origin : destination
          return (
            <div className="airport-field-wrap" key={side}>
              {index === 1 && <ArrowLeftRight size={16} className="airport-fields-arrow" aria-hidden />}
              <button className="airport-field" aria-pressed={side === field} onClick={() => setField(side)}>
                <small>{side === 'origin' ? 'First airport' : 'Second airport'}</small>
                <strong>{selected.code}</strong>
                <span>{selected.city || selected.name}</span>
              </button>
            </div>
          )
        })}
      </div>
      <AirportSearch field={field} options={options} current={field === 'origin' ? origin : destination} onSelect={onSelect} />
      <p className="picker-note">Choose any two different airports. Use Predict to pick them on the globe.</p>
    </section>
  )
}
