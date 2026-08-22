import { useEffect, useState } from 'react'
import { token } from '../lib/api'

/**
 * An <img> for an endpoint that needs the bearer token. A plain src attribute
 * cannot carry an Authorization header, so fetch the bytes and hand the tag an
 * object URL instead — revoked on unmount so blobs do not pile up.
 */
export default function AuthImage({
  src,
  alt,
  className,
  style,
  onClick,
}: {
  src: string
  alt: string
  className?: string
  style?: React.CSSProperties
  onClick?: () => void
}) {
  const [url, setUrl] = useState<string | null>(null)
  const [failed, setFailed] = useState(false)

  useEffect(() => {
    let objectUrl: string | null = null
    let cancelled = false

    fetch(src, { headers: { Authorization: `Bearer ${token.get() ?? ''}` } })
      .then((response) => {
        if (!response.ok) throw new Error(String(response.status))
        return response.blob()
      })
      .then((blob) => {
        if (cancelled) return
        objectUrl = URL.createObjectURL(blob)
        setUrl(objectUrl)
      })
      .catch(() => !cancelled && setFailed(true))

    return () => {
      cancelled = true
      if (objectUrl) URL.revokeObjectURL(objectUrl)
    }
  }, [src])

  if (failed)
    return (
      <div className={className} style={{ ...style, display: 'grid', placeItems: 'center' }}>
        <span className="muted small">Image unavailable</span>
      </div>
    )
  if (!url) return <div className={className} style={{ ...style, background: 'var(--bg)' }} />
  return (
    <img
      src={url}
      alt={alt}
      className={className}
      style={style}
      onClick={onClick}
      // Bytes can arrive fine and still not decode (a truncated upload). Fall
      // back to the same placeholder rather than a broken-image icon.
      onError={() => setFailed(true)}
    />
  )
}
