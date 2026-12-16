# utmkit

[![CI](https://github.com/zips/utmkit/actions/workflows/ci.yml/badge.svg)](https://github.com/zips/utmkit/actions/workflows/ci.yml)

Build, check and audit UTM campaign links so analytics stay clean.

One mistyped `utm_source` splits a campaign into two rows in every report, and nobody notices until the numbers are needed. utmkit builds links one consistent way and finds the ones that are not. One Python file, no dependencies.

**Try it in your browser, with nothing to install:** https://zips.github.io/utmkit/

## Install

```bash
pip install git+https://github.com/zips/utmkit
```

Python 3.10 or newer.

## Build a link

```console
$ utmkit build shop.test/sale -s Newsletter -m Email -c "Spring Sale" --content "Hero Button"
https://shop.test/sale?utm_source=newsletter&utm_medium=email&utm_campaign=spring-sale&utm_content=hero-button
```

Values are lower-cased and words are joined with hyphens, so everyone on the team produces the same spelling. Existing query parameters and the `#fragment` are kept; old UTM tags on the link are replaced.

## Check links

Point it at links, or at any file that contains links: an email template, a CSV export, a text file.

```console
$ utmkit check newsletter.html --only-tagged
https://shop.test/new?utm_source=Newsletter&utm_medium=Email&utm_campaign=spring_sale
  - utm_source='Newsletter' should be 'newsletter'
  - utm_medium='Email' should be 'email'
  - utm_campaign='spring_sale' should be 'spring-sale'
https://shop.test/blog?utm_source=newsletter&utm_campain=spring-sale
  - utm_campain is not a UTM parameter analytics tools read
  - utm_medium is missing
  - utm_campaign is missing
Inconsistent naming:
  - utm_campaign: spring-sale, spring_sale look like one value written 2 ways
  - utm_medium: Email, email look like one value written 2 ways
  - utm_source: Newsletter, newsletter look like one value written 2 ways
4 links checked, 2 with problems, 3 naming conflicts
```

The exit code is 1 when anything is wrong, so it can gate an email send or a deploy.

| Problem | Why it matters |
| --- | --- |
| A required tag is missing | Without source, medium and campaign the visit is not attributed |
| A misspelled tag such as `utm_campain` | Analytics tools ignore it silently |
| Capital letters, spaces or underscores | `Email` and `email` are counted as two different mediums |
| The same tag twice | Which value wins depends on the tool |
| A medium outside the standard list | The traffic is filed under "Other" instead of its channel |
| Tags after the `#` | They never reach the server |
| One value written several ways across links | The campaign is split across rows |

`--only-tagged` skips links with no UTM tags at all, which is what you want for a page full of ordinary links.

## As a library

```python
from utmkit import build, check

url = build("https://shop.test/sale", "newsletter", "email", "spring-sale")
assert check(url) == []
```

## Limits

- The list of standard mediums follows the common default channel names. If your team uses its own, expect a note for those.
- It reads links from text. It does not open pages or follow redirects.

## Develop

```bash
pip install -e ".[dev]"
pytest
```

MIT licensed.
