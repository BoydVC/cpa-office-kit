# 0003. A person decides, and the scores stay quoted

## Status

Accepted.

## Law

Marking a review item looked-at writes a note in this kit's `showcase.json` only. The desk's state file and draft bytes stay as that desk wrote them.

The combined packet copies each desk's drafts and adds a cover. The cover says the packet is not Boyd-signed and that nothing is filed or sent. It does not rescore or rewrite the drafts.

The results page quotes `config/results.json`, including the passes that missed a bar. This kit does not recompute those scores. 1099 Desk's quoted default mode stays rules-only.

## Why

The desks already decided what to hold. A later edit that "helpfully" fills a held box, or that hides a miss on the results page, would make the office trust a number this kit did not earn.
