# Security & Responsible Use

## Intended use

This tool generates wordlists and password-cracking candidates for **authorised**
work only:

- penetration tests and red-team engagements you have permission to run,
- auditing the strength of your own or your organisation's passwords,
- academic research and education,
- CTF competitions.

**Do not** use it against systems, accounts, or websites you do not own or have
explicit written permission to test. In crawl mode, respect each site's terms
of service and `robots.txt`, and keep the request rate considerate
(`--rate`). You are responsible for how you use what this produces.

The project never ships real credentials or breached password data, and the
benchmark harness never downloads any — point it only at data you are
authorised to use.

## Reporting a vulnerability

If you find a security issue in this tool itself (for example, a crawl input
that could be abused to read unintended files, or a crash on hostile input),
please report it privately first:

- open a [GitHub security advisory](https://github.com/ahmadscience/Wikipedia_Wordlist_Dictionary_Creator/security/advisories/new),
  or
- contact a maintainer directly rather than opening a public issue.

We'll acknowledge the report, work on a fix, and credit you (if you'd like)
once it's resolved.
