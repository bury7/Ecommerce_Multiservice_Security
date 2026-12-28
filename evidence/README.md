# Evidence

Everything the penetration test produced, for both versions of the shop:

- [`vuln/`](vuln): the first test, against `main-vuln`
- [`fix/`](fix): the same tests repeated against `main`

Screenshots with the same number show the same step. The README pairs the most important ones
in [Before and after](../README.md#before-and-after).

| Tool | What it checks | `main-vuln` | `main` |
|---|---|---|---|
| OWASP ZAP, baseline | Running site, passive | [report](vuln/zap-baseline.html) | [report](fix/zap-baseline.html) |
| OWASP ZAP, full | Running site, active attacks | [report](vuln/zap-full.html) | [report](fix/zap-full.html) |
| Nuclei | Known misconfigurations | [output](vuln/nuclei.txt) | [output](fix/nuclei.txt) |
| Bandit | Python code | [output](vuln/bandit.txt) | [output](fix/bandit.txt) |
| Semgrep | Code and configuration | [output](vuln/semgrep.txt) | [output](fix/semgrep.txt) |
| pip-audit | Python packages | [output](vuln/pip-audit.md) | [output](fix/pip-audit.md) |
| Trivy | Docker image | [output](vuln/trivy.txt) | [output](fix/trivy.txt) |
| nmap, Nikto, WhatWeb, ffuf | Recon | [`manual/`](vuln/manual) | [`manual/`](fix/manual) |
| Burp Suite, sqlmap, John | Attacks by hand | [`images/`](vuln/images), [`manual/`](vuln/manual) | [`images/`](fix/images) |

GitHub shows the HTML reports as source code. Download them to read them in a browser.

Five screenshots in `fix/images` are kept for completeness but prove nothing:

- `26-recon-ffuf`: ffuf used `http` on the HTTPS port, so every request failed. The HTTPS run is
  [`fix/manual/recon-ffuf.json`](fix/manual/recon-ffuf.json); it did not record `301`
  redirects, so it lists only the home page.
- `31-xss-stored-alert`: only a "Not Found" page. See `31-xss-escaped-dom` instead.
- `38-a07-lockout`: a copy of `42-a09-no-logs`.
- `39-a07-xff-bypass` and `40-a07-intruder`: Burp shows the brute force failing over HTTPS
  (connection errors). That the lockout fired - the `429` - is in the log, `42-a09-no-logs`.

The hashes and passwords here belong to throwaway accounts of the local lab.
