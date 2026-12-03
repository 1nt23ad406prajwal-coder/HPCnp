import { useEffect, useState } from 'react'
import api from '../services/api'

export default function AuthImage({ filename, alt = 'Uploaded lab report', className = '' }) {
  const [src, setSrc] = useState(null)
  const [failed, setFailed] = useState(false)

  useEffect(() => {
    if (!filename) {
      setSrc(null)
      return
    }
    let active = true
    let objectUrl = null
    api
      .get(`/uploads/images/${encodeURIComponent(filename)}`, { responseType: 'blob' })
      .then((res) => {
        if (!active) return
        objectUrl = URL.createObjectURL(res.data)
        setSrc(objectUrl)
      })
      .catch(() => {
        if (active) setFailed(true)
      })
    return () => {
      active = false
      if (objectUrl) URL.revokeObjectURL(objectUrl)
    }
  }, [filename])

  if (!filename || failed) return null
  if (!src) return <div className="text-xs text-slate-400 py-2">Loading image preview...</div>

  return <img src={src} alt={alt} className={className} />
}
