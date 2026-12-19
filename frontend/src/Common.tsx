import { useEffect, useRef, type ReactNode, type ComponentProps } from 'react'
import {
  AlertCircle,
  Check,
  CheckCircle2,
  CircleDashed,
  CircleMinus,
  FileText,
  LoaderCircle,
  X,
} from 'lucide-react'
import { statusLabel, type Status } from './domain'

export function IconButton({
  label,
  children,
  className = '',
  ...props
}: ComponentProps<'button'> & { label: string }) {
  return (
    <button type="button" className={'icon-button ' + className} aria-label={label} title={label} {...props}>
      {children}
    </button>
  )
}

export function Modal({
  title,
  subtitle,
  children,
  close,
  busy,
  error,
  wide = false,
}: {
  title: string
  subtitle?: string
  children: ReactNode
  close: () => void
  busy: string
  error: string
  wide?: boolean
}) {
  const dialog = useRef<HTMLDialogElement>(null)
  const errorBox = useRef<HTMLDivElement>(null)
  useEffect(() => {
    const el = dialog.current!
    el.showModal()
    return () => el.close()
  }, [])
  useEffect(() => {
    if (error) errorBox.current?.scrollIntoView({ block: 'nearest' })
  }, [error])
  return (
    <dialog
      className={wide ? 'wide' : ''}
      ref={dialog}
      aria-labelledby="dialog-title"
      onCancel={(e) => {
        e.preventDefault()
        if (!busy) close()
      }}
      onClick={(e) => {
        if (!busy && e.target === dialog.current) close()
      }}
    >
      <div className="dialog-body">
        <header className="dialog-heading">
          <div>
            <h2 id="dialog-title">{title}</h2>
            {subtitle && <p>{subtitle}</p>}
          </div>
          <IconButton label="Close dialog" onClick={close} disabled={!!busy}>
            <X />
          </IconButton>
        </header>
        {error && (
          <div role="alert" className="alert error" ref={errorBox}>
            <AlertCircle />
            {error}
          </div>
        )}
        <fieldset className="dialog-fields" disabled={!!busy}>
          {children}
        </fieldset>
        {busy && (
          <div className="modal-busy" role="status">
            <LoaderCircle className="spin" />
            {busy}
          </div>
        )}
      </div>
    </dialog>
  )
}
export type DialogProps = { close: () => void; busy: string; error: string }
export function StatusMark({ status, full = false }: { status: Status; full?: boolean }) {
  const Mark = { mismatch: AlertCircle, match: CheckCircle2, review: CircleDashed, excluded: CircleMinus }[
    status
  ]
  return (
    <span className={'row-status ' + status + (full ? ' full' : '')} title={statusLabel[status]}>
      <Mark aria-hidden="true" />
      <span className={full ? '' : 'sr-only'}>{statusLabel[status]}</span>
    </span>
  )
}
export function FileBadge({ name }: { name: string }) {
  const ext = name.split('.').pop()?.toUpperCase()
  return (
    <span className={'file-badge ' + (ext === 'PDF' ? 'pdf' : '')} aria-hidden="true">
      <FileText />
      <b>{ext?.slice(0, 4)}</b>
    </span>
  )
}
export function Tick({ active }: { active: boolean }) {
  return <span className={'tick ' + (active ? 'checked' : '')}>{active && <Check size={13} />}</span>
}
