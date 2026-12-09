const eventName = 'stillskilled-assessment-activity'
const channelName = 'stillskilled-assessment-activity'

export function announceAssessmentActivity(active = false) {
  window.dispatchEvent(new CustomEvent(eventName, { detail: active }))
  if (typeof BroadcastChannel !== 'undefined') {
    const channel = new BroadcastChannel(channelName)
    channel.postMessage(active)
    channel.close()
  }
}

export function watchAssessmentActivity(refresh: (active: boolean) => void) {
  const local = (event: Event) => refresh((event as CustomEvent<boolean>).detail === true)
  window.addEventListener(eventName, local)
  const channel = typeof BroadcastChannel !== 'undefined' ? new BroadcastChannel(channelName) : null
  if (channel) channel.onmessage = (event) => refresh(event.data === true)
  return () => {
    window.removeEventListener(eventName, local)
    channel?.close()
  }
}
