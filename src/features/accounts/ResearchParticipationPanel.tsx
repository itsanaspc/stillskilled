import { useState } from 'react'
import { FormError, Panel } from '../../components/UI'
import { useWorkspaceQuery } from '../../hooks/useWorkspaceQuery'
import { mutate } from '../../services/apiClient'
import { dateTimeLabel } from '../workspace/display'
import { ConfirmAction, QueryView, useWorkspaceMutation } from '../workspace/WorkspaceUI'

interface Consent {
  participating: boolean
  policy_version: string
  recorded_at: string | null
  recorded_policy_version: string | null
}

const route = 'me/research-consent/'

export function ResearchParticipationPanel() {
  const query = useWorkspaceQuery<Consent>(route)
  const action = useWorkspaceMutation()
  const [confirmed, setConfirmed] = useState(false)
  const [withdrawing, setWithdrawing] = useState(false)
  const [notice, setNotice] = useState('')
  const consent = query.data

  function update(participating: boolean) {
    return mutate<Consent>(route, 'PATCH', { participating, policy_version: consent?.policy_version })
  }

  function saved(participating: boolean) {
    setNotice(participating ? 'Research participation enabled.' : 'Research participation withdrawn.')
    setConfirmed(false)
    setWithdrawing(false)
    query.reload()
  }

  return <Panel title="Research participation" description="Optional. Your assessments, retention estimates and practice features work either way.">
    <p>If you opt in, authorized research operators can use pseudonymized assessment scores, timing, question overlap and recorded practice to study future skill performance. Pseudonymized records can still be linked across your research records.</p>
    <p>Exports omit your name, email and written answers. You can withdraw at any time. Future exports will exclude your data, and operators must delete or replace older copies.</p>
    {notice && <p role="status" className="success-note">{notice}</p>}
    <QueryView query={query} label="Loading research preferences…">
      {consent && <>
        <p><strong>{consent.participating ? 'Participating' : 'Not participating'}</strong> · Policy {consent.policy_version}
          {consent.recorded_at && <> · Last updated {dateTimeLabel(consent.recorded_at)}</>}</p>
        {consent.participating ? <button className="button secondary" onClick={() => setWithdrawing(true)}>Withdraw research consent</button>
          : <div className="form-stack">
            <label className="switch-row"><span>I agree to the research use described above.</span>
              <input type="checkbox" checked={confirmed} onChange={(event) => setConfirmed(event.target.checked)} /></label>
            <FormError error={action.error} />
            <button className="button primary" disabled={!confirmed || action.pending}
              onClick={() => void action.run(() => update(true), () => saved(true))}>Opt in to research</button>
          </div>}
      </>}
    </QueryView>
    {withdrawing && <ConfirmAction title="Withdraw research consent?" action="Withdraw consent" execute={() => update(false)}
      onClose={() => setWithdrawing(false)} onSuccess={() => saved(false)}>
      Your normal workspace features will remain available. Future research exports will exclude your data.
    </ConfirmAction>}
  </Panel>
}
