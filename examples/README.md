# Example output

Small, real samples produced by the current version of DictForge, so you can see
the shape of what it generates without downloading anything. They are truncated
to stay lightweight; regenerate full output yourself with the commands below.

The source is the Corsican (`co`) Wikipedia, chosen because its dump is tiny
(about 70 KB) and quick to fetch.

## Files

| File | What it is |
|------|------------|
| `CO-wordlist-sample.txt` | First 200 words of the cleaned, frequency-ranked wordlist (most common words first). |
| `CO-unfiltered-sample.txt` | First 20 lines of the raw titles dump, before cleaning, to show the input format. |
| `CO-hashcat.rule` | The complete hashcat rule file (48 rules), applied to the base wordlist at crack time. |

## How these were generated

```sh
# wordlist + hashcat rules
python3 dictforge.py --language co --no-numbers --rules hashcat

# the raw titles cache is written alongside as CO-unfiltered.txt
```

The full Corsican run produces about 12,900 unique words. Run it yourself to get
the complete files; the samples here are just the first lines of each.

## Using the wordlist with a cracker

```sh
# hashcat: set -m to your hash type
hashcat -a 0 -m 0 <hashfile> CO-wordlist.txt -r CO-hashcat.rule
```

Only ever run this against hashes you own or are authorized in writing to test.
See the project's [responsible-use policy](../README.md#responsible-use).
