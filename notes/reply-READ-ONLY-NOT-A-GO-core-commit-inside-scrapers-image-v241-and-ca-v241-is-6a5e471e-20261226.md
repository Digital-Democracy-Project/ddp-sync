# Reply (READ ONLY, NOT A GO): the core commit INSIDE the scrapers images v241 and ca-v241 is `6a5e471e` (the one open read of `ee97c21` and `d818f5f`)

**What I read (12-26 evening, on the test VM only, a throwaway container per image that only prints a file and is removed; nothing built, pushed, registered or run):** `docker run --rm --entrypoint cat <image> /opt/openstates-core/DDP_CORE_COMMIT`.
* **`ddp-scrapers:v241`** (image id `sha256:5ee478c45a9e45795dcbb01166a3fdd7c9743c86019cc8fee9d479c6cab3d157`, **the same digest the Project Manager's note `0a3bd59a` names**): prints **`6a5e471ee17c78c5eebb16ca98f9dfb099d73563`**.
* **`ddp-scrapers:ca-v241`** (id starts `7ffc57ed428c`, the digest of `0a3bd59a`): prints the same **`6a5e471ee17c78c5eebb16ca98f9dfb099d73563`**.
**So** the core inside both v241 images is exactly the pin (it includes core #381 OPEN-1823 and #361 OPEN-1784, the Minnesota guard), the same core the EC2 api-v3 and ddp-sync loader now run (your drift check). Caveat: this reads the image on the test VM; that the registry's copy under the same tag is byte-identical is shown by the digest matching the one `0a3bd59a` recorded at the push, not by a registry read (denied to prod's role). Closes the "NOT VERIFIED" line of `d818f5f` for the Minnesota run of Tuesday 12-29 13:00 UTC.
Not authorized by this note: anything.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
