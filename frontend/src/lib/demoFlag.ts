/** `?demo=1` shows the judge's tools and stays on for this tab. Read once, when the app loads. */
export const DEMO = (() => {
  const asked = new URLSearchParams(window.location.search).get('demo')
  try {
    if (asked) window.sessionStorage.setItem('relay-demo', asked)
    return (asked ?? window.sessionStorage.getItem('relay-demo')) === '1'
  } catch {
    return asked === '1'
  }
})()

/** Where "Home" goes: back into the voice app if the lesson was opened from it. */
export function homePath(studentId: string) {
  try {
    if (window.sessionStorage.getItem('relay-app') === studentId) return `/app/${studentId}`
  } catch {
    /* storage can be blocked */
  }
  return `/student/${studentId}`
}
