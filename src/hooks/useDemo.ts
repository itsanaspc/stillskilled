import { useContext, useState } from 'react'
import { DemoContext } from '../context/DemoContext'
import type { DemoAction } from '../services/demoService'

export function useDemo() {
  const context = useContext(DemoContext)
  if (!context) throw new Error('DemoProvider is required.')
  return context
}

export function useDemoAction() {
  const { execute } = useDemo()
  const [error, setError] = useState('')
  const [pending, setPending] = useState(false)

  async function run(action: DemoAction) {
    setPending(true)
    setError('')
    try {
      return await execute(action)
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : 'The demo workspace could not be updated.')
      return undefined
    } finally {
      setPending(false)
    }
  }

  return { run, error, pending }
}
