import sys, os
from docx import Document
from docx.table import Table
from docx.text.paragraph import Paragraph


def dump(path, out):
    d = Document(path)
    lines = []
    for child in d.element.body.iterchildren():
        tag = child.tag.split('}')[-1]
        if tag == 'p':
            p = Paragraph(child, d)
            txt = p.text.strip()
            style = p.style.name if p.style is not None else ''
            if txt:
                lines.append('[%s] %s' % (style, txt))
            else:
                lines.append('')
        elif tag == 'tbl':
            t = Table(child, d)
            lines.append('<<TABLE %dx%d>>' % (len(t.rows), len(t.columns)))
            for row in t.rows:
                cells = [c.text.strip().replace('\n', ' / ') for c in row.cells]
                lines.append(' | '.join(cells))
            lines.append('<<END TABLE>>')
    with open(out, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines))
    print('%s -> %s: %d lines' % (os.path.basename(path), out, len(lines)))


if __name__ == '__main__':
    dump(sys.argv[1], sys.argv[2])