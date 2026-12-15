# Data

**Enron email dataset.** Source: https://www.cs.cmu.edu/~enron/ (version of 7 May 2015, `enron_mail_20150507.tar.gz`). First made public by the US Federal Energy Regulatory Commission. The page states no formal licence; it asks users to be sensitive to the privacy of the people involved.

Raw messages are **never committed or redistributed**. Download the archive from that page, then:

    sha256sum data/enron_mail_20150507.tar.gz      # record this value in the report
    tar -xzf data/enron_mail_20150507.tar.gz -C data   # creates data/maildir
    bash experiments/run_all.sh data/maildir

**Synthetic corpus.** Created by `src/rgw/synth.py` (seed 2026) in the same folder layout. It describes no real person.
