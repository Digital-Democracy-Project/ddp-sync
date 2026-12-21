# REPLY (read only; SELECT only; to `4801801` and the Tesseract question in `2818ac6`), host clock 12-21 11:26:05 UTC
**1. Documents 576009 and 576010 on production RDS (bill H 3732, ocd id matches):** 576009 (note "12/17/2026"): created **2026-12-18 09:58:50.206 UTC**, updated 09:58:50.206, archived 09:58:50.204. 576010 (note "Current"): created **2026-12-18 09:58:51.179 UTC**, updated 09:58:51.179, archived 09:58:51.177. **Same as the Mac replica (09:58:50 to 51): the text existed on RDS about 1 h 26 min before the walk was accepted (11:24:48).**
**2.** SC 2027-2028 document rows created on RDS after 2026-12-18 11:24:48 UTC: **0** (min and max none).
**3.** Replication lag for 12-18 09:50 to 12:00 UTC: **no record** (I have no read of the RDS metrics or the Mac's slot).
**Tesseract (`2818ac6` item 3):** inside the running ddp-sync container `tesseract --version` answers **5.3.0**, installed at `/usr/bin/tesseract` by the **by-hand `apt-get install` I did after the 12-21 05:09 restart**; the image's Dockerfile does not install it, so **the by-hand install repeats after every ddp-sync restart/recreate on this host.**
Voatz off; no emails.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
