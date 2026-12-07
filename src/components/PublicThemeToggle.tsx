import { useEffect, useState } from 'react'
import { Moon, Sun } from 'lucide-react'

const publicThemeKey = 'skillexpiry.public.theme'

function initialTheme() {
  try { return localStorage.getItem(publicThemeKey) === 'dark' ? 'dark' : 'light' }
  catch { return 'light' }
}

export function PublicThemeToggle() {
  const [theme, setTheme] = useState(initialTheme)
  useEffect(() => { document.documentElement.dataset.theme = theme }, [theme])
  const dark = theme === 'dark'

  function toggle() {
    const next = dark ? 'light' : 'dark'
    setTheme(next)
    try { localStorage.setItem(publicThemeKey, next) }
    catch { /* The public theme still works when browser storage is blocked. */ }
  }

  return <div className="theme-control"><button type="button" className="icon-button" aria-label={'Switch to ' + (dark ? 'light' : 'dark') + ' theme'} onClick={toggle}>{dark ? <Sun /> : <Moon />}</button></div>
}
