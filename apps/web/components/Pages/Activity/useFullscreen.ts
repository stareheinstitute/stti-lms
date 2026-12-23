'use client'
import { useCallback, useSyncExternalStore } from 'react'

function subscribe(onChange: () => void) {
  document.addEventListener('fullscreenchange', onChange)
  return () => document.removeEventListener('fullscreenchange', onChange)
}

/**
 * The browser's own full screen for the whole page. `supported` is false where
 * the browser has none (iPhone Safari): show no button there.
 */
export function useFullscreen() {
  const supported = useSyncExternalStore(subscribe, () => !!document.fullscreenEnabled, () => false)
  const active = useSyncExternalStore(subscribe, () => !!document.fullscreenElement, () => false)
  const toggle = useCallback(() => {
    if (!document.fullscreenEnabled) return
    const request = document.fullscreenElement ? document.exitFullscreen() : document.documentElement.requestFullscreen()
    // Refused (no user gesture, policy): the page simply stays as it was.
    void request.catch(() => {})
  }, [])
  return { supported, active, toggle }
}
