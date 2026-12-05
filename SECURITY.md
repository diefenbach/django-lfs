# Security policy

## Supported versions

Only the newest minor release of django-lfs gets security fixes. Fixes are published on
[PyPI](https://pypi.org/project/django-lfs/) as a new patch or minor release; they are not backported to older
minor releases. To stay protected, keep django-lfs on the latest release.

## Reporting a vulnerability

Please report vulnerabilities privately through GitHub's
[Report a vulnerability](https://github.com/diefenbach/django-lfs/security/advisories/new) button on the
Security tab. Do not open a public issue or pull request for a vulnerability.

If you have no GitHub account, write to [lfs@iqpp.de](mailto:lfs@iqpp.de) instead, with the information listed below.

Please include:

- the affected version of django-lfs,
- the steps to reproduce the problem,
- the impact: what an attacker can do and which permissions they need.

## What happens next

- You get an acknowledgement and a first assessment within a few working days.
- If the report is confirmed, we prepare a fix and publish a
  [GitHub security advisory](https://github.com/diefenbach/django-lfs/security/advisories). The advisory credits
  you if you want to be named.
- The release that contains the fix is named in [HISTORY.txt](HISTORY.txt).

## Scope

This policy covers django-lfs itself, including the bundled default theme (`lfs.theme`).

- Vulnerabilities in add-ons such as lfs-paypal or lfs-stripe are reported in the repository of that add-on.
- Vulnerabilities in Django or other dependencies are reported to the project concerned.
