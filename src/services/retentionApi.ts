function skillPath(track: number | string) {
  return 'me/skills/' + encodeURIComponent(track) + '/retention/'
}

export const retentionPath = {
  summary: 'me/retention/summary/',
  portfolio: (ids: number[]) => ids.length ? 'me/retention/?page_size=100&ids=' + ids.join(',') : null,
  detail: skillPath,
  history: (track: number | string, page: number) => skillPath(track) + 'history/?page=' + page,
  forecast: (track: number | string) => skillPath(track) + 'forecast/',
}
