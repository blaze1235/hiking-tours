import { useCallback, useEffect, useState } from 'react'
import { api } from '../lib/api'
import { LANGUAGE_LABEL, LANGUAGES, SEGMENT_LABEL } from '../lib/format'
import type { BroadcastPreview, BroadcastResult, Segment } from '../lib/types'
import Modal from './Modal'

const SEGMENTS: Segment[] = ['all', 'past_clients', 'never_booked']

interface Props {
  tourId: number
  tourName: string
  onClose: () => void
}

/**
 * Announcing is always two steps: pick a segment and see a preview, then click
 * Send. Nothing goes out to clients without that second click.
 */
export default function AnnounceDialog({ tourId, tourName, onClose }: Props) {
  const [segment, setSegment] = useState<Segment>('all')
  const [previewLang, setPreviewLang] = useState<string>('en')
  const [preview, setPreview] = useState<BroadcastPreview | null>(null)
  const [result, setResult] = useState<BroadcastResult | null>(null)
  const [error, setError] = useState('')
  const [sending, setSending] = useState(false)

  const loadPreview = useCallback(async () => {
    setError('')
    setPreview(null)
    try {
      setPreview(
        await api.post<BroadcastPreview>(`/api/tours/${tourId}/announce/preview`, { segment }),
      )
    } catch (err) {
      setError((err as Error).message)
    }
  }, [segment, tourId])

  useEffect(() => {
    if (!result) void loadPreview()
  }, [loadPreview, result])

  async function send() {
    setSending(true)
    setError('')
    try {
      setResult(await api.post<BroadcastResult>(`/api/tours/${tourId}/announce`, { segment }))
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setSending(false)
    }
  }

  return (
    <Modal title={`Announce “${tourName}”`} onClose={onClose} wide>
      {error && <div className="error">{error}</div>}

      {result ? (
        <>
          <div className="notice">
            Sent to {result.delivered} of {result.recipients} clients
            {result.blocked > 0 && ` — ${result.blocked} have blocked the bot`}
            {result.failed > result.blocked &&
              ` — ${result.failed - result.blocked} other failure(s)`}
            .
          </div>
          <button className="primary" onClick={onClose}>
            Done
          </button>
        </>
      ) : (
        <>
          <div className="field">
            <label htmlFor="announce-segment">Send to</label>
            <select
              id="announce-segment"
              value={segment}
              onChange={(e) => setSegment(e.target.value as Segment)}
            >
              {SEGMENTS.map((value) => (
                <option key={value} value={value}>
                  {SEGMENT_LABEL[value]}
                </option>
              ))}
            </select>
          </div>

          <div className="field">
            <label htmlFor="preview-lang">
              Preview
              {preview?.variants && ' — each client gets this in their own language'}
            </label>
            {preview?.variants && (
              <select
                id="preview-lang"
                style={{ width: 180, marginBottom: 8 }}
                value={previewLang}
                onChange={(e) => setPreviewLang(e.target.value)}
              >
                {LANGUAGES.map((value) => (
                  <option key={value} value={value}>
                    {LANGUAGE_LABEL[value]}
                  </option>
                ))}
              </select>
            )}
            <div className="preview">
              {preview
                ? ((preview.variants?.[previewLang] ?? preview.message).replace(/<[^>]+>/g, ''))
                : 'Loading preview…'}
            </div>
            {preview?.by_language && (
              <p className="muted small" style={{ margin: '6px 0 0' }}>
                {LANGUAGES.map((l) => `${LANGUAGE_LABEL[l]} ${preview.by_language[l] ?? 0}`).join(
                  ' · ',
                )}
                {preview.blocked > 0 && ` · ${preview.blocked} blocked the bot`}
              </p>
            )}
          </div>

          <div className="row">
            <button className="primary" onClick={send} disabled={!preview || sending}>
              {sending
                ? 'Sending…'
                : `Send to ${preview?.recipients ?? 0} client${preview?.recipients === 1 ? '' : 's'}`}
            </button>
            <button onClick={onClose}>Skip for now</button>
          </div>
        </>
      )}
    </Modal>
  )
}
