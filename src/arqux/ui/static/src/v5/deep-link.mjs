/* Deep link parser — issue links are scope-qualified and cold-resolvable.
 * Accepted forms:
 *   #issue/<scope>/<issue_id>
 *   ?issue=<issue_id>&scope=<scope>
 */

export function parseIssueLink(hash = '', search = '') {
  const raw = String(hash || '').replace(/^#/, '');
  if (raw.startsWith('issue/')) {
    const [, scope, id] = raw.split('/');
    if (scope && id) {
      return {
        scope: decodeURIComponent(scope),
        id: decodeURIComponent(id),
      };
    }
  }
  const params = new URLSearchParams(String(search || ''));
  const id = params.get('issue');
  const scope = params.get('scope');
  if (id && scope) return { scope, id };
  return null;
}
