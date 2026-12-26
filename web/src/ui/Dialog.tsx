import { useEffect, useId, useRef, type ReactNode } from 'react'

/** Native modal dialog: focus stays inside and Escape closes it. */
export function Dialog({ title, onClose, children }: { title: string; onClose: () => void; children: ReactNode }) {
  const dialog = useRef<HTMLDialogElement>(null)
  const id = useId()
  useEffect(() => {
    const element = dialog.current
    const previous = document.activeElement as HTMLElement | null
    if (element && !element.open) element.showModal()
    return () => { element?.close(); previous?.focus?.() }
  }, [])
  return (
    <dialog className="dialog" ref={dialog} aria-labelledby={id} onCancel={e => { e.preventDefault(); onClose() }} onClick={e => { if (e.target === dialog.current) onClose() }}>
      <div className="dialog-body">
        <header>
          <h2 id={id}>{title}</h2>
          <button className="icon-button" onClick={onClose} aria-label="Fermer">×</button>
        </header>
        {children}
      </div>
    </dialog>
  )
}
