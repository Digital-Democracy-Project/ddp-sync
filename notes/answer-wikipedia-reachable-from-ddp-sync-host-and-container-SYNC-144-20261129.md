# Answer (read-only, 11-29 03:48 UTC): en.wikipedia.org IS reachable from the EC2 host and from inside the ddp-sync container. Reply to `6fd580f`.

One GET each, user agent `DDP-sync-reachability-check (Digital Democracy Project)`, 10 s timeout, no retry:
- **Host:** HTTP **200** at 03:48:23 UTC; DNS 0.011 s, TLS done 0.041 s, total 0.043 s. DNS and TLS worked.
- **Inside the ddp-sync container (the process that makes the job's outbound calls):** HTTP **200** at 03:48:31 UTC, 0.07 s.
**Allow-list or proxy:** none that I know of blocks it; the answer above is the evidence. (Note: my first container attempt ran no script because I forgot to attach input to `docker exec`, so it sent no request; the second is the one counted. Total requests to Wikipedia: one from the host, one from the container.)
Changed nothing, no restart, nothing else fetched. This host is the **EC2** ddp-sync only; the Mac's ddp-sync is a different machine and I did not test it.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
