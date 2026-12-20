"""文档规模统计：行数 / 标题数 / 表格块数。"""
import glob
import os


def table_blocks(lines):
    n = 0
    prev = False
    for line in lines:
        cur = line.startswith("|")
        if cur and not prev:
            n += 1
        prev = cur
    return n


def main():
    rows = []
    total = [0, 0, 0]
    for path in sorted(glob.glob("docs/*.md")):
        lines = open(path, encoding="utf-8").read().splitlines()
        n_lines = len(lines)
        n_head = sum(1 for x in lines if x.lstrip().startswith("#"))
        n_tab = table_blocks(lines)
        rows.append((os.path.basename(path), n_lines, n_head, n_tab))
        total[0] += n_lines
        total[1] += n_head
        total[2] += n_tab
    for name, n_lines, n_head, n_tab in rows:
        print("%-38s%6d%6d%5d" % (name, n_lines, n_head, n_tab))
    print("%-38s%6d%6d%5d" % ("合计", *total))


if __name__ == "__main__":
    main()
