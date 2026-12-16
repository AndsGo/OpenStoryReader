"""Rebuild the offline subset from the pinned ECDICT CSV listed in NOTICE.md."""
import csv
from pathlib import Path
import re
import sys


def build(source):
    entries, forms = {}, {}
    with open(source, encoding='utf-8-sig', newline='') as stream:
        for row in csv.DictReader(stream):
            word = row['word'].lower()
            if not re.fullmatch("[a-z]+(?:'[a-z]+)?", word):
                continue
            if not (row['oxford'] or row['collins'] or row['tag'] or
                    any(0 < int(row[k] or 0) <= 30000 for k in ('frq', 'bnc'))):
                continue
            senses = [s.replace('\\r', '').strip() for s in row['translation'].split('\\n')
                      if re.search('[一-鿿]', s) and not s.startswith('[')]
            if not senses:
                continue
            if word not in entries or row['word'] == word:
                entries[word] = '；'.join(senses[:3]).replace('\t', ' ')[:140].strip()
            for pair in row['exchange'].split('/'):
                key, _, form = pair.partition(':')
                if key in ('s', '3', 'p', 'i', 'd', 'r', 't') and re.fullmatch('[a-z]+', form):
                    forms[form] = word
    forms.update(entries)
    path = Path(__file__).resolve().parents[1]/'src/openstoryreader/english.tsv'
    with path.open('w', encoding='utf-8', newline='\n') as out:
        for word, value in sorted(forms.items()):
            print(word, value, sep='\t', file=out)


if __name__ == '__main__':
    build(sys.argv[1])
