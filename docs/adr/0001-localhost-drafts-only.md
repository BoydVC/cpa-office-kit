# 0001. Localhost only, drafts only

## Status

Accepted.

## Law

The kit binds to 127.0.0.1. A request whose Host is not `127.0.0.1` or `localhost` is 403.

`./kit stop` signals only this kit: a live process whose working directory is this tree and whose command line is this kit. It does not start or stop Tax Intake, 1099 Desk, Bank Rec Desk, Receipt Desk, or Renewal Desk, and it does not delete their pid files.

Packets and the home page say the work is drafts. Nothing in this kit files or sends a return.

## Why

An office user runs this on one computer, next to client documents. A change that listens on a public address, honors a foreign Host, or stops a sibling desk breaks that promise even if the pages still render.
