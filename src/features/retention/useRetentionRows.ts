import { useWorkspaceQuery } from '../../hooks/useWorkspaceQuery'
import { retentionPath } from '../../services/retentionApi'
import type { RetentionEstimate } from '../../types/retention'
import type { Page } from '../../types/workspace'

export function useRetentionRows(ids: number[]) {
  const query = useWorkspaceQuery<Page<RetentionEstimate>>(retentionPath.portfolio(ids))
  return { ...query, byTrack: new Map(query.data?.results.map((row) => [row.user_skill, row])) }
}
