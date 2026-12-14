"""Read-only, operator-triggered GitHub metadata. No redirects or proxy."""
import json
import urllib.request
import urllib.error
from .projects import NoRedirect, REPO


def fetch_repository(repo, token=''):
    if not REPO.fullmatch(repo) or any(p in ('.','..') for p in repo.split('/')):
        raise ValueError('Invalid repository')
    headers={'Accept':'application/vnd.github+json','User-Agent':'OpenDevOps-AI/0.4','X-GitHub-Api-Version':'2022-11-28'}
    if token: headers['Authorization']='Bearer '+token
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    def fetch(suffix):
        req=urllib.request.Request('https://api.github.com/repos/'+repo+suffix,headers=headers)
        with opener.open(req,timeout=5) as response:
            data=response.read(1024*1024+1)
            if len(data)>1024*1024: raise RuntimeError('GitHub response exceeded size limit')
            return json.loads(data)
    try:
        meta=fetch('')
        commits=fetch('/commits?per_page=3')
        pulls=fetch('/pulls?state=open&per_page=5')
        return {'repository':repo,'default_branch':meta.get('default_branch'),'stars':meta.get('stargazers_count'),
                'commits':[{'sha':x.get('sha','')[:12],'date':x.get('commit',{}).get('committer',{}).get('date')} for x in commits[:3]],
                'pulls':[{'number':x.get('number'),'title':str(x.get('title',''))[:200]} for x in pulls[:5]]}
    except (OSError, ValueError, TypeError, KeyError, AttributeError) as exc:
        raise RuntimeError('GitHub request failed; verify access, network or rate limit') from exc
