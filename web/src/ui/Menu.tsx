import { useEffect, useRef, type ReactNode } from 'react'

/** Discreet list of secondary actions, closed by a choice, Escape or a click elsewhere. */
export function Menu({ label, children }: { label: string; children: ReactNode }) {
  const menu = useRef<HTMLDetailsElement>(null)
  useEffect(() => {
    const close = (e: PointerEvent) => { if (!menu.current?.contains(e.target as Node)) menu.current?.removeAttribute('open') }
    document.addEventListener('pointerdown', close)
    return () => document.removeEventListener('pointerdown', close)
  }, [])
  const close = () => {
    menu.current?.removeAttribute('open')
    menu.current?.querySelector('summary')?.focus()
  }
  return (
    <details
      className="menu"
      ref={menu}
      onKeyDown={e => { if (e.key === 'Escape' && menu.current?.open) { e.stopPropagation(); close() } }}
      onBlur={e => { if (e.relatedTarget && !menu.current?.contains(e.relatedTarget)) menu.current?.removeAttribute('open') }}
    >
      <summary aria-label={label}>Plus</summary>
      <div className="menu-items" onClickCapture={() => close()}>{children}</div>
    </details>
  )
}
