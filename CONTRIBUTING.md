# Contributing

We welcome focused improvements that help independent developers operate Linux servers safely. Open an issue for larger changes; include the problem, expected behavior, Linux distribution, and a sanitized reproduction. Avoid proprietary project files, customer details, logs with secrets and production IPs.

1. Fork and create a focused branch.
2. Run `python3 -m unittest discover -s tests -v` and `node --check opendevops/static/app.js` if available.
3. Add a regression test for behavioral changes and update the English/Brazilian Portuguese docs as needed.
4. Open a pull request describing actual test results, security impact and limitations. Do not fabricate adoption or performance evidence.

Prefer read-only integrations, small dependencies, least privilege and human confirmation. No automatic shell execution from model output. Contributions are under the project's MIT license. Be respectful and constructive.
