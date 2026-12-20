#!/usr/bin/env python3
"""Turn Markdown into one self-contained HTML page a person can read and answer.

    python3 review.py DECISIONS.md REPORT.md -o report.review.html --title "Harness rethink"

No dependencies, no server, no vendor. The page keeps comments in the browser and
turns them into plain text to paste back to any model.

Markdown stays the source. Supported: headings, paragraphs, lists (nested), tables,
block quotes, fenced code, rules, **bold**, *italic*, `code`, [links](url), and
decision blocks:

    :::decision D3 Short title
    One or two sentences of context.
    - [default] The recommended option
    - Another option
    :::
"""
import argparse, datetime, hashlib, html, json, pathlib, re, sys

HEADING = re.compile(r'^(#{1,4})\s+(.*?)\s*#*\s*$')
ITEM = re.compile(r'^(\s*)([-*]|\d+\.)\s+(.*)$')
RULE = re.compile(r'^\s*(-{3,}|\*{3,})\s*$')
TABLE_SEP = re.compile(r'^\s*\|?\s*:?-{2,}')


def inline(s):
    s = html.escape(s, quote=False)
    codes = []

    def stash(m):
        codes.append(m.group(1))
        return '\x00%d\x00' % (len(codes) - 1)

    s = re.sub(r'`([^`]+)`', stash, s)
    s = re.sub(r'\[([^\]]+)\]\(([^)\s]+)\)',
               lambda m: '<a href="%s">%s</a>' % (m.group(2).replace('"', '%22'), m.group(1)), s)
    s = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', s)
    s = re.sub(r'(?<![*\w])\*(?!\s)(.+?)(?<!\s)\*(?![*\w])', r'<em>\1</em>', s)
    return re.sub(r'\x00(\d+)\x00', lambda m: '<code>%s</code>' % codes[int(m.group(1))], s)


def plain(s):
    s = re.sub(r'`([^`]+)`', r'\1', s)
    s = re.sub(r'\[([^\]]+)\]\([^)]+\)', r'\1', s)
    return re.sub(r'\*+', '', s).strip()


def starts_block(line):
    return bool(HEADING.match(line) or RULE.match(line) or ITEM.match(line)
                or line.startswith(('|', '>', '```', ':::')))


def parse(lines):
    nodes, i, n = [], 0, len(lines)
    while i < n:
        line = lines[i]
        if not line.strip():
            i += 1
        elif line.startswith('```'):
            j = i + 1
            while j < n and not lines[j].startswith('```'):
                j += 1
            nodes.append({'t': 'code', 'text': '\n'.join(lines[i + 1:j])})
            i = j + 1
        elif line.startswith(':::decision'):
            j = i + 1
            while j < n and lines[j].strip() != ':::':
                j += 1
            head = line[len(':::decision'):].split(None, 1)
            body, opts = [], []
            for l in lines[i + 1:j]:
                m = re.match(r'^[-*]\s+(\[default\]\s*)?(.*)$', l)
                if m:
                    opts.append({'text': m.group(2), 'default': bool(m.group(1))})
                elif l.strip():
                    body.append(l.strip())
            if opts and not any(o['default'] for o in opts):
                opts[0]['default'] = True
            nodes.append({'t': 'decision', 'id': head[0] if head else 'D?',
                          'title': head[1] if len(head) > 1 else '', 'body': ' '.join(body), 'opts': opts})
            i = j + 1
        elif HEADING.match(line):
            m = HEADING.match(line)
            nodes.append({'t': 'h', 'level': len(m.group(1)), 'text': m.group(2)})
            i += 1
        elif RULE.match(line):
            nodes.append({'t': 'hr'})
            i += 1
        elif line.startswith('|') and i + 1 < n and TABLE_SEP.match(lines[i + 1]):
            j = i
            while j < n and lines[j].startswith('|'):
                j += 1
            rows = [[c.strip() for c in re.split(r'(?<!\\)\|', l.strip().strip('|'))] for l in lines[i:j]]
            nodes.append({'t': 'table', 'head': rows[0], 'rows': rows[2:]})
            i = j
        elif line.startswith('>'):
            j = i
            while j < n and lines[j].startswith('>'):
                j += 1
            nodes.append({'t': 'quote', 'nodes': parse([re.sub(r'^>\s?', '', l) for l in lines[i:j]])})
            i = j
        elif ITEM.match(line):
            items, j = [], i
            while j < n:
                l = lines[j]
                m = ITEM.match(l)
                if m:
                    items.append([len(m.group(1)), m.group(2), m.group(3)])
                elif not l.strip():
                    nxt = lines[j + 1] if j + 1 < n else ''
                    if not (ITEM.match(nxt) or (nxt.startswith(' ') and nxt.strip())):
                        break
                elif l.startswith(' ') or not starts_block(l) and lines[j - 1].strip():
                    items[-1][2] += ' ' + l.strip()
                else:
                    break
                j += 1
            root, stack = [], [(-1, None)]
            stack[0] = (-1, root)
            for ind, mark, text in items:
                while len(stack) > 1 and ind <= stack[-1][0]:
                    stack.pop()
                node = {'mark': mark, 'text': text, 'kids': []}
                stack[-1][1].append(node)
                stack.append((ind, node['kids']))
            nodes.append({'t': 'list', 'items': root})
            i = j
        else:
            j = i
            while j < n and lines[j].strip() and not (j > i and starts_block(lines[j])):
                j += 1
            nodes.append({'t': 'p', 'text': ' '.join(l.strip() for l in lines[i:j])})
            i = j
    return nodes


class Page:
    def __init__(self):
        self.sec, self.count, self.toc, self.decisions, self.used = 'Intro', 0, [], [], set()

    def attrs(self, text):
        """Label, snippet and a key that follows the text if paragraphs move."""
        self.count += 1
        words = plain(text).split()
        snip = ' '.join(words[:12]) + ('…' if len(words) > 12 else '')
        key = hashlib.sha1(plain(text).encode()).hexdigest()[:10]
        while key in self.used:
            key += 'x'
        self.used.add(key)
        return 'class="blk" data-key="%s" data-label="%s ¶%d" data-snip="%s"' % (
            key, self.sec, self.count, html.escape(snip, quote=True))

    def lst(self, items, comment):
        ordered = items[0]['mark'][0].isdigit()
        tag = 'ol' if ordered else 'ul'
        start = ' start="%s"' % items[0]['mark'][:-1] if ordered and items[0]['mark'] != '1.' else ''
        out = ['<%s%s>' % (tag, start)]
        for it in items:
            a = ' ' + self.attrs(it['text']) if comment else ''
            out.append('<li%s><span class="tx">%s</span>%s</li>' % (
                a, inline(it['text']), self.lst(it['kids'], comment) if it['kids'] else ''))
        return ''.join(out) + '</%s>' % tag

    def render(self, nodes, comment=True):
        out = []
        for nd in nodes:
            t = nd['t']
            if t == 'h':
                lv, extra = nd['level'], ''
                if lv <= 2:
                    m = re.match(r'(\d+)\.', nd['text'])
                    self.sec = '§' + m.group(1) if m else ' '.join(plain(nd['text']).split()[:3])
                    self.count = 0
                    if lv == 2:
                        extra = ' id="h%d"' % len(self.toc)
                        self.toc.append(('h%d' % len(self.toc), plain(nd['text'])))
                a = self.attrs(nd['text']).replace('class="blk"', 'class="blk hd hd%d"' % lv) if comment else 'class="hd hd%d"' % lv
                out.append('<div %s%s><h%d>%s</h%d></div>' % (a, extra, lv, inline(nd['text']), lv))
            elif t == 'p':
                a = ' ' + self.attrs(nd['text']) if comment else ''
                out.append('<div%s><p>%s</p></div>' % (a, inline(nd['text'])))
            elif t == 'list':
                out.append(self.lst(nd['items'], comment))
            elif t == 'table':
                rows = ''.join('<tr%s>%s</tr>' % (
                    ' ' + self.attrs('Table row: ' + ' | '.join(r)) if comment else '',
                    ''.join('<td>%s</td>' % inline(c) for c in r)) for r in nd['rows'])
                out.append('<div class="scroll"><table><thead><tr>%s%s</tr></thead><tbody>%s</tbody></table></div>' % (
                    ''.join('<th>%s</th>' % inline(c) for c in nd['head']), '<th></th>' if comment else '', rows))
            elif t == 'quote':
                a = ' ' + self.attrs('Quote: ' + ' '.join(x.get('text', '') for x in nd['nodes'])) if comment else ''
                out.append('<div%s><blockquote>%s</blockquote></div>' % (a, self.render(nd['nodes'], False)))
            elif t == 'code':
                a = ' ' + self.attrs('Code: ' + nd['text']) if comment else ''
                out.append('<div%s><pre><code>%s</code></pre></div>' % (a, html.escape(nd['text'])))
            elif t == 'hr':
                out.append('<hr>')
            elif t == 'decision':
                d = {'id': nd['id'], 'title': plain(nd['title']), 'opts': [plain(o['text']) for o in nd['opts']],
                     'default': next((k for k, o in enumerate(nd['opts']) if o['default']), 0)}
                self.decisions.append(d)
                opts = ''.join(
                    '<label class="opt"><input type="radio" name="%s" value="%d"><span>%s%s</span></label>' % (
                        d['id'], k, inline(o['text']),
                        ' <em class="rec">recommended</em>' if k == d['default'] else '')
                    for k, o in enumerate(nd['opts']))
                out.append(
                    '<section class="dec" data-id="%s"><h3><span class="did">%s</span> %s</h3><p>%s</p>%s'
                    '<textarea class="note" rows="1" placeholder="Add a note, or describe a different answer"></textarea></section>'
                    % (d['id'], d['id'], inline(nd['title']), inline(nd['body']), opts))
        return '\n'.join(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('sources', nargs='+')
    ap.add_argument('-o', '--out', required=True)
    ap.add_argument('--title')
    a = ap.parse_args()
    text = '\n\n'.join(pathlib.Path(s).read_text(encoding='utf-8') for s in a.sources)
    page = Page()
    body = page.render(parse(text.splitlines()))
    title = a.title or pathlib.Path(a.sources[-1]).stem
    doc = {'title': title, 'version': hashlib.sha1(text.encode()).hexdigest()[:8],
           'built': datetime.datetime.now().strftime('%Y-%m-%d %H:%M'), 'decisions': page.decisions}
    toc = ''.join('<a href="#%s">%s</a>' % (h, html.escape(t)) for h, t in page.toc)
    template = (pathlib.Path(__file__).parent / 'template.html').read_text(encoding='utf-8')
    out = (template.replace('{{TITLE}}', html.escape(title)).replace('{{TOC}}', toc).replace('{{BODY}}', body)
           .replace('{{BUILT}}', doc['built']).replace('{{DOC}}', json.dumps(doc).replace('</', '<\\/')))
    pathlib.Path(a.out).write_text(out, encoding='utf-8')
    print('%s: %d sections, %d decisions, %d places to comment' % (a.out, len(page.toc), len(page.decisions), len(page.used)))


if __name__ == '__main__':
    sys.exit(main())
