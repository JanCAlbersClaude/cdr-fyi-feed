# CDR.fyi blog feed (unofficial)

An RSS feed for the [CDR.fyi blog](https://www.cdr.fyi/blog). Not affiliated with CDR.fyi.

Feed address: <https://jancalbersclaude.github.io/cdr-fyi-feed/feed.xml>

Each item has the title, date, categories, a short excerpt and a link to the
full article. The articles belong to their authors and CDR.fyi.

A GitHub Actions job rebuilds the feed daily. To rebuild by hand:

    python3 make_feed.py
